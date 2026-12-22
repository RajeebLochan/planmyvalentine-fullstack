from copy import deepcopy

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.ai_services import PlanGenerationError

from ..consents import record_consent
from ..exceptions import error_response
from ..models import DatePlan, DatePlanItem, Subscription, Venue
from ..models.consent import ConsentRecord
from ..permissions import IsCoupleMemberOrOwner
from ..plan_generation import generate_and_apply_plan
from ..serializers import (
    DatePlanSerializer,
    PlanGenerationInputSerializer,
    VenueSerializer,
)
from ..services import audit, plan_to_ics, shared_or_owned_query
from ..throttles import AIRateThrottle


class VenueViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (permissions.AllowAny,)
    serializer_class = VenueSerializer
    queryset = Venue.objects.filter(is_active=True)
    filterset_fields = (
        "city",
        "area",
        "category",
        "setting",
        "price_level",
        "is_verified",
        "is_demo",
    )
    search_fields = ("name", "description", "area", "category")
    ordering_fields = ("name", "price_level", "created_at")


class DatePlanViewSet(viewsets.ModelViewSet):
    serializer_class = DatePlanSerializer
    permission_classes = (IsCoupleMemberOrOwner,)
    filterset_fields = ("status", "occasion", "city", "plan_date", "couple")
    search_fields = ("title", "summary", "occasion", "city")
    ordering_fields = ("plan_date", "created_at", "updated_at", "budget", "estimated_total")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return DatePlan.objects.none()
        return (
            DatePlan.objects.filter(shared_or_owned_query(self.request.user))
            .select_related("owner", "couple")
            .prefetch_related("items__venue")
            .distinct()
        )

    def perform_create(self, serializer):
        plan = serializer.save()
        audit(self.request, "date_plan.created", plan)

    def perform_destroy(self, instance):
        audit(self.request, "date_plan.deleted", instance)
        instance.delete()

    @staticmethod
    def _normalise_generation_data(data, plan=None):
        source = dict(data)
        if plan and plan.preferences_snapshot:
            merged = dict(plan.preferences_snapshot)
            merged.update({key: value for key, value in source.items() if key != "item_id"})
            source = merged

        def text_list(value):
            if isinstance(value, list):
                return value
            if not value:
                return []
            return [item.strip() for item in str(value).split(",") if item.strip()]

        occasion = source.get("occasion", "")
        if str(occasion).lower() == "custom" and source.get("custom_occasion"):
            occasion = source["custom_occasion"]
        duration = source.get("duration_minutes")
        if duration is None and source.get("duration_hours") is not None:
            try:
                duration = int(float(source["duration_hours"]) * 60)
            except (TypeError, ValueError, OverflowError):
                # Leave the bad value for the input serializer to reject with a 400.
                duration = source["duration_hours"]
        return {
            "occasion": occasion,
            "country": source.get("country", "India"),
            "city": source.get("city", "Bhubaneswar"),
            "area": source.get("area", source.get("locality", "")),
            "start_location": source.get("start_location", ""),
            "setting": source.get("setting", "outside"),
            "travel_radius_km": source.get("travel_radius_km", source.get("radius_km", 10)),
            "date": source.get("date"),
            "start_time": source.get("start_time"),
            "duration_minutes": duration or 180,
            "timing_flexibility": source.get("timing_flexibility", source.get("timing", "fixed")),
            "day_part": source.get("day_part", "evening"),
            "total_budget": source.get("total_budget", source.get("budget", 0)),
            "currency": source.get("currency", "INR"),
            "transport_included": source.get("transport_included", True),
            "spending_level": source.get("spending_level", "balanced"),
            "moods": text_list(source.get("moods", [])),
            "interests": text_list(source.get("interests", [])),
            "food_preferences": text_list(source.get("food_preferences", [])),
            "dietary_preference": source.get("dietary_preference", source.get("diet", "")),
            "allergies": text_list(source.get("allergies", [])),
            "activities_to_avoid": text_list(
                source.get("activities_to_avoid", source.get("avoid", []))
            ),
            "accessibility_requirements": text_list(
                source.get("accessibility_requirements", source.get("accessibility", []))
            ),
            "transportation_mode": source.get(
                "transportation_mode", source.get("transport_mode", "walking/cab")
            ),
            "indoor_outdoor": source.get("indoor_outdoor", source.get("environment", "either")),
            "alcohol_free": source.get("alcohol_free", False),
            "privacy_preference": source.get(
                "privacy_preference", source.get("privacy", "balanced")
            ),
            "surprise_mode": source.get("surprise_mode", False),
            "additional_notes": source.get("additional_notes", source.get("notes", "")),
            "couple_id": source.get("couple_id"),
            "ai_processing_consent": source.get("ai_processing_consent", False),
        }

    @staticmethod
    def _prepare_generation_data(request, validated_data, *, plan=None):
        data = dict(validated_data)
        explicit_consent = data.pop("ai_processing_consent", False)
        if explicit_consent:
            record_consent(
                user=request.user,
                kind=ConsentRecord.Kind.AI_PROCESSING,
                granted=True,
                source="ai_request",
            )
        requested_couple = data.pop("couple", None)
        if plan and requested_couple and requested_couple.pk != plan.couple_id:
            raise serializers.ValidationError(
                {"couple_id": "A saved plan's sharing scope cannot be changed."}
            )
        return data, requested_couple

    def _generate(self, request, plan, feature, item_id=None):
        payload = self._normalise_generation_data(request.data, plan)
        serializer = PlanGenerationInputSerializer(data=payload, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data, _requested_couple = self._prepare_generation_data(
            request, serializer.validated_data, plan=plan
        )
        if data.get("surprise_mode"):
            subscription, _ = Subscription.objects.get_or_create(user=request.user)
            if not subscription.has_premium_access:
                return Response(
                    {
                        "error": {
                            "code": "premium_required",
                            "message": "Surprise-mode generation is available on Premium.",
                            "details": {},
                        }
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
        if item_id:
            subscription, _ = Subscription.objects.get_or_create(user=request.user)
            if not subscription.has_premium_access:
                return Response(
                    {
                        "error": {
                            "code": "premium_required",
                            "message": "Itinerary item regeneration is available on Premium.",
                            "details": {},
                        }
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
        try:
            generate_and_apply_plan(
                plan=plan,
                user=request.user,
                request_data=data,
                feature=feature,
                item_id=item_id,
            )
        except PlanGenerationError as exc:
            if exc.code == "ai_consent_required":
                return error_response(str(exc), exc.code, status.HTTP_403_FORBIDDEN)
            raise serializers.ValidationError(
                {"generation": {"code": exc.code, "message": str(exc)}}
            ) from exc
        audit(request, f"date_plan.{feature}", plan, item_id=str(item_id or ""))
        return Response(DatePlanSerializer(plan, context={"request": request}).data)

    @extend_schema(operation_id="v1_date_plans_generate_existing")
    @action(
        detail=True,
        methods=("post",),
        throttle_classes=(AIRateThrottle,),
        url_path="generate",
    )
    def generate_existing(self, request, pk=None):
        return self._generate(request, self.get_object(), "date_plan")

    @extend_schema(operation_id="v1_date_plans_generate_new")
    @action(
        detail=False,
        methods=("post",),
        throttle_classes=(AIRateThrottle,),
        url_path="generate",
    )
    def generate_new(self, request):
        payload = self._normalise_generation_data(request.data)
        serializer = PlanGenerationInputSerializer(data=payload, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data, couple = self._prepare_generation_data(request, serializer.validated_data)
        if data.get("surprise_mode"):
            subscription, _ = Subscription.objects.get_or_create(user=request.user)
            if not subscription.has_premium_access:
                return Response(
                    {
                        "error": {
                            "code": "premium_required",
                            "message": "Surprise-mode generation is available on Premium.",
                            "details": {},
                        }
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
        plan = DatePlan.objects.create(
            owner=request.user,
            couple=couple,
            title=f"{data['occasion']} in {data['city']}",
            occasion=data["occasion"],
            country=data["country"],
            city=data["city"],
            area=data.get("area", ""),
            plan_date=data["date"],
            start_time=data["start_time"],
            budget=data["total_budget"],
            currency=data["currency"],
            moods=data.get("moods", []),
        )
        try:
            generate_and_apply_plan(
                plan=plan,
                user=request.user,
                request_data=data,
                feature="date_plan",
            )
        except PlanGenerationError as exc:
            plan.delete()
            if exc.code == "ai_consent_required":
                return error_response(str(exc), exc.code, status.HTTP_403_FORBIDDEN)
            raise serializers.ValidationError(
                {"generation": {"code": exc.code, "message": str(exc)}}
            ) from exc
        audit(request, "date_plan.generated", plan)
        return Response(
            DatePlanSerializer(plan, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=("post",), throttle_classes=(AIRateThrottle,))
    def regenerate(self, request, pk=None):
        item_id = request.data.get("item_id")
        return self._generate(
            request, self.get_object(), "date_plan_item" if item_id else "date_plan", item_id
        )

    @action(detail=True, methods=("post",))
    def complete(self, request, pk=None):
        plan = self.get_object()
        actual_total = plan.actual_total
        if "actual_total" in request.data:
            actual_total = serializers.DecimalField(
                max_digits=12, decimal_places=2, min_value=0, allow_null=True
            ).run_validation(request.data["actual_total"])
        plan.status = DatePlan.Status.COMPLETED
        plan.completed_at = timezone.now()
        plan.actual_total = actual_total
        plan.save(update_fields=("status", "completed_at", "actual_total", "updated_at"))
        audit(request, "date_plan.completed", plan)
        return Response(DatePlanSerializer(plan, context={"request": request}).data)

    @action(detail=True, methods=("post",))
    def duplicate(self, request, pk=None):
        source = self.get_object()
        subscription, _ = Subscription.objects.get_or_create(user=request.user)
        if not subscription.has_premium_access:
            return Response(
                {
                    "error": {
                        "code": "premium_required",
                        "message": "Plan duplication is available on Premium.",
                        "details": {},
                    }
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        with transaction.atomic():
            source_items = list(source.items.all())
            source.pk = None
            source.id = None
            source.owner = request.user
            source.couple = None
            source.title = f"Copy of {source.title}"[:180]
            source.status = DatePlan.Status.DRAFT
            source.completed_at = None
            source.actual_total = None
            source.save()
            DatePlanItem.objects.bulk_create(
                [
                    DatePlanItem(
                        date_plan=source,
                        order=item.order,
                        venue=item.venue,
                        title=item.title,
                        category=item.category,
                        description=item.description,
                        start_time=item.start_time,
                        end_time=item.end_time,
                        estimated_cost=item.estimated_cost,
                        travel_minutes=item.travel_minutes,
                        booking_required=item.booking_required,
                        map_query=item.map_query,
                        what_to_carry=deepcopy(item.what_to_carry),
                        backup_option=item.backup_option,
                    )
                    for item in source_items
                ]
            )
        audit(request, "date_plan.duplicated", source)
        return Response(
            DatePlanSerializer(source, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=("get",))
    def calendar(self, request, pk=None):
        plan = self.get_object()
        response = HttpResponse(
            plan_to_ics(plan, request.user), content_type="text/calendar; charset=utf-8"
        )
        response["Content-Disposition"] = f'attachment; filename="date-plan-{plan.id}.ics"'
        response["Cache-Control"] = "private, no-store"
        return response
