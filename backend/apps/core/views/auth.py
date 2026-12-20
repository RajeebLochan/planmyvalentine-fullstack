from __future__ import annotations

import json
from contextlib import suppress
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import logout
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from ..authentication import (
    clear_auth_cookies,
    enforce_csrf,
    set_auth_cookies,
)
from ..models import (
    AIUsageLog,
    AuditLog,
    Couple,
    CoupleMembership,
    DatePlan,
    DatePlanItem,
    EmailVerificationToken,
    MatchResponse,
    MatchSession,
    MatchSubmission,
    Memory,
    MemoryImage,
    MemoryPrivateNote,
    Milestone,
    Notification,
    PartnerInvitation,
    PasswordResetToken,
    PaymentOrder,
    Subscription,
    SurpriseInvitation,
    User,
    UserPreference,
    hash_secret,
)
from ..models.consent import ConsentRecord
from ..serializers import (
    CsrfTokenSerializer,
    EmailSerializer,
    EmptySerializer,
    LoginSerializer,
    PasswordResetSerializer,
    RegisterSerializer,
    TokenSerializer,
    UserSerializer,
)
from ..services import audit, transition_couple_content
from ..tasks import enqueue_transactional_email
from ..throttles import (
    AuthEmailRateThrottle,
    AuthRateThrottle,
    DataExportThrottle,
    VerificationResendThrottle,
)


def _tokens_for(user):
    refresh = RefreshToken.for_user(user)
    refresh["auth_version"] = user.auth_version
    return str(refresh.access_token), str(refresh)


class CsrfCookieView(APIView):
    serializer_class = CsrfTokenSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = ()

    def get(self, request):
        return Response({"csrf_token": get_token(request)})


class RegisterView(APIView):
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (AuthRateThrottle, AuthEmailRateThrottle)

    @extend_schema(request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request):
        enforce_csrf(request)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = serializer.save()
            verification, raw = EmailVerificationToken.issue(user, lifetime=timedelta(hours=24))
            transaction.on_commit(
                lambda: enqueue_transactional_email(
                    "Verify your PlanMyValentine email",
                    f"Verify your email: {settings.FRONTEND_URL}/verify-email#token={raw}\n"
                    f"This link expires at {verification.expires_at:%d %b %Y %H:%M %Z}.",
                    user.email,
                )
            )
        access, refresh = _tokens_for(user)
        response = Response(
            UserSerializer(user, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )
        set_auth_cookies(response, access=access, refresh=refresh)
        audit(request, "auth.register", user)
        audit(
            request,
            "consent.terms_privacy.granted",
            user,
            version=settings.TERMS_PRIVACY_VERSION,
        )
        return response


class LoginView(APIView):
    serializer_class = LoginSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (AuthRateThrottle, AuthEmailRateThrottle)

    def post(self, request):
        enforce_csrf(request)
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        access, refresh = _tokens_for(user)
        response = Response(UserSerializer(user, context={"request": request}).data)
        set_auth_cookies(response, access=access, refresh=refresh)
        request.user = user
        audit(request, "auth.login", user)
        return response


class RefreshView(APIView):
    serializer_class = EmptySerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (AuthRateThrottle, AuthEmailRateThrottle)

    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if not raw:
            raise serializers.ValidationError({"refresh": "The refresh cookie is missing."})
        try:
            old = RefreshToken(raw)
            user = User.objects.get(pk=old["user_id"], is_active=True)
            if int(old.get("auth_version", -1)) != user.auth_version:
                raise TokenError("Session revoked")
            old.blacklist()
            access, refresh = _tokens_for(user)
        except (TokenError, User.DoesNotExist) as exc:
            raise serializers.ValidationError(
                {"refresh": "The refresh session is invalid or expired."}
            ) from exc
        response = Response({"detail": "Session refreshed."})
        set_auth_cookies(response, access=access, refresh=refresh)
        return response


class LogoutView(APIView):
    serializer_class = EmptySerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        enforce_csrf(request)
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if raw:
            with suppress(TokenError):
                RefreshToken(raw).blacklist()
        if request.user.is_authenticated:
            audit(request, "auth.logout", request.user)
        logout(request)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_auth_cookies(response)
        return response


class VerifyEmailView(APIView):
    serializer_class = TokenSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (AuthRateThrottle, AuthEmailRateThrottle)

    def post(self, request):
        enforce_csrf(request)
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = (
            EmailVerificationToken.objects.select_related("user")
            .filter(token_hash=hash_secret(serializer.validated_data["token"]))
            .first()
        )
        if not token or not token.is_valid:
            raise serializers.ValidationError(
                {"token": "This verification link is invalid or expired."}
            )
        token.user.email_verified = True
        token.user.save(update_fields=("email_verified", "updated_at"))
        token.used_at = timezone.now()
        token.save(update_fields=("used_at", "updated_at"))
        return Response({"detail": "Email verified."})


class ResendVerificationView(APIView):
    serializer_class = EmptySerializer
    throttle_classes = (VerificationResendThrottle,)

    def post(self, request):
        if request.user.email_verified:
            return Response({"detail": "Your email address is already verified."})
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).update(
                used_at=timezone.now()
            )
            verification, raw = EmailVerificationToken.issue(user, lifetime=timedelta(hours=24))
            transaction.on_commit(
                lambda: enqueue_transactional_email(
                    "Verify your PlanMyValentine email",
                    f"Verify your email: {settings.FRONTEND_URL}/verify-email#token={raw}\n"
                    f"This link expires at {verification.expires_at:%d %b %Y %H:%M %Z}.",
                    user.email,
                )
            )
        audit(request, "auth.verification_resent", user)
        return Response({"detail": "A fresh verification link has been sent."})


class ForgotPasswordView(APIView):
    serializer_class = EmailSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (AuthRateThrottle, AuthEmailRateThrottle)

    def post(self, request):
        enforce_csrf(request)
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"], is_active=True
        ).first()
        if user:
            PasswordResetToken.objects.filter(user=user, used_at__isnull=True).update(
                used_at=timezone.now()
            )
            token, raw = PasswordResetToken.issue(user, lifetime=timedelta(hours=1))
            transaction.on_commit(
                lambda: enqueue_transactional_email(
                    "Reset your PlanMyValentine password",
                    f"Reset your password: {settings.FRONTEND_URL}/reset-password#token={raw}\n"
                    f"This link expires at {token.expires_at:%d %b %Y %H:%M %Z}.",
                    user.email,
                )
            )
        return Response({"detail": "If that email is registered, a reset link has been sent."})


class ResetPasswordView(APIView):
    serializer_class = PasswordResetSerializer
    authentication_classes = ()
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (AuthRateThrottle, AuthEmailRateThrottle)

    def post(self, request):
        enforce_csrf(request)
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            token = (
                PasswordResetToken.objects.select_for_update()
                .select_related("user")
                .filter(token_hash=hash_secret(serializer.validated_data["token"]))
                .first()
            )
            if not token or not token.is_valid:
                raise serializers.ValidationError(
                    {"token": "This reset link is invalid or expired."}
                )
            token.user.set_password(serializer.validated_data["new_password"])
            token.user.auth_version += 1
            token.user.save(update_fields=("password", "auth_version", "updated_at"))
            PasswordResetToken.objects.filter(user=token.user, used_at__isnull=True).update(
                used_at=timezone.now()
            )
            OutstandingToken.objects.filter(user=token.user).delete()
        return Response({"detail": "Password reset. Sign in with your new password."})


class UserMeView(APIView):
    serializer_class = UserSerializer

    class DeleteSerializer(serializers.Serializer):
        password = serializers.CharField(write_only=True, trim_whitespace=False)
        confirmation = serializers.CharField()

        def validate_confirmation(self, value):
            if value != "DELETE":
                raise serializers.ValidationError('Enter "DELETE" to confirm.')
            return value

    def get(self, request):
        return Response(UserSerializer(request.user, context={"request": request}).data)

    def patch(self, request):
        serializer = UserSerializer(
            request.user, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit(request, "account.profile_updated", request.user)
        return Response(serializer.data)

    def delete(self, request):
        serializer = self.DeleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["password"]):
            raise serializers.ValidationError({"password": "Password is incorrect."})
        user = request.user
        user_id = str(user.pk)
        with transaction.atomic():
            memberships = list(
                user.couple_memberships.select_for_update()
                .select_related("couple")
                .filter(join_status="active")
            )
            for membership in memberships:
                remaining = (
                    CoupleMembership.objects.select_for_update()
                    .filter(
                        couple=membership.couple,
                        join_status=CoupleMembership.JoinStatus.ACTIVE,
                    )
                    .exclude(user=user)
                )
                survivor_membership = remaining.select_related("user").first()
                transition_couple_content(
                    couple=membership.couple,
                    departing_user=user,
                    survivor=(survivor_membership.user if survivor_membership else None),
                )
                if membership.role == CoupleMembership.Role.OWNER:
                    remaining.update(role=CoupleMembership.Role.OWNER)
                if not remaining.exists():
                    membership.couple.delete()
            audit(request, "account.deleted", user)
            AuditLog.objects.filter(
                Q(actor=user) | Q(target_type="User", target_id=user_id)
            ).update(
                actor=None,
                target_id="",
                ip_address=None,
                user_agent="",
                metadata={},
            )
            user.delete()
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_auth_cookies(response)
        return response


class UserDataExportView(APIView):
    serializer_class = EmptySerializer
    throttle_classes = (DataExportThrottle,)

    def get(self, request):
        user = request.user
        data = {
            "exported_at": timezone.now(),
            "user": UserSerializer(user, context={"request": request}).data,
            "preferences": list(UserPreference.objects.filter(user=user).values()),
            "consents": list(
                ConsentRecord.objects.filter(user=user).values(
                    "kind",
                    "version",
                    "granted",
                    "granted_at",
                    "revoked_at",
                    "source",
                    "created_at",
                    "updated_at",
                )
            ),
            "payment_orders": list(
                PaymentOrder.objects.filter(user=user).values(
                    "id",
                    "plan",
                    "amount_subunits",
                    "currency",
                    "provider",
                    "status",
                    "receipt",
                    "provider_order_id",
                    "provider_payment_id",
                    "paid_at",
                    "created_at",
                    "updated_at",
                )
            ),
            "couple_memberships": list(CoupleMembership.objects.filter(user=user).values()),
            "couples": list(Couple.objects.filter(memberships__user=user).distinct().values()),
            "owned_date_plans": list(DatePlan.objects.filter(owner=user).values()),
            "owned_date_plan_items": list(
                DatePlanItem.objects.filter(date_plan__owner=user).values()
            ),
            "owned_memories": list(Memory.objects.filter(owner=user).values()),
            "private_memory_notes": list(MemoryPrivateNote.objects.filter(user=user).values()),
            "memory_images": list(
                MemoryImage.objects.filter(owner=user).values(
                    "id",
                    "memory_id",
                    "original_name",
                    "alt_text",
                    "content_type",
                    "byte_size",
                    "created_at",
                )
            ),
            "match_responses": list(MatchResponse.objects.filter(user=user).values()),
            "match_submissions": list(MatchSubmission.objects.filter(user=user).values()),
            "created_match_sessions": list(MatchSession.objects.filter(created_by=user).values()),
            "partner_invitations": list(
                PartnerInvitation.objects.filter(Q(invited_by=user) | Q(accepted_by=user)).values(
                    "id",
                    "couple_id",
                    "email",
                    "expires_at",
                    "status",
                    "invited_by_id",
                    "accepted_by_id",
                    "created_at",
                    "updated_at",
                )
            ),
            "created_invitations": list(
                SurpriseInvitation.objects.filter(creator=user).values(
                    "id",
                    "date_plan_id",
                    "theme",
                    "visible_fields",
                    "recipient_name",
                    "sender_name",
                    "occasion",
                    "dress_code",
                    "what_to_bring",
                    "meeting_location",
                    "romantic_message",
                    "clues",
                    "reveal_at",
                    "expires_at",
                    "rsvp_status",
                    "rsvp_name",
                    "rsvp_message",
                    "responded_at",
                    "revoked_at",
                    "created_at",
                    "updated_at",
                )
            ),
            "milestones": list(Milestone.objects.filter(owner=user).values()),
            "notifications": list(Notification.objects.filter(user=user).values()),
            "subscription": list(Subscription.objects.filter(user=user).values()),
            "ai_usage": list(AIUsageLog.objects.filter(user=user).values()),
            "audit_logs": list(
                AuditLog.objects.filter(actor=user).values(
                    "id",
                    "action",
                    "target_type",
                    "target_id",
                    "metadata",
                    "created_at",
                )
            ),
        }
        audit(request, "account.data_exported", user)
        payload = json.dumps(data, cls=DjangoJSONEncoder, indent=2)
        response = HttpResponse(payload, content_type="application/json")
        response["Content-Disposition"] = 'attachment; filename="planmyvalentine-export.json"'
        response["Cache-Control"] = "no-store"
        return response
