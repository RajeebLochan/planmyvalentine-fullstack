from django.conf import settings
from django.db import transaction
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from ..models import Couple, CoupleMembership, PartnerInvitation, Subscription, User
from ..serializers import (
    AcceptPartnerInvitationSerializer,
    CoupleMembershipSerializer,
    CoupleSerializer,
    PartnerInvitationSerializer,
    PartnerInviteCreateSerializer,
)
from ..services import (
    accept_partner_invitation,
    audit,
    send_partner_invitation_email,
    transition_couple_content,
)
from ..throttles import PartnerInviteRecipientThrottle, PartnerInviteUserThrottle


class CoupleViewSet(viewsets.ModelViewSet):
    serializer_class = CoupleSerializer
    filterset_fields = ("status", "city")
    search_fields = ("name", "city")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Couple.objects.none()
        return (
            Couple.objects.filter(
                memberships__user=self.request.user,
                memberships__join_status=CoupleMembership.JoinStatus.ACTIVE,
            )
            .select_related("created_by")
            .prefetch_related("memberships__user")
            .distinct()
        )

    def _require_active_member(self, couple):
        if self.request.user.is_staff:
            return
        if not couple.memberships.filter(
            user=self.request.user,
            join_status=CoupleMembership.JoinStatus.ACTIVE,
        ).exists():
            raise serializers.ValidationError(
                {"couple": "Only an active couple-space member can change this setting."}
            )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        User.objects.select_for_update().get(pk=request.user.pk)
        data = serializer.validated_data
        existing = (
            Couple.objects.filter(
                created_by=request.user,
                status=Couple.Status.ACTIVE,
                name__iexact=data["name"],
                city__iexact=data.get("city", "Bhubaneswar"),
                relationship_start_date=data.get("relationship_start_date"),
                memberships__user=request.user,
                memberships__role=CoupleMembership.Role.OWNER,
                memberships__join_status=CoupleMembership.JoinStatus.ACTIVE,
            )
            .select_related("created_by")
            .prefetch_related("memberships__user")
            .distinct()
            .first()
        )
        if existing:
            return Response(
                self.get_serializer(existing).data,
                status=status.HTTP_200_OK,
            )
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        couple = self.get_object()
        self._require_active_member(couple)
        requested_status = request.data.get("status")
        if requested_status == Couple.Status.ACTIVE and couple.status != Couple.Status.ACTIVE:
            subscription, _ = Subscription.objects.get_or_create(user=request.user)
            if (
                not subscription.has_premium_access
                and CoupleMembership.objects.filter(
                    user=request.user,
                    join_status=CoupleMembership.JoinStatus.ACTIVE,
                    couple__status=Couple.Status.ACTIVE,
                )
                .exclude(couple=couple)
                .exists()
            ):
                raise serializers.ValidationError(
                    {"status": "The Free plan includes one active couple space."}
                )
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._require_active_member(self.get_object())
        return super().destroy(request, *args, **kwargs)

    @transaction.atomic
    def perform_create(self, serializer):
        User.objects.select_for_update().get(pk=self.request.user.pk)
        subscription, _ = Subscription.objects.get_or_create(user=self.request.user)
        if (
            not subscription.has_premium_access
            and CoupleMembership.objects.filter(
                user=self.request.user,
                join_status=CoupleMembership.JoinStatus.ACTIVE,
                couple__status=Couple.Status.ACTIVE,
            ).exists()
        ):
            raise serializers.ValidationError(
                {"couple": "The Free plan includes one active couple space."}
            )
        couple = serializer.save(created_by=self.request.user, status=Couple.Status.ACTIVE)
        CoupleMembership.objects.create(
            couple=couple,
            user=self.request.user,
            role=CoupleMembership.Role.OWNER,
        )
        audit(self.request, "couple.created", couple)

    def perform_destroy(self, instance):
        instance.status = Couple.Status.ARCHIVED
        instance.save(update_fields=("status", "updated_at"))
        audit(self.request, "couple.archived", instance)

    @action(detail=True, methods=("get",))
    def members(self, request, pk=None):
        couple = self.get_object()
        members = couple.memberships.filter(
            join_status=CoupleMembership.JoinStatus.ACTIVE
        ).select_related("user")
        return Response(
            CoupleMembershipSerializer(members, many=True, context={"request": request}).data
        )

    @action(detail=True, methods=("get",))
    def invitations(self, request, pk=None):
        couple = self.get_object()
        self._require_active_member(couple)
        invitations = couple.partner_invitations.order_by("-created_at")[:50]
        return Response(PartnerInvitationSerializer(invitations, many=True).data)

    @action(
        detail=True,
        methods=("post",),
        throttle_classes=(PartnerInviteUserThrottle, PartnerInviteRecipientThrottle),
    )
    def invite(self, request, pk=None):
        couple = self.get_object()
        self._require_active_member(couple)
        if not request.user.email_verified:
            raise serializers.ValidationError(
                {"email": "Verify your email before inviting a partner."}
            )
        if couple.memberships.filter(join_status=CoupleMembership.JoinStatus.ACTIVE).count() >= 2:
            raise serializers.ValidationError(
                {"couple": "This couple space already has two active members."}
            )
        input_serializer = PartnerInviteCreateSerializer(
            data=request.data, context={"request": request}
        )
        input_serializer.is_valid(raise_exception=True)
        email = input_serializer.validated_data["email"]
        if CoupleMembership.objects.filter(
            couple=couple,
            join_status=CoupleMembership.JoinStatus.ACTIVE,
            user__email__iexact=email,
        ).exists():
            raise serializers.ValidationError(
                {"email": "That email already belongs to an active member."}
            )
        PartnerInvitation.objects.filter(
            couple=couple,
            email__iexact=email,
            status=PartnerInvitation.Status.PENDING,
        ).update(status=PartnerInvitation.Status.REVOKED)
        kwargs = {
            "couple": couple,
            "email": email,
            "invited_by": request.user,
        }
        if "expires_at" in input_serializer.validated_data:
            kwargs["expires_at"] = input_serializer.validated_data["expires_at"]
        invitation, raw = PartnerInvitation.issue(**kwargs)
        transaction.on_commit(lambda: send_partner_invitation_email(invitation, raw))
        audit(request, "partner_invitation.created", invitation)
        data = PartnerInvitationSerializer(invitation).data
        data["invitation_url"] = f"{settings.FRONTEND_URL}/onboarding#partner_invitation={raw}"
        return Response(data, status=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "invitation_id",
                OpenApiTypes.UUID,
                OpenApiParameter.PATH,
                description="Partner invitation identifier.",
            )
        ]
    )
    @action(
        detail=True,
        methods=("post",),
        url_path=r"invitations/(?P<invitation_id>[^/.]+)/revoke",
    )
    def revoke_invitation(self, request, pk=None, invitation_id=None):
        couple = self.get_object()
        self._require_active_member(couple)
        invitation = couple.partner_invitations.filter(pk=invitation_id).first()
        if not invitation:
            raise serializers.ValidationError({"invitation": "Invitation not found."})
        invitation.status = PartnerInvitation.Status.REVOKED
        invitation.save(update_fields=("status", "updated_at"))
        audit(request, "partner_invitation.revoked", invitation)
        return Response(PartnerInvitationSerializer(invitation).data)

    @action(detail=True, methods=("post",))
    @transaction.atomic
    def leave(self, request, pk=None):
        couple = self.get_object()
        membership = couple.memberships.select_for_update().get(user=request.user)
        was_owner = membership.role == CoupleMembership.Role.OWNER
        remaining = (
            couple.memberships.select_for_update()
            .filter(join_status=CoupleMembership.JoinStatus.ACTIVE)
            .exclude(user=request.user)
        )
        survivor_membership = remaining.select_related("user").first()
        transition_couple_content(
            couple=couple,
            departing_user=request.user,
            survivor=survivor_membership.user if survivor_membership else None,
            detach_without_survivor=survivor_membership is None,
        )
        membership.join_status = CoupleMembership.JoinStatus.LEFT
        membership.save(update_fields=("join_status", "updated_at"))
        if was_owner and remaining.exists():
            remaining.update(role=CoupleMembership.Role.OWNER)
        if not remaining.exists():
            couple.status = Couple.Status.ARCHIVED
            couple.save(update_fields=("status", "updated_at"))
        audit(request, "couple.left", couple)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=("post",), url_path="invitations/accept")
    def accept_invitation(self, request):
        serializer = AcceptPartnerInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = accept_partner_invitation(
            user=request.user, raw_token=serializer.validated_data["token"]
        )
        audit(request, "partner_invitation.accepted", membership.couple)
        return Response(CoupleSerializer(membership.couple, context={"request": request}).data)
