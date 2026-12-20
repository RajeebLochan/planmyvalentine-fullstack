from __future__ import annotations

import logging
import random
import time
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

from django.conf import settings
from django.core.cache import cache
from pydantic import ValidationError as PydanticValidationError

from .providers import (
    AIProviderError,
    DatePlanProvider,
    MockDatePlanProvider,
    OpenAIResponsesProvider,
    TransientAIProviderError,
)
from .schemas import PlanGenerationResult, PlanRequest, VerifiedVenue
from .validators import PlanValidationError, stable_safety_identifier, validate_and_repair_plan

logger = logging.getLogger(__name__)
COUNTED_PLAN_FEATURES = frozenset({"date_plan", "date_plan_item", "match_date_plan"})


class PlanGenerationError(RuntimeError):
    def __init__(self, message: str, *, code: str = "generation_failed") -> None:
        super().__init__(message)
        self.code = code


class DatePlanAIService:
    def __init__(self, provider: DatePlanProvider | None = None) -> None:
        provider_name = getattr(settings, "AI_PROVIDER", "mock").lower()
        if provider is not None:
            self.provider = provider
        elif provider_name == "openai":
            self.provider = OpenAIResponsesProvider()
        elif provider_name == "mock":
            self.provider = MockDatePlanProvider()
        else:
            raise PlanGenerationError(
                "The configured planning provider is invalid.",
                code="provider_misconfigured",
            )

    def generate(
        self,
        *,
        user: object,
        request_data: dict[str, object],
        verified_venues: list[dict[str, object]],
        feature: str = "date_plan",
    ) -> PlanGenerationResult:
        from apps.core.consents import has_current_consent
        from apps.core.models.consent import ConsentRecord

        if not has_current_consent(user, ConsentRecord.Kind.AI_PROCESSING):
            raise PlanGenerationError(
                "Agree to the current AI processing notice before generating a plan.",
                code="ai_consent_required",
            )
        try:
            request = PlanRequest.model_validate(self._sanitise(request_data))
            venues = [
                VerifiedVenue.model_validate(self._sanitise(item)) for item in verified_venues[:40]
            ]
        except PydanticValidationError as exc:
            raise PlanGenerationError(
                "Some planning details were invalid.", code="invalid_request"
            ) from exc
        user_id = getattr(user, "pk", "guest") or "guest"
        reservation_key = self._reserve_usage_slot(user)
        safety_id = stable_safety_identifier(user_id, settings.SECRET_KEY)
        started = time.monotonic()
        result: PlanGenerationResult | None = None
        try:
            result = self._with_retry(request, venues, safety_id)
            result.plan = validate_and_repair_plan(result.plan, request, venues)
        except PlanValidationError as exc:
            self._release_usage_slot(reservation_key)
            self._log_usage(user, feature, result, False, started, "invalid_plan")
            raise PlanGenerationError(str(exc), code="invalid_plan") from exc
        except AIProviderError as exc:
            self._release_usage_slot(reservation_key)
            self._log_usage(
                user,
                feature,
                None,
                False,
                started,
                "provider_unavailable",
                usage_override=exc.usage,
            )
            raise PlanGenerationError(str(exc), code="provider_unavailable") from exc
        except Exception as exc:
            self._release_usage_slot(reservation_key)
            self._log_usage(user, feature, None, False, started, "generation_failed")
            logger.exception("Unexpected AI planning failure")
            raise PlanGenerationError(
                "We could not finish this plan. You can still create it manually.",
                code="generation_failed",
            ) from exc

        self._log_usage(user, feature, result, True, started, "")
        return result

    def _with_retry(
        self,
        request: PlanRequest,
        venues: list[VerifiedVenue],
        safety_id: str,
    ) -> PlanGenerationResult:
        max_retries = max(0, int(getattr(settings, "OPENAI_MAX_RETRIES", 2)))
        deadline = time.monotonic() + float(getattr(settings, "OPENAI_TOTAL_DEADLINE", 45))
        request_timeout = float(getattr(settings, "OPENAI_REQUEST_TIMEOUT", 18))
        last_error: AIProviderError | None = None
        for attempt in range(max_retries + 1):
            try:
                return self.provider.generate(request, venues, safety_id)
            except TransientAIProviderError as exc:
                last_error = exc
                if attempt < max_retries:
                    delay = (
                        exc.retry_after
                        if exc.retry_after is not None
                        else 0.2 * (2**attempt) + random.uniform(0, 0.15)
                    )
                    delay = max(0.0, delay)
                    if delay + request_timeout > deadline - time.monotonic():
                        break
                    time.sleep(delay)
        raise last_error or AIProviderError("The planning service is unavailable.")

    @staticmethod
    def _sanitise(data: dict[str, object]) -> dict[str, object]:
        def clean(value: object) -> object:
            if isinstance(value, str):
                return " ".join(value.replace("\x00", "").split())[:2000]
            if isinstance(value, list):
                return [clean(item) for item in value[:50]]
            if isinstance(value, dict):
                return {str(key)[:80]: clean(item) for key, item in list(value.items())[:80]}
            return value

        return cast(dict[str, object], clean(data))

    @staticmethod
    def _limit_key(user_id: object) -> str:
        month = datetime.now(UTC).strftime("%Y-%m")
        return f"ai-usage:{user_id}:{month}"

    @staticmethod
    def _usage_limit(user: object) -> int:
        if not getattr(user, "is_authenticated", False):
            raise PlanGenerationError(
                "Sign in to generate and save a complete plan.", code="authentication_required"
            )
        from apps.core.models import Subscription

        subscription, _ = Subscription.objects.get_or_create(user=user)
        premium_active = (
            subscription.status == Subscription.Status.ACTIVE
            and subscription.plan != Subscription.Plan.FREE
            and (
                subscription.billing_period_end is None
                or subscription.billing_period_end > datetime.now(UTC)
            )
        )
        setting = "AI_MONTHLY_PREMIUM_LIMIT" if premium_active else "AI_MONTHLY_FREE_LIMIT"
        return int(getattr(settings, setting, 100 if premium_active else 3))

    def _reserve_usage_slot(self, user: object) -> str:
        user_id = getattr(user, "pk", None)
        limit = self._usage_limit(user)
        key = self._limit_key(user_id)
        try:
            from apps.core.models import AIUsageLog

            now = datetime.now(UTC)
            month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            next_month = (
                month_start.replace(year=month_start.year + 1, month=1)
                if month_start.month == 12
                else month_start.replace(month=month_start.month + 1)
            )
            baseline = AIUsageLog.objects.filter(
                user=user,
                feature__in=COUNTED_PLAN_FEATURES,
                success=True,
                created_at__gte=month_start,
            ).count()
            cache.add(key, baseline, timeout=max(1, int((next_month - now).total_seconds())))
            count = cache.incr(key)
            if count > limit:
                cache.decr(key)
                raise PlanGenerationError(
                    "You have reached this month’s AI plan limit.",
                    code="monthly_limit",
                )
        except PlanGenerationError:
            raise
        except Exception as exc:
            raise PlanGenerationError(
                "Usage limits could not be checked. Please try again shortly.",
                code="usage_check_unavailable",
            ) from exc
        return key

    @staticmethod
    def _release_usage_slot(key: str) -> None:
        try:
            cache.decr(key)
        except Exception:
            logger.warning("Unable to release AI usage reservation", exc_info=True)

    @staticmethod
    def _log_usage(
        user: object,
        feature: str,
        result: PlanGenerationResult | None,
        success: bool,
        started: float,
        error_code: str,
        usage_override=None,
    ) -> None:
        """Persist metadata only; prompts and private preferences are never logged."""

        try:
            from apps.core.models import AIUsageLog

            usage = result.usage if result else usage_override
            input_rate = Decimal(str(getattr(settings, "OPENAI_INPUT_COST_PER_MILLION_USD", 0)))
            output_rate = Decimal(str(getattr(settings, "OPENAI_OUTPUT_COST_PER_MILLION_USD", 0)))
            estimated_cost = (
                Decimal(usage.input_tokens if usage else 0) * input_rate
                + Decimal(usage.output_tokens if usage else 0) * output_rate
            ) / Decimal("1000000")
            AIUsageLog.objects.create(
                user=user if getattr(user, "is_authenticated", False) else None,
                feature=feature,
                model=usage.model if usage else getattr(settings, "OPENAI_MODEL", ""),
                request_id=usage.request_id if usage else "",
                input_token_count=usage.input_tokens if usage else 0,
                output_token_count=usage.output_tokens if usage else 0,
                estimated_cost=estimated_cost.quantize(Decimal("0.000001")),
                success=success,
                latency_ms=int((time.monotonic() - started) * 1000),
                error_code=error_code[:80],
            )
        except Exception:
            logger.exception("Unable to persist AI usage metadata")
