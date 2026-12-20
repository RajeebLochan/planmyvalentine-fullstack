from django.conf import settings
from django.db.models import Prefetch, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status, viewsets
from rest_framework.response import Response

from apps.ai_services.service import COUNTED_PLAN_FEATURES

from ..models import (
    AIUsageLog,
    Couple,
    DatePlan,
    MatchSession,
    Memory,
    MemoryPrivateNote,
    Milestone,
    Notification,
    PartnerInvitation,
    Subscription,
    UserPreference,
)
from ..permissions import is_active_couple_member
from ..serializers import (
    CoupleSerializer,
    DatePlanSerializer,
    EmptySerializer,
    MemorySerializer,
    MilestoneSerializer,
    UserPreferenceSerializer,
)
from ..services import accessible_couple_ids, shared_or_owned_query


class UserPreferenceViewSet(viewsets.ModelViewSet):
    serializer_class = UserPreferenceSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return UserPreference.objects.none()
        return UserPreference.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        couple = serializer.validated_data.get("couple")
        if couple and not is_active_couple_member(self.request.user, couple.id):
            raise serializers.ValidationError(
                {"couple": "You are not a member of this couple space."}
            )
        serializer.save(user=self.request.user)

    @extend_schema(operation_id="v1_users_preferences_upsert")
    def upsert(self, request):
        couple_id = request.data.get("couple")
        couple = None
        if couple_id:
            from ..models import Couple

            couple = Couple.objects.filter(pk=couple_id).first()
            if not couple or not is_active_couple_member(request.user, couple.id):
                raise serializers.ValidationError(
                    {"couple": "You are not a member of this couple space."}
                )
        preference = UserPreference.objects.filter(user=request.user, couple=couple).first()
        serializer = self.get_serializer(preference, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user, couple=couple)
        return Response(
            serializer.data,
            status=status.HTTP_200_OK if preference else status.HTTP_201_CREATED,
        )


class DashboardViewSet(viewsets.ViewSet):
    serializer_class = EmptySerializer

    def list(self, request):
        couple_ids = list(accessible_couple_ids(request.user))
        now = timezone.now()
        couple = (
            Couple.objects.filter(id__in=couple_ids, status=Couple.Status.ACTIVE)
            .prefetch_related("memberships__user")
            .first()
        )
        plan_queryset = (
            DatePlan.objects.filter(shared_or_owned_query(request.user))
            .select_related("couple", "owner")
            .prefetch_related("items")
            .distinct()
        )
        next_plan = (
            plan_queryset.filter(
                plan_date__gte=now.date(),
                status__in=(DatePlan.Status.DRAFT, DatePlan.Status.PLANNED),
            )
            .order_by("plan_date", "start_time")
            .first()
        )
        recent_plans = plan_queryset[:5]
        milestones = (
            Milestone.objects.filter(
                shared_or_owned_query(request.user),
                active=True,
                event_date__gte=now.date(),
            )
            .distinct()
            .order_by("event_date")[:5]
        )
        memories = (
            Memory.objects.filter(shared_or_owned_query(request.user))
            .prefetch_related(
                "images",
                Prefetch(
                    "private_notes",
                    queryset=MemoryPrivateNote.objects.filter(user=request.user),
                ),
            )
            .distinct()[:5]
        )
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        latest_match = (
            MatchSession.objects.filter(
                Q(couple_id__in=couple_ids)
                | Q(created_by=request.user, couple__isnull=True, is_demo=True)
            )
            .order_by("-created_at")
            .first()
        )
        subscription, _ = Subscription.objects.get_or_create(user=request.user)
        entitlement_active = subscription.has_premium_access
        return Response(
            {
                "couple": (
                    CoupleSerializer(couple, context={"request": request}).data if couple else None
                ),
                "next_plan": (
                    DatePlanSerializer(next_plan, context={"request": request}).data
                    if next_plan
                    else None
                ),
                "recent_plans": DatePlanSerializer(
                    recent_plans, many=True, context={"request": request}
                ).data,
                "upcoming_milestones": MilestoneSerializer(
                    milestones, many=True, context={"request": request}
                ).data,
                "recent_memories": MemorySerializer(
                    memories, many=True, context={"request": request}
                ).data,
                "pending_invitations": PartnerInvitation.objects.filter(
                    invited_by=request.user,
                    status=PartnerInvitation.Status.PENDING,
                ).count(),
                "completed_dates": DatePlan.objects.filter(
                    shared_or_owned_query(request.user),
                    status=DatePlan.Status.COMPLETED,
                )
                .distinct()
                .count(),
                "match_status": (
                    {"id": str(latest_match.id), "status": latest_match.status}
                    if latest_match
                    else None
                ),
                "ai_usage": {
                    "month": month_start.strftime("%Y-%m"),
                    "successful_plan_count": AIUsageLog.objects.filter(
                        user=request.user,
                        created_at__gte=month_start,
                        feature__in=COUNTED_PLAN_FEATURES,
                        success=True,
                    ).count(),
                    "limit": (
                        settings.AI_MONTHLY_PREMIUM_LIMIT
                        if entitlement_active
                        else settings.AI_MONTHLY_FREE_LIMIT
                    ),
                    "entitlement_active": entitlement_active,
                },
                "unread_notification_count": Notification.objects.filter(
                    user=request.user, read_at__isnull=True
                ).count(),
                "subscription": subscription.plan,
            }
        )
