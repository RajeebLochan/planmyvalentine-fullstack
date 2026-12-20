from datetime import date, timedelta

import pytest
from django.utils import timezone

from apps.core.models import (
    Couple,
    CoupleMembership,
    DatePlan,
    Milestone,
    Notification,
    PartnerInvitation,
    SurpriseInvitation,
)
from apps.core.tasks import (
    MilestoneReminderEnqueueError,
    dispatch_milestone_reminders,
    purge_expired_tokens,
    send_milestone_email,
)


@pytest.mark.django_db
def test_milestone_reminder_is_idempotent(user):
    milestone = Milestone.objects.create(
        owner=user,
        title="Anniversary",
        occasion="Relationship anniversary",
        event_date=timezone.localdate() + timedelta(days=7),
        reminder_days=[7],
        email_enabled=False,
    )
    assert dispatch_milestone_reminders() == 1
    assert dispatch_milestone_reminders() == 0
    reminder = Notification.objects.get(user=user, kind="milestone_reminder")
    assert reminder.data["milestone_id"] == str(milestone.id)


@pytest.mark.django_db
def test_milestone_email_delivery_is_retry_configured_and_idempotent(user, monkeypatch):
    notification = Notification.objects.create(
        user=user,
        kind="milestone_reminder",
        channel=Notification.Channel.EMAIL,
        title="Upcoming: Anniversary",
        body="Anniversary is in seven days.",
        idempotency_key="milestone-email-delivery-test",
    )
    assert send_milestone_email.max_retries == 5
    assert send_milestone_email.autoretry_for == (Exception,)
    assert send_milestone_email.retry_backoff is True
    assert send_milestone_email.retry_jitter is True

    def fail_delivery(*_args, **_kwargs):
        raise RuntimeError("mail backend unavailable")

    monkeypatch.setattr("apps.core.tasks.send_mail", fail_delivery)
    with pytest.raises(RuntimeError):
        send_milestone_email.run.__wrapped__(str(notification.id))
    notification.refresh_from_db()
    assert notification.sent_at is None

    deliveries = []

    def deliver(*args, **kwargs):
        deliveries.append((args, kwargs))
        return 1

    monkeypatch.setattr("apps.core.tasks.send_mail", deliver)
    send_milestone_email.run(str(notification.id))
    send_milestone_email.run(str(notification.id))
    notification.refresh_from_db()
    assert notification.sent_at is not None
    assert len(deliveries) == 1


@pytest.mark.django_db
def test_dispatcher_recovers_an_existing_unsent_email_notification(user, monkeypatch):
    occurrence = timezone.localdate() + timedelta(days=7)
    milestone = Milestone.objects.create(
        owner=user,
        title="Anniversary",
        occasion="Relationship anniversary",
        event_date=occurrence,
        reminder_days=[7],
        email_enabled=True,
        in_app_enabled=False,
    )
    reminder_key = f"{occurrence.isoformat()}:7d"
    notification = Notification.objects.create(
        user=user,
        kind="milestone_reminder",
        channel=Notification.Channel.EMAIL,
        title="Upcoming: Anniversary",
        body="Anniversary is in seven days.",
        data={
            "milestone_id": str(milestone.id),
            "reminder_key": reminder_key,
        },
        idempotency_key=(f"milestone:{milestone.id}:{reminder_key}:{Notification.Channel.EMAIL}"),
    )
    queued = []
    monkeypatch.setattr(
        send_milestone_email,
        "apply_async",
        lambda **kwargs: queued.append(kwargs),
    )

    assert dispatch_milestone_reminders() == 0
    assert queued[0]["args"] == (str(notification.id),)

    notification.sent_at = timezone.now()
    notification.save(update_fields=("sent_at", "updated_at"))
    queued.clear()
    assert dispatch_milestone_reminders() == 0
    assert queued == []


@pytest.mark.django_db
def test_dispatcher_persists_and_requeues_after_enqueue_failure(user, monkeypatch):
    occurrence = timezone.localdate() + timedelta(days=7)
    Milestone.objects.create(
        owner=user,
        title="Anniversary",
        occasion="Relationship anniversary",
        event_date=occurrence,
        reminder_days=[7],
        email_enabled=True,
        in_app_enabled=False,
    )
    Milestone.objects.create(
        owner=user,
        title="First date",
        occasion="First date",
        event_date=occurrence,
        reminder_days=[7],
        email_enabled=True,
        in_app_enabled=False,
    )
    assert dispatch_milestone_reminders.max_retries == 5
    assert dispatch_milestone_reminders.autoretry_for == (MilestoneReminderEnqueueError,)
    assert dispatch_milestone_reminders.retry_backoff is True
    assert dispatch_milestone_reminders.retry_jitter is True

    attempted = []

    def fail_enqueue(*_args, **kwargs):
        attempted.append(kwargs["args"][0])
        raise RuntimeError("broker unavailable")

    monkeypatch.setattr(send_milestone_email, "apply_async", fail_enqueue)
    with pytest.raises(MilestoneReminderEnqueueError):
        dispatch_milestone_reminders.run.__wrapped__()
    notifications = list(
        Notification.objects.filter(
            user=user,
            kind="milestone_reminder",
            channel=Notification.Channel.EMAIL,
        )
    )
    assert len(notifications) == 2
    assert set(attempted) == {str(notification.id) for notification in notifications}
    assert all(notification.sent_at is None for notification in notifications)

    queued = []
    monkeypatch.setattr(
        send_milestone_email,
        "apply_async",
        lambda **kwargs: queued.append(kwargs),
    )
    assert dispatch_milestone_reminders() == 0
    assert {item["args"][0] for item in queued} == {
        str(notification.id) for notification in notifications
    }
    assert (
        Notification.objects.filter(
            user=user,
            kind="milestone_reminder",
            channel=Notification.Channel.EMAIL,
        ).count()
        == 2
    )


@pytest.mark.django_db
def test_dispatcher_retry_keeps_the_original_notification(user, monkeypatch):
    occurrence = timezone.localdate() + timedelta(days=7)
    Milestone.objects.create(
        owner=user,
        title="Anniversary",
        occasion="Relationship anniversary",
        event_date=occurrence,
        reminder_days=[7],
        email_enabled=True,
        in_app_enabled=False,
    )

    def fail_enqueue(**_kwargs):
        raise RuntimeError("broker unavailable")

    monkeypatch.setattr(send_milestone_email, "apply_async", fail_enqueue)
    with pytest.raises(MilestoneReminderEnqueueError):
        dispatch_milestone_reminders.run.__wrapped__()
    notification = Notification.objects.get(
        user=user,
        kind="milestone_reminder",
        channel=Notification.Channel.EMAIL,
    )
    assert notification.sent_at is None

    queued = []
    monkeypatch.setattr(
        send_milestone_email,
        "apply_async",
        lambda **kwargs: queued.append(kwargs),
    )
    assert dispatch_milestone_reminders() == 0
    assert queued[0]["args"] == (str(notification.id),)
    assert Notification.objects.filter(pk=notification.id).count() == 1


@pytest.mark.django_db
def test_expired_invitation_personal_data_is_purged_after_retention(user, settings):
    settings.INVITATION_RETENTION_DAYS = 30
    couple = Couple.objects.create(name="Private", created_by=user)
    CoupleMembership.objects.create(couple=couple, user=user, role=CoupleMembership.Role.OWNER)
    old = timezone.now() - timedelta(days=31)
    partner_invitation, _ = PartnerInvitation.issue(
        couple=couple,
        email="recipient@example.com",
        invited_by=user,
        expires_at=old,
    )
    plan = DatePlan.objects.create(
        owner=user,
        couple=couple,
        title="Private plan",
        occasion="Surprise",
        plan_date=date.today(),
    )
    surprise, _ = SurpriseInvitation.issue(
        date_plan=plan,
        creator=user,
        recipient_name="Recipient",
        sender_name="Sender",
        romantic_message="Private message",
        expires_at=old,
    )

    purge_expired_tokens()

    assert not PartnerInvitation.objects.filter(pk=partner_invitation.pk).exists()
    assert not SurpriseInvitation.objects.filter(pk=surprise.pk).exists()
