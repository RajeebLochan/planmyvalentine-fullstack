from __future__ import annotations

import io
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import (
    AuditLog,
    Couple,
    CoupleMembership,
    DatePlan,
    MatchSession,
    Memory,
    Milestone,
    PartnerInvitation,
    SurpriseInvitation,
    UserPreference,
)
from .tasks import enqueue_transactional_email


def client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (forwarded.split(",", 1)[0].strip() or request.META.get("REMOTE_ADDR"))[:45]


def audit(request, action: str, target=None, **metadata) -> None:
    AuditLog.objects.create(
        actor=request.user if getattr(request.user, "is_authenticated", False) else None,
        action=action,
        target_type=target.__class__.__name__ if target else "",
        target_id=str(getattr(target, "pk", "")),
        ip_address=client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:300],
        metadata=metadata,
    )


def accessible_couple_ids(user):
    return CoupleMembership.objects.filter(
        user=user, join_status=CoupleMembership.JoinStatus.ACTIVE
    ).values_list("couple_id", flat=True)


def shared_or_owned_query(user, *, owner_field: str = "owner", couple_field: str = "couple"):
    return Q(**{owner_field: user, f"{couple_field}__isnull": True}) | Q(
        **{f"{couple_field}_id__in": accessible_couple_ids(user)}
    )


@transaction.atomic
def transition_couple_content(
    *, couple: Couple, departing_user, survivor=None, detach_without_survivor: bool = False
) -> None:
    """Move or detach shared content before a membership/account disappears."""
    SurpriseInvitation.objects.filter(
        creator=departing_user,
        date_plan__couple=couple,
    ).delete()
    PartnerInvitation.objects.filter(
        couple=couple,
        status=PartnerInvitation.Status.PENDING,
    ).update(status=PartnerInvitation.Status.REVOKED)
    UserPreference.objects.filter(user=departing_user, couple=couple).delete()

    if survivor:
        DatePlan.objects.filter(couple=couple, owner=departing_user).update(
            owner=survivor,
            preferences_snapshot={},
        )
        Milestone.objects.filter(couple=couple, owner=departing_user).update(owner=survivor)
        Memory.objects.filter(couple=couple, owner=departing_user).update(owner=survivor)
        MatchSession.objects.filter(couple=couple, created_by=departing_user).update(
            created_by=survivor
        )
        PartnerInvitation.objects.filter(couple=couple, invited_by=departing_user).update(
            invited_by=survivor
        )
        if couple.created_by_id == departing_user.id:
            couple.created_by = survivor
            couple.save(update_fields=("created_by", "updated_at"))
    elif detach_without_survivor:
        DatePlan.objects.filter(couple=couple, owner=departing_user).update(couple=None)
        Milestone.objects.filter(couple=couple, owner=departing_user).update(couple=None)
        Memory.objects.filter(couple=couple, owner=departing_user).update(couple=None)
        MatchSession.objects.filter(couple=couple, created_by=departing_user).update(couple=None)


@transaction.atomic
def accept_partner_invitation(*, user, raw_token: str) -> CoupleMembership:
    from .models import hash_secret

    invitation = (
        PartnerInvitation.objects.select_for_update()
        .select_related("couple")
        .filter(token_hash=hash_secret(raw_token))
        .first()
    )
    if invitation is None:
        raise ValidationError({"token": "This partner invitation is invalid."})
    if invitation.status != PartnerInvitation.Status.PENDING:
        raise ValidationError({"token": "This partner invitation is no longer available."})
    if invitation.is_expired:
        invitation.status = PartnerInvitation.Status.EXPIRED
        invitation.save(update_fields=("status", "updated_at"))
        raise ValidationError({"token": "This partner invitation has expired."})
    if invitation.email.lower() != user.email.lower():
        raise PermissionDenied("Sign in with the email address that was invited.")
    if not user.email_verified:
        raise PermissionDenied("Verify your email before joining a couple space.")
    existing_active = CoupleMembership.objects.filter(
        couple=invitation.couple,
        user=user,
        join_status=CoupleMembership.JoinStatus.ACTIVE,
    ).first()
    if existing_active:
        raise ValidationError({"couple": "You are already an active member of this couple space."})
    if invitation.couple.status != Couple.Status.ACTIVE:
        raise ValidationError({"couple": "This couple space is no longer active."})
    if (
        CoupleMembership.objects.filter(
            user=user,
            join_status=CoupleMembership.JoinStatus.ACTIVE,
        )
        .exclude(couple=invitation.couple)
        .exists()
    ):
        raise ValidationError(
            {"couple": "Leave your current active couple space before joining another."}
        )

    Couple.objects.select_for_update().get(pk=invitation.couple_id)
    active_count = CoupleMembership.objects.filter(
        couple=invitation.couple,
        join_status=CoupleMembership.JoinStatus.ACTIVE,
    ).count()
    # The user is not an active member here (checked above), so joining always
    # adds an active member, including when they are rejoining after leaving.
    if active_count >= 2:
        raise ValidationError({"couple": "This couple space already has two members."})
    membership, _ = CoupleMembership.objects.update_or_create(
        couple=invitation.couple,
        user=user,
        defaults={
            "role": CoupleMembership.Role.PARTNER,
            "join_status": CoupleMembership.JoinStatus.ACTIVE,
            "joined_at": timezone.now(),
        },
    )
    invitation.status = PartnerInvitation.Status.ACCEPTED
    invitation.accepted_by = user
    invitation.save(update_fields=("status", "accepted_by", "updated_at"))
    return membership


def send_partner_invitation_email(invitation: PartnerInvitation, raw_token: str) -> None:
    url = f"{settings.FRONTEND_URL}/onboarding#partner_invitation={raw_token}"
    enqueue_transactional_email(
        "You have been invited to PlanMyValentine",
        f"Join your private couple space using this link: {url}\n"
        f"This invitation expires on {invitation.expires_at:%d %b %Y %H:%M %Z}.",
        invitation.email,
    )


def sanitise_image(upload):
    if upload.size > settings.MAX_MEMORY_IMAGE_BYTES:
        raise ValidationError(
            {
                "image": f"Images must be no larger than {settings.MAX_MEMORY_IMAGE_BYTES // 1048576} MB."
            }
        )
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if getattr(upload, "content_type", "") not in allowed_types:
        raise ValidationError({"image": "Upload a JPEG, PNG, or WebP image."})
    try:
        upload.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(upload) as source:
                if source.width * source.height > 25_000_000:
                    raise ValidationError(
                        {"image": "Images may contain at most 25 million pixels."}
                    )
                source.verify()
        upload.seek(0)
        with Image.open(upload) as source:
            image = ImageOps.exif_transpose(source)
            image.load()
            output = io.BytesIO()
            extension = Path(upload.name).suffix.lower()
            image_format = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}.get(
                extension
            )
            if not image_format:
                raise ValidationError({"image": "Unsupported image extension."})
            if image_format == "JPEG" and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            image.save(output, format=image_format, quality=88, optimize=True)
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError,
    ) as exc:
        raise ValidationError({"image": "The uploaded image is invalid or corrupted."}) from exc
    return ContentFile(output.getvalue(), name=upload.name)


def memory_accessible_to(memory: Memory, user) -> bool:
    return memory.owner_id == user.id or (
        memory.couple_id
        and CoupleMembership.objects.filter(
            couple_id=memory.couple_id,
            user=user,
            join_status=CoupleMembership.JoinStatus.ACTIVE,
        ).exists()
    )


def _ics_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def plan_to_ics(plan, user) -> str:
    if not plan.plan_date or not plan.start_time:
        raise ValidationError({"plan_date": "A date and start time are required."})
    tz = ZoneInfo(getattr(user, "time_zone", "") or "Asia/Kolkata")
    start = datetime.combine(plan.plan_date, plan.start_time, tzinfo=tz)
    if plan.end_time:
        end = datetime.combine(plan.plan_date, plan.end_time, tzinfo=tz)
        if end <= start:
            end += timedelta(days=1)
    else:
        end = start + timedelta(hours=2)
    now = timezone.now()
    location = ", ".join(part for part in (plan.area, plan.city, plan.country) if part)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//PlanMyValentine//Date Plan//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{plan.id}@planmyvalentine.app",
        f"DTSTAMP:{now.astimezone(ZoneInfo('UTC')):%Y%m%dT%H%M%SZ}",
        f"DTSTART:{start.astimezone(ZoneInfo('UTC')):%Y%m%dT%H%M%SZ}",
        f"DTEND:{end.astimezone(ZoneInfo('UTC')):%Y%m%dT%H%M%SZ}",
        f"SUMMARY:{_ics_escape(plan.title)}",
        f"DESCRIPTION:{_ics_escape(plan.summary)}",
        f"LOCATION:{_ics_escape(location)}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]
    return "\r\n".join(lines)
