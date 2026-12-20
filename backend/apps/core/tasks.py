from __future__ import annotations

import logging
from datetime import date, timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    EmailVerificationToken,
    Milestone,
    Notification,
    PartnerInvitation,
    PasswordResetToken,
    Subscription,
    SurpriseInvitation,
)
from .models.base import default_reminder_days

logger = logging.getLogger(__name__)


class MilestoneReminderEnqueueError(RuntimeError):
    pass


@shared_task(
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def send_transactional_email(subject: str, body: str, recipient: str) -> None:
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        [recipient],
        fail_silently=False,
    )


def enqueue_transactional_email(subject: str, body: str, recipient: str) -> None:
    try:
        send_transactional_email.apply_async(
            args=(subject, body, recipient), argsrepr="(<redacted email payload>)"
        )
    except Exception:
        logger.exception("Unable to enqueue transactional email")


def _next_occurrence(milestone: Milestone, today: date):
    event = milestone.event_date
    if milestone.recurrence == Milestone.Recurrence.NONE:
        return event if event >= today else None
    try:
        current = event.replace(year=today.year)
    except ValueError:
        current = date(today.year, 2, 28)
    if current < today:
        try:
            current = event.replace(year=today.year + 1)
        except ValueError:
            current = date(today.year + 1, 2, 28)
    return current


@shared_task(
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def send_milestone_email(notification_id: str) -> None:
    with transaction.atomic():
        notification = (
            Notification.objects.select_for_update()
            .select_related("user")
            .filter(
                pk=notification_id,
                kind="milestone_reminder",
                channel=Notification.Channel.EMAIL,
            )
            .first()
        )
        if not notification or notification.sent_at is not None:
            return
        sent_count = send_mail(
            notification.title,
            notification.body,
            settings.DEFAULT_FROM_EMAIL,
            [notification.user.email],
            fail_silently=False,
        )
        if sent_count != 1:
            raise RuntimeError("The milestone reminder email was not accepted.")
        notification.sent_at = timezone.now()
        notification.save(update_fields=("sent_at", "updated_at"))


def _enqueue_milestone_email(notification: Notification) -> bool:
    try:
        send_milestone_email.apply_async(
            args=(str(notification.id),),
            argsrepr="(<notification id>)",
        )
    except Exception:
        logger.exception(
            "Unable to enqueue milestone reminder email",
            extra={"notification_id": str(notification.id)},
        )
        return False
    return True


@shared_task(
    autoretry_for=(MilestoneReminderEnqueueError,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def dispatch_milestone_reminders() -> int:
    today = timezone.localdate()
    now = timezone.now()
    created_count = 0
    for milestone in Milestone.objects.filter(active=True).select_related(
        "owner", "owner__subscription"
    ):
        preferences = milestone.owner.notification_preferences or {}
        milestone_preference = preferences.get("milestones", True)
        if isinstance(milestone_preference, dict):
            in_app_preference = milestone_preference.get("in_app", True)
            email_preference = milestone_preference.get("email", True)
        else:
            in_app_preference = bool(milestone_preference)
            email_preference = bool(milestone_preference)
        channels = []
        if milestone.in_app_enabled and in_app_preference:
            channels.append(Notification.Channel.IN_APP)
        if milestone.email_enabled and email_preference and milestone.owner.email_verified:
            channels.append(Notification.Channel.EMAIL)
        if not channels:
            continue
        occurrence = _next_occurrence(milestone, today)
        due_keys: list[str] = []
        try:
            premium_active = milestone.owner.subscription.has_premium_access
        except Subscription.DoesNotExist:
            premium_active = False
        if occurrence:
            days_until = (occurrence - today).days
            if days_until in milestone.reminder_days and (
                days_until in default_reminder_days() or premium_active
            ):
                due_keys.append(f"{occurrence.isoformat()}:{days_until}d")
        if premium_active and milestone.custom_reminder_at and milestone.custom_reminder_at <= now:
            due_keys.append(f"custom:{milestone.custom_reminder_at.isoformat()}")
        for key in due_keys:
            for channel in channels:
                notification, created = Notification.objects.get_or_create(
                    idempotency_key=f"milestone:{milestone.id}:{key}:{channel}",
                    defaults={
                        "user": milestone.owner,
                        "kind": "milestone_reminder",
                        "channel": channel,
                        "title": f"Upcoming: {milestone.title}",
                        "body": (
                            f"{milestone.title} is on {occurrence:%d %B %Y}."
                            if occurrence
                            else f"Remember {milestone.title}."
                        ),
                        "data": {
                            "milestone_id": str(milestone.id),
                            "reminder_key": key,
                        },
                    },
                )
                if created:
                    created_count += 1
    unsent_email_notifications = Notification.objects.filter(
        kind="milestone_reminder",
        channel=Notification.Channel.EMAIL,
        sent_at__isnull=True,
    ).only("id")
    enqueue_failed = False
    for notification in unsent_email_notifications:
        if not _enqueue_milestone_email(notification):
            enqueue_failed = True
    if enqueue_failed:
        raise MilestoneReminderEnqueueError(
            "One or more milestone reminder emails could not be enqueued."
        )
    return created_count


@shared_task
def purge_expired_tokens() -> int:
    now = timezone.now()
    retention_cutoff = now - timedelta(days=settings.INVITATION_RETENTION_DAYS)
    deleted = 0
    for model in (EmailVerificationToken, PasswordResetToken):
        count, _ = model.objects.filter(expires_at__lt=now).delete()
        deleted += count
    PartnerInvitation.objects.filter(
        status=PartnerInvitation.Status.PENDING, expires_at__lt=now
    ).update(status=PartnerInvitation.Status.EXPIRED)
    count, _ = PartnerInvitation.objects.filter(
        Q(expires_at__lt=retention_cutoff)
        | Q(
            status__in=(
                PartnerInvitation.Status.ACCEPTED,
                PartnerInvitation.Status.REVOKED,
                PartnerInvitation.Status.EXPIRED,
            ),
            updated_at__lt=retention_cutoff,
        )
    ).delete()
    deleted += count
    count, _ = SurpriseInvitation.objects.filter(
        Q(expires_at__lt=retention_cutoff) | Q(revoked_at__lt=retention_cutoff)
    ).delete()
    deleted += count
    return deleted
