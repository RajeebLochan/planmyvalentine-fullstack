from __future__ import annotations

from copy import copy
from datetime import datetime

from django.conf import settings
from django.db.models import Prefetch
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_services.service import COUNTED_PLAN_FEATURES

from ..exceptions import error_response
from ..models import (
    AIUsageLog,
    DatePlan,
    Memory,
    MemoryImage,
    MemoryPrivateNote,
    Milestone,
    Notification,
    Subscription,
    SurpriseInvitation,
    hash_secret,
)
from ..permissions import IsCoupleMemberOrOwner
from ..serializers import (
    AIUsageLogSerializer,
    MemoryImageSerializer,
    MemorySerializer,
    MilestoneSerializer,
    NotificationSerializer,
    PublicRSVPSerializer,
    SubscriptionSerializer,
    SurpriseInvitationSerializer,
)
from ..services import (
    audit,
    memory_accessible_to,
    plan_to_ics,
    shared_or_owned_query,
)
from ..throttles import PublicInvitationThrottle


class SurpriseInvitationViewSet(viewsets.ModelViewSet):
    serializer_class = SurpriseInvitationSerializer
    filterset_fields = ("theme", "rsvp_status")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SurpriseInvitation.objects.none()
        return SurpriseInvitation.objects.filter(
            creator=self.request.user,
            date_plan__in=DatePlan.objects.filter(shared_or_owned_query(self.request.user)),
        ).select_related("date_plan")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = dict(serializer.validated_data)
        pin = validated.pop("pin", "")
        invitation, raw = SurpriseInvitation.issue(creator=request.user, pin=pin, **validated)
        audit(request, "surprise_invitation.created", invitation)
        data = self.get_serializer(invitation).data
        data["public_url"] = f"{settings.FRONTEND_URL}/invite/{raw}"
        return Response(data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=("post",))
    def revoke(self, request, pk=None):
        invitation = self.get_object()
        invitation.revoked_at = timezone.now()
        invitation.save(update_fields=("revoked_at", "updated_at"))
        audit(request, "surprise_invitation.revoked", invitation)
        return Response(self.get_serializer(invitation).data)


def _public_invitation(token: str) -> SurpriseInvitation:
    invitation = (
        SurpriseInvitation.objects.select_related("date_plan", "creator")
        .prefetch_related("date_plan__items")
        .filter(token_hash=hash_secret(token))
        .first()
    )
    if not invitation:
        raise NotFound("This invitation could not be found.")
    return invitation


def _pin_from_request(request) -> str:
    return request.headers.get("X-Invitation-PIN") or (
        request.data.get("pin", "") if hasattr(request, "data") else ""
    )


def _no_store(response):
    response["Cache-Control"] = "private, no-store"
    return response


def _check_public_access(invitation, request):
    reason = invitation.unavailable_reason
    if reason == "revoked":
        return _no_store(
            error_response(
                "This invitation has been revoked.", "invitation_revoked", status.HTTP_410_GONE
            )
        )
    if reason == "expired":
        return _no_store(
            error_response(
                "This invitation has expired.", "invitation_expired", status.HTTP_410_GONE
            )
        )
    if invitation.pin_hash:
        pin = _pin_from_request(request)
        if not pin:
            return _no_store(
                error_response(
                    "Enter the invitation PIN to continue.",
                    "invitation_pin_required",
                    status.HTTP_403_FORBIDDEN,
                )
            )
        if not invitation.check_pin(pin):
            return _no_store(
                error_response(
                    "The invitation PIN is incorrect.",
                    "invitation_pin_invalid",
                    status.HTTP_403_FORBIDDEN,
                )
            )
    return None


class PublicInvitationView(APIView):
    serializer_class = SurpriseInvitationSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (PublicInvitationThrottle,)

    def get(self, request, token):
        invitation = _public_invitation(token)
        denied = _check_public_access(invitation, request)
        if denied:
            return denied
        plan = invitation.date_plan
        fields = set(invitation.visible_fields)
        revealed = not invitation.reveal_at or invitation.reveal_at <= timezone.now()
        data = {
            "theme": invitation.theme,
            "recipient_name": invitation.recipient_name,
            "sender_name": invitation.sender_name,
            "reveal_at": invitation.reveal_at,
            "expires_at": invitation.expires_at,
            "revealed": revealed,
            "rsvp_status": invitation.rsvp_status,
        }
        if not revealed:
            return _no_store(Response(data))
        optional = {
            "occasion": invitation.occasion or plan.occasion,
            "dress_code": invitation.dress_code,
            "what_to_bring": invitation.what_to_bring,
            "meeting_location": invitation.meeting_location,
            "romantic_message": invitation.romantic_message,
            "clues": invitation.clues,
        }
        data.update({key: value for key, value in optional.items() if key in fields})
        if "date" in fields:
            data["date"] = plan.plan_date
        if "time" in fields:
            data["start_time"] = plan.start_time
            data["end_time"] = plan.end_time
        if "countdown" in fields and plan.plan_date:
            data["countdown_to"] = datetime.combine(
                plan.plan_date, plan.start_time or datetime.min.time()
            )
        if "calendar" in fields:
            data["calendar_url"] = (
                f"{settings.BACKEND_URL}/api/v1/public/invitations/{token}/calendar/"
            )
        if "itinerary" in fields:
            data["itinerary"] = [
                {
                    "order": item.order,
                    "title": item.title,
                    "category": item.category,
                    "description": item.description,
                    "start_time": item.start_time,
                    "end_time": item.end_time,
                    "map_query": item.map_query,
                }
                for item in plan.items.all()
            ]
        return _no_store(Response(data))


class PublicInvitationRSVPView(APIView):
    serializer_class = PublicRSVPSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (PublicInvitationThrottle,)

    def post(self, request, token):
        invitation = _public_invitation(token)
        denied = _check_public_access(invitation, request)
        if denied:
            return denied
        serializer = PublicRSVPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invitation.rsvp_status = serializer.validated_data["status"]
        invitation.rsvp_name = serializer.validated_data.get("name", "")
        invitation.rsvp_message = serializer.validated_data.get("message", "")
        invitation.responded_at = timezone.now()
        invitation.save(
            update_fields=(
                "rsvp_status",
                "rsvp_name",
                "rsvp_message",
                "responded_at",
                "updated_at",
            )
        )
        Notification.objects.create(
            user=invitation.creator,
            kind="invitation_rsvp",
            title=f"{invitation.recipient_name} responded to your invitation",
            body=f"RSVP: {invitation.get_rsvp_status_display()}",
            data={"invitation_id": str(invitation.id)},
        )
        return _no_store(
            Response(
                {
                    "status": invitation.rsvp_status,
                    "responded_at": invitation.responded_at,
                }
            )
        )


class PublicInvitationCalendarView(APIView):
    serializer_class = SurpriseInvitationSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (PublicInvitationThrottle,)

    def get(self, request, token):
        invitation = _public_invitation(token)
        denied = _check_public_access(invitation, request)
        if denied:
            return denied
        if "calendar" not in invitation.visible_fields:
            raise PermissionDenied("Calendar access was not shared for this invitation.")
        if invitation.reveal_at and invitation.reveal_at > timezone.now():
            return _no_store(
                error_response(
                    "The calendar will be available at the invitation reveal time.",
                    "invitation_not_revealed",
                    status.HTTP_403_FORBIDDEN,
                )
            )
        calendar_plan = copy(invitation.date_plan)
        calendar_plan.title = (
            invitation.occasion
            if "occasion" in invitation.visible_fields and invitation.occasion
            else "A special invitation"
        )
        calendar_plan.summary = (
            invitation.romantic_message if "romantic_message" in invitation.visible_fields else ""
        )
        calendar_plan.area = (
            invitation.meeting_location if "meeting_location" in invitation.visible_fields else ""
        )
        calendar_plan.city = ""
        calendar_plan.country = ""
        response = HttpResponse(
            plan_to_ics(calendar_plan, invitation.creator),
            content_type="text/calendar; charset=utf-8",
        )
        response["Content-Disposition"] = 'attachment; filename="invitation.ics"'
        response["Cache-Control"] = "private, no-store"
        return response


class MilestoneViewSet(viewsets.ModelViewSet):
    serializer_class = MilestoneSerializer
    permission_classes = (IsCoupleMemberOrOwner,)
    filterset_fields = ("occasion", "active", "couple", "recurrence")
    ordering_fields = ("event_date", "created_at")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Milestone.objects.none()
        return (
            Milestone.objects.filter(shared_or_owned_query(self.request.user))
            .select_related("owner", "couple")
            .distinct()
        )

    def perform_create(self, serializer):
        milestone = serializer.save(owner=self.request.user)
        audit(self.request, "milestone.created", milestone)


class MemoryViewSet(viewsets.ModelViewSet):
    serializer_class = MemorySerializer
    permission_classes = (IsCoupleMemberOrOwner,)
    filterset_fields = ("couple", "memory_date", "would_do_again")
    search_fields = ("title", "location", "shared_note", "tags")
    ordering_fields = ("memory_date", "rating", "created_at")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Memory.objects.none()
        return (
            Memory.objects.filter(shared_or_owned_query(self.request.user))
            .select_related("owner", "couple", "date_plan")
            .prefetch_related(
                "images",
                Prefetch(
                    "private_notes",
                    queryset=MemoryPrivateNote.objects.filter(user=self.request.user),
                ),
            )
            .distinct()
        )

    def perform_create(self, serializer):
        memory = serializer.save()
        audit(self.request, "memory.created", memory)

    def perform_destroy(self, instance):
        audit(self.request, "memory.deleted", instance)
        protected_note = (
            instance.private_notes.exclude(user=self.request.user).select_related("user").first()
        )
        protected_image = (
            instance.images.exclude(owner=self.request.user).select_related("owner").first()
        )
        if instance.couple_id and (protected_note or protected_image):
            preserved_owner = protected_note.user if protected_note else protected_image.owner
            instance.private_notes.filter(user=self.request.user).delete()
            instance.images.filter(owner=self.request.user).delete()
            instance.owner = preserved_owner
            instance.couple = None
            instance.date_plan = None
            instance.title = "Removed shared memory"
            instance.location = ""
            instance.shared_note = ""
            instance.rating = None
            instance.favourite_moment = ""
            instance.total_amount_spent = None
            instance.tags = []
            instance.mood = []
            instance.would_do_again = None
            instance.save()
            return
        instance.delete()


class MemoryImageViewSet(viewsets.ModelViewSet):
    serializer_class = MemoryImageSerializer
    http_method_names = ("post", "get", "delete", "head", "options")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return MemoryImage.objects.none()
        return MemoryImage.objects.filter(
            memory__in=Memory.objects.filter(shared_or_owned_query(self.request.user))
        ).select_related("memory", "owner")

    def perform_destroy(self, instance):
        if instance.owner_id != self.request.user.id:
            raise PermissionDenied("Only the image owner can delete it.")
        audit(self.request, "memory_image.deleted", instance)
        instance.delete()

    @action(detail=True, methods=("get",))
    def download(self, request, pk=None):
        image = self.get_object()
        if not memory_accessible_to(image.memory, request.user):
            raise PermissionDenied("You cannot access this image.")
        response = FileResponse(
            image.image.open("rb"),
            as_attachment=request.query_params.get("download") == "1",
            filename=image.original_name or f"memory-{image.id}.jpg",
        )
        response["Cache-Control"] = "private, no-store"
        return response


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    filterset_fields = ("kind", "channel")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        queryset = Notification.objects.filter(user=self.request.user)
        if self.request.query_params.get("unread") == "true":
            queryset = queryset.filter(read_at__isnull=True)
        return queryset

    @action(detail=True, methods=("post",), url_path="mark-read")
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.read_at = notification.read_at or timezone.now()
        notification.save(update_fields=("read_at", "updated_at"))
        return Response(self.get_serializer(notification).data)

    @action(detail=False, methods=("post",), url_path="mark-all-read")
    def mark_all_read(self, request):
        Notification.objects.filter(user=request.user, read_at__isnull=True).update(
            read_at=timezone.now()
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubscriptionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SubscriptionSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Subscription.objects.none()
        Subscription.objects.get_or_create(user=self.request.user)
        return Subscription.objects.filter(user=self.request.user)

    @action(detail=False, methods=("get",))
    def current(self, request):
        subscription, _ = Subscription.objects.get_or_create(user=request.user)
        return Response(self.get_serializer(subscription).data)


class AIUsageView(APIView):
    serializer_class = AIUsageLogSerializer

    def get(self, request):
        month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        logs = AIUsageLog.objects.filter(user=request.user, created_at__gte=month_start)
        successful_plans = logs.filter(feature__in=COUNTED_PLAN_FEATURES, success=True).count()
        subscription, _ = Subscription.objects.get_or_create(user=request.user)
        entitlement_active = subscription.has_premium_access
        return Response(
            {
                "month": month_start.strftime("%Y-%m"),
                "successful_plan_count": successful_plans,
                "limit": (
                    settings.AI_MONTHLY_PREMIUM_LIMIT
                    if entitlement_active
                    else settings.AI_MONTHLY_FREE_LIMIT
                ),
                "subscription_plan": subscription.plan,
                "entitlement_active": entitlement_active,
                "recent": AIUsageLogSerializer(logs[:20], many=True).data,
            }
        )
