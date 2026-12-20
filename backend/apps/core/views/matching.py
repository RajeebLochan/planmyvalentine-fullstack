from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.ai_services import PlanGenerationError

from ..consents import record_consent
from ..exceptions import error_response
from ..models import (
    CoupleMembership,
    DatePlan,
    MatchOption,
    MatchResponse,
    MatchSession,
    MatchSubmission,
    Subscription,
)
from ..models.consent import ConsentRecord
from ..plan_generation import generate_and_apply_plan
from ..serializers import (
    DatePlanSerializer,
    MatchOptionSerializer,
    MatchResponseInputSerializer,
    MatchSessionSerializer,
    PlanGenerationInputSerializer,
)
from ..services import accessible_couple_ids, audit
from ..throttles import AIRateThrottle

DEFAULT_OPTIONS = {
    "food": ("Indian", "Italian", "Street food", "Café"),
    "restaurant_style": ("Casual", "Fine dining", "Rooftop", "Quiet"),
    "activity": ("Walk", "Art", "Games", "Live music"),
    "mood": ("Romantic", "Playful", "Relaxing", "Adventurous"),
    "setting": ("Indoor", "Outdoor"),
    "budget": ("Under ₹500", "₹500–₹1,000", "₹1,000–₹2,000", "₹2,000+"),
    "day": ("Friday", "Saturday", "Sunday", "Weekday"),
    "time": ("Morning", "Afternoon", "Evening", "Night"),
}


class MatchSessionViewSet(viewsets.ModelViewSet):
    serializer_class = MatchSessionSerializer
    filterset_fields = ("status", "couple", "is_demo")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return MatchSession.objects.none()
        return (
            MatchSession.objects.filter(
                Q(
                    created_by=self.request.user,
                    couple__isnull=True,
                    is_demo=True,
                )
                | Q(couple_id__in=accessible_couple_ids(self.request.user))
            )
            .select_related("couple", "created_by")
            .distinct()
        )

    @transaction.atomic
    def perform_create(self, serializer):
        session = serializer.save(created_by=self.request.user)
        options = []
        order = 1
        demo_choices = [
            MatchResponse.Choice.LIKE,
            MatchResponse.Choice.MAYBE,
            MatchResponse.Choice.DISLIKE,
            MatchResponse.Choice.LIKE,
        ]
        for category, labels in DEFAULT_OPTIONS.items():
            for index, label in enumerate(labels):
                options.append(
                    MatchOption(
                        session=session,
                        category=category,
                        label=label,
                        order=order,
                        demo_partner_response=(
                            demo_choices[index % len(demo_choices)] if session.is_demo else ""
                        ),
                    )
                )
                order += 1
        MatchOption.objects.bulk_create(options)
        audit(self.request, "match_session.created", session)

    @action(detail=True, methods=("get",))
    def options(self, request, pk=None):
        session = self.get_object()
        options = session.options.prefetch_related(
            Prefetch(
                "responses",
                queryset=MatchResponse.objects.filter(user=request.user),
            )
        )
        return Response(
            MatchOptionSerializer(options, many=True, context={"request": request}).data
        )

    @action(detail=True, methods=("post",))
    def respond(self, request, pk=None):
        session = self.get_object()
        if session.status != MatchSession.Status.OPEN or session.expires_at <= timezone.now():
            raise serializers.ValidationError(
                {"session": "This matching session is closed or expired."}
            )
        if session.submissions.filter(user=request.user).exists():
            raise serializers.ValidationError(
                {"session": "Your private choices have already been submitted."}
            )
        serializer = MatchResponseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        option = serializer.validated_data["option"]
        if option.session_id != session.id:
            raise serializers.ValidationError({"option": "This option belongs to another session."})
        response, _ = MatchResponse.objects.update_or_create(
            option=option,
            user=request.user,
            defaults={"choice": serializer.validated_data["choice"]},
        )
        return Response(
            {"option": str(option.id), "choice": response.choice},
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def submit(self, request, pk=None):
        session = self.get_object()
        if session.status != MatchSession.Status.OPEN or session.expires_at <= timezone.now():
            raise serializers.ValidationError(
                {"session": "This matching session is closed or expired."}
            )
        option_count = session.options.count()
        response_count = MatchResponse.objects.filter(
            option__session=session, user=request.user
        ).count()
        if response_count != option_count:
            raise serializers.ValidationError(
                {
                    "responses": (
                        "Respond to every option using like, dislike, maybe, or skip "
                        "before submitting."
                    )
                }
            )
        MatchSubmission.objects.get_or_create(session=session, user=request.user)
        ready = session.is_demo
        if session.couple_id:
            member_ids = list(
                CoupleMembership.objects.filter(
                    couple=session.couple,
                    join_status=CoupleMembership.JoinStatus.ACTIVE,
                ).values_list("user_id", flat=True)
            )
            ready = len(member_ids) == 2 and session.submissions.filter(
                user_id__in=member_ids
            ).count() == len(member_ids)
        if ready:
            session.status = MatchSession.Status.REVEALED
            session.save(update_fields=("status", "updated_at"))
        return Response(
            {
                "status": session.status,
                "ready": ready,
                "detail": (
                    "Mutual matches are ready."
                    if ready
                    else "Your private choices are saved. Waiting for your partner."
                ),
            }
        )

    def _mutual_options(self, session):
        positive = (MatchResponse.Choice.LIKE, MatchResponse.Choice.MAYBE)
        if session.is_demo:
            my_positive = MatchResponse.objects.filter(
                option__session=session,
                user=self.request.user,
                choice__in=positive,
            ).values_list("option_id", flat=True)
            return session.options.filter(id__in=my_positive, demo_partner_response__in=positive)

        member_ids = list(
            CoupleMembership.objects.filter(
                couple=session.couple,
                join_status=CoupleMembership.JoinStatus.ACTIVE,
            ).values_list("user_id", flat=True)
        )
        if len(member_ids) < 2:
            return MatchOption.objects.none()
        return session.options.annotate(
            positive_members=Count(
                "responses__user",
                filter=Q(
                    responses__user_id__in=member_ids,
                    responses__choice__in=positive,
                ),
                distinct=True,
            )
        ).filter(positive_members=len(member_ids))

    @action(detail=True, methods=("get",))
    def results(self, request, pk=None):
        session = self.get_object()
        if session.status != MatchSession.Status.REVEALED:
            return Response(
                {
                    "error": {
                        "code": "match_results_not_ready",
                        "message": "Results appear only after both partners submit.",
                        "details": {},
                    }
                },
                status=status.HTTP_409_CONFLICT,
            )
        mutual = list(self._mutual_options(session))
        grouped = {}
        for option in mutual:
            grouped.setdefault(option.category, []).append(
                {"id": str(option.id), "label": option.label, "value": option.value}
            )
        return Response(
            {
                "mutual_match_count": len(mutual),
                "matches": grouped,
                "compatible_budget": grouped.get("budget", []),
                "compatible_availability": grouped.get("day", []) + grouped.get("time", []),
            }
        )

    @action(
        detail=True,
        methods=("post",),
        url_path="generate-plan",
        throttle_classes=(AIRateThrottle,),
    )
    def generate_plan(self, request, pk=None):
        session = self.get_object()
        if session.status != MatchSession.Status.REVEALED:
            raise serializers.ValidationError(
                {"matches": "Both partners must submit before generating a plan."}
            )
        mutual = list(self._mutual_options(session))
        if not mutual:
            raise serializers.ValidationError(
                {"matches": "There are no mutual preferences to plan from yet."}
            )
        from .planning import DatePlanViewSet

        payload = DatePlanViewSet._normalise_generation_data(request.data)
        payload["interests"] = list(
            dict.fromkeys(
                payload.get("interests", [])
                + [item.label for item in mutual if item.category != "budget"]
            )
        )
        input_serializer = PlanGenerationInputSerializer(data=payload, context={"request": request})
        input_serializer.is_valid(raise_exception=True)
        generation_data = dict(input_serializer.validated_data)
        if generation_data.pop("ai_processing_consent", False):
            record_consent(
                user=request.user,
                kind=ConsentRecord.Kind.AI_PROCESSING,
                granted=True,
                source="ai_request",
            )
        if generation_data.get("surprise_mode"):
            subscription, _ = Subscription.objects.get_or_create(user=request.user)
            if not subscription.has_premium_access:
                return error_response(
                    "Surprise-mode generation is available on Premium.",
                    "premium_required",
                    status.HTTP_403_FORBIDDEN,
                )
        generation_data.pop("couple", None)
        plan = DatePlan.objects.create(
            owner=request.user,
            couple=session.couple,
            title="A date based on your matches",
            occasion=generation_data["occasion"],
            country=generation_data["country"],
            city=generation_data["city"],
            area=generation_data.get("area", ""),
            plan_date=generation_data["date"],
            start_time=generation_data["start_time"],
            budget=generation_data["total_budget"],
            currency=generation_data["currency"],
            preferences_snapshot={
                "mutual_matches": [
                    {"category": item.category, "label": item.label} for item in mutual
                ]
            },
        )
        try:
            generate_and_apply_plan(
                plan=plan,
                user=request.user,
                request_data=generation_data,
                feature="match_date_plan",
            )
        except PlanGenerationError as exc:
            plan.delete()
            if exc.code == "ai_consent_required":
                return error_response(str(exc), exc.code, status.HTTP_403_FORBIDDEN)
            raise serializers.ValidationError(
                {"generation": {"code": exc.code, "message": str(exc)}}
            ) from exc
        audit(request, "match_session.plan_created", session, plan_id=str(plan.id))
        return Response(
            DatePlanSerializer(plan, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )
