from __future__ import annotations

import time
import uuid
from contextlib import suppress
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Protocol

from django.conf import settings

from .prompts import SYSTEM_PROMPT, build_user_input
from .schemas import (
    DatePlanOutput,
    ItineraryItemOutput,
    PlanGenerationResult,
    PlanRequest,
    UsageMetadata,
    VerifiedVenue,
)


class AIProviderError(RuntimeError):
    def __init__(self, message: str, *, usage: UsageMetadata | None = None) -> None:
        super().__init__(message)
        self.usage = usage


class TransientAIProviderError(AIProviderError):
    """A network, timeout, rate-limit, or provider 5xx failure worth retrying."""

    def __init__(self, message: str, *, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class DatePlanProvider(Protocol):
    def generate(
        self,
        request: PlanRequest,
        venues: list[VerifiedVenue],
        safety_identifier: str,
    ) -> PlanGenerationResult: ...


class OpenAIResponsesProvider:
    def __init__(self) -> None:
        from openai import OpenAI

        self.model = settings.OPENAI_MODEL
        self.client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            timeout=settings.OPENAI_REQUEST_TIMEOUT,
            max_retries=0,
        )

    def generate(
        self,
        request: PlanRequest,
        venues: list[VerifiedVenue],
        safety_identifier: str,
    ) -> PlanGenerationResult:
        started = time.monotonic()
        try:
            response = self.client.responses.parse(
                model=self.model,
                input=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_input(request, venues)},
                ],
                text_format=DatePlanOutput,
                max_output_tokens=settings.OPENAI_MAX_OUTPUT_TOKENS,
                store=settings.OPENAI_STORE_RESPONSES,
                safety_identifier=safety_identifier,
            )
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            body = getattr(exc, "body", None)
            body_error = body.get("error", {}) if isinstance(body, dict) else {}
            error_code = (
                getattr(exc, "code", None)
                or (body.get("code") if isinstance(body, dict) else None)
                or (body_error.get("code") if isinstance(body_error, dict) else None)
            )
            if status_code == 429 and error_code in {
                "insufficient_quota",
                "billing_hard_limit_reached",
            }:
                raise AIProviderError(
                    "The planning service quota is unavailable. Please try again later."
                ) from exc
            transient_names = {
                "APIConnectionError",
                "APITimeoutError",
                "InternalServerError",
                "RateLimitError",
            }
            if (
                exc.__class__.__name__ in transient_names
                or status_code in {408, 409, 429}
                or (isinstance(status_code, int) and status_code >= 500)
            ):
                retry_after = None
                response = getattr(exc, "response", None)
                headers = getattr(response, "headers", {})
                with suppress(TypeError, ValueError, AttributeError):
                    retry_after = float(headers.get("retry-after"))
                raise TransientAIProviderError(
                    "The planning service is temporarily unavailable.",
                    retry_after=retry_after,
                ) from exc
            raise AIProviderError("The planning service could not process this request.") from exc

        response_usage = getattr(response, "usage", None)
        usage_metadata = UsageMetadata(
            request_id=(getattr(response, "_request_id", "") or getattr(response, "id", "")),
            model=getattr(response, "model", "") or self.model,
            input_tokens=(getattr(response_usage, "input_tokens", 0) if response_usage else 0),
            output_tokens=(getattr(response_usage, "output_tokens", 0) if response_usage else 0),
            latency_ms=int((time.monotonic() - started) * 1000),
        )
        if getattr(response, "status", "") == "incomplete":
            raise AIProviderError(
                "The planning service could not finish a complete itinerary.",
                usage=usage_metadata,
            )
        for output in getattr(response, "output", ()):
            for content in getattr(output, "content", ()):
                if getattr(content, "type", "") == "refusal":
                    raise AIProviderError(
                        "The planning service could not create this itinerary safely.",
                        usage=usage_metadata,
                    )
        parsed = response.output_parsed
        if parsed is None:
            raise AIProviderError(
                "The planning service returned an unusable response.",
                usage=usage_metadata,
            )
        return PlanGenerationResult(
            plan=parsed,
            usage=usage_metadata,
        )


class MockDatePlanProvider:
    """Deterministic local/test provider; never used when AI_PROVIDER=openai."""

    model = "mock-date-planner-v1"

    def generate(
        self,
        request: PlanRequest,
        venues: list[VerifiedVenue],
        safety_identifier: str,
    ) -> PlanGenerationResult:
        del safety_identifier
        start = datetime.combine(request.date, request.start_time)
        first_end = start + timedelta(minutes=min(60, request.duration_minutes // 2))
        second_end = start + timedelta(minutes=request.duration_minutes)
        first_budget = (request.total_budget * Decimal("0.35")).quantize(Decimal("1"))
        second_budget = (request.total_budget * Decimal("0.55")).quantize(Decimal("1"))
        venue = venues[0] if venues else None
        items = [
            ItineraryItemOutput(
                order=1,
                start_time=start.strftime("%H:%M"),
                end_time=first_end.strftime("%H:%M"),
                title="A slow start together",
                category="activity",
                description="Begin with an unhurried activity and put phones away for a while.",
                venue_id=None,
                estimated_cost=first_budget,
                travel_minutes=0,
                booking_required=False,
                map_query="",
                what_to_carry=["Water", "A small handwritten note"],
                backup_option="Choose a cosy indoor activity nearby.",
            ),
            ItineraryItemOutput(
                order=2,
                start_time=first_end.strftime("%H:%M"),
                end_time=second_end.strftime("%H:%M"),
                title="Share a meal and a memory",
                category="food",
                description=(
                    f"Enjoy time at {venue.name}."
                    if venue
                    else "Choose a place that fits your dietary needs, or cook together at home."
                ),
                venue_id=venue.id if venue else None,
                estimated_cost=second_budget,
                travel_minutes=0,
                booking_required=False,
                map_query=venue.name if venue else "",
                what_to_carry=["Any allergy information"],
                backup_option="Order a favourite meal and set up a screen-free table at home.",
            ),
        ]
        plan = DatePlanOutput(
            title=f"A thoughtful {request.occasion.lower()} in {request.city}",
            summary="A warm, low-pressure plan with time to talk, laugh, and feel present.",
            occasion=request.occasion,
            mood=request.moods or ["Meaningful", "Relaxing"],
            city=request.city,
            currency=request.currency,
            estimated_total=first_budget + second_budget,
            budget_status="within_budget",
            assumptions=["Travel costs can vary and are included only when selected."],
            itinerary=items,
            dress_suggestion="Comfortable smart-casual clothes and footwear suited to the weather.",
            gift_suggestion="A short handwritten note about a moment you still smile about.",
            romantic_message="I chose this time for us—no rush, just something lovely to share.",
            conversation_prompt="What ordinary moment with us would you happily relive?",
            surprise_clue="Wear something comfortable; the best part is the company.",
            checklist=["Confirm timings", "Check the weather", "Keep an emergency contact handy"],
            backup_plan="Move the experience indoors and keep the same conversation and meal moments.",
            weather_independent_alternative="Create a café-style corner at home with a playlist and a shared tasting menu.",
            safety_notes=["Use trusted transport and meet in public for a first date."],
        )
        return PlanGenerationResult(
            plan=plan,
            usage=UsageMetadata(
                request_id=f"mock_{uuid.uuid4().hex}",
                model=self.model,
                latency_ms=1,
            ),
        )
