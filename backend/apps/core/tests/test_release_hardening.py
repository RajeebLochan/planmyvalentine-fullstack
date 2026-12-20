from datetime import date, timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.core.models import (
    AIUsageLog,
    Couple,
    DatePlan,
    MatchOption,
    MatchResponse,
    MatchSession,
    Milestone,
    Notification,
    Subscription,
)
from apps.core.tasks import dispatch_milestone_reminders


def _generation_payload(*, consent=False, surprise=False):
    return {
        "occasion": "Casual date",
        "country": "India",
        "city": "Bhubaneswar",
        "setting": "home",
        "date": (date.today() + timedelta(days=4)).isoformat(),
        "startTime": "18:00",
        "durationMinutes": 180,
        "budget": 1000,
        "currency": "INR",
        "moods": ["Meaningful"],
        "interests": ["Food"],
        "surpriseMode": surprise,
        "aiProcessingConsent": consent,
    }


@pytest.mark.django_db
def test_plan_and_match_generation_require_consent_and_count_match_usage(
    api_client, user, settings
):
    cache.clear()
    settings.AI_PROVIDER = "mock"
    api_client.force_authenticate(user)

    missing_plan_consent = api_client.post(
        "/api/v1/date-plans/generate/",
        _generation_payload(),
        format="json",
    )
    assert missing_plan_consent.status_code == 403
    assert missing_plan_consent.data["error"]["code"] == "ai_consent_required"
    assert not DatePlan.objects.filter(owner=user).exists()

    session = MatchSession.objects.create(
        created_by=user,
        status=MatchSession.Status.REVEALED,
        is_demo=True,
    )
    option = MatchOption.objects.create(
        session=session,
        category="food",
        label="Indian",
        demo_partner_response=MatchResponse.Choice.LIKE,
    )
    MatchResponse.objects.create(
        option=option,
        user=user,
        choice=MatchResponse.Choice.LIKE,
    )
    match_url = f"/api/v1/match-sessions/{session.id}/generate-plan/"
    missing_match_consent = api_client.post(
        match_url,
        _generation_payload(),
        format="json",
    )
    assert missing_match_consent.status_code == 403
    assert missing_match_consent.data["error"]["code"] == "ai_consent_required"
    assert not DatePlan.objects.filter(owner=user).exists()

    generated = api_client.post(
        match_url,
        _generation_payload(consent=True),
        format="json",
    )
    assert generated.status_code == 201, generated.data
    assert DatePlan.objects.filter(owner=user).count() == 1
    usage_log = AIUsageLog.objects.get(user=user)
    assert usage_log.feature == "match_date_plan"
    assert usage_log.success is True

    usage = api_client.get("/api/v1/ai/usage/")
    assert usage.status_code == 200
    assert usage.data["successful_plan_count"] == 1
    dashboard = api_client.get("/api/v1/dashboard/")
    assert dashboard.status_code == 200
    assert dashboard.data["ai_usage"]["successful_plan_count"] == 1


@pytest.mark.django_db
def test_surprise_generation_requires_active_premium(api_client, user, settings):
    cache.clear()
    settings.AI_PROVIDER = "mock"
    api_client.force_authenticate(user)
    payload = _generation_payload(consent=True, surprise=True)

    rejected = api_client.post(
        "/api/v1/date-plans/generate/",
        payload,
        format="json",
    )
    assert rejected.status_code == 403
    assert rejected.data["error"]["code"] == "premium_required"
    assert not DatePlan.objects.filter(owner=user).exists()

    subscription = Subscription.objects.get(user=user)
    subscription.plan = Subscription.Plan.PREMIUM
    subscription.status = Subscription.Status.ACTIVE
    subscription.billing_period_start = timezone.now()
    subscription.billing_period_end = timezone.now() + timedelta(days=30)
    subscription.save()

    generated = api_client.post(
        "/api/v1/date-plans/generate/",
        payload,
        format="json",
    )
    assert generated.status_code == 201, generated.data
    assert DatePlan.objects.filter(owner=user).count() == 1


@pytest.mark.django_db
def test_advanced_reminders_require_and_recheck_active_premium(api_client, user):
    api_client.force_authenticate(user)
    standard = api_client.post(
        "/api/v1/milestones/",
        {
            "title": "First meeting",
            "occasion": "First meeting",
            "date": (date.today() + timedelta(days=30)).isoformat(),
            "reminderDays": [7],
            "emailEnabled": False,
            "inAppEnabled": True,
        },
        format="json",
    )
    assert standard.status_code == 201, standard.data

    advanced_payload = {
        "title": "Anniversary",
        "occasion": "Relationship anniversary",
        "date": (date.today() + timedelta(days=2)).isoformat(),
        "reminderDays": [2],
        "emailEnabled": False,
        "inAppEnabled": True,
    }
    rejected = api_client.post(
        "/api/v1/milestones/",
        advanced_payload,
        format="json",
    )
    assert rejected.status_code == 400
    assert Milestone.objects.filter(owner=user).count() == 1

    subscription = Subscription.objects.get(user=user)
    subscription.plan = Subscription.Plan.PREMIUM
    subscription.status = Subscription.Status.ACTIVE
    subscription.billing_period_start = timezone.now()
    subscription.billing_period_end = timezone.now() + timedelta(days=30)
    subscription.save()
    created = api_client.post(
        "/api/v1/milestones/",
        advanced_payload,
        format="json",
    )
    assert created.status_code == 201, created.data
    milestone = Milestone.objects.get(pk=created.data["id"])

    subscription.plan = Subscription.Plan.FREE
    subscription.save(update_fields=("plan", "updated_at"))
    assert dispatch_milestone_reminders() == 0
    assert not Notification.objects.filter(data__milestone_id=str(milestone.id)).exists()

    subscription.plan = Subscription.Plan.PREMIUM
    subscription.save(update_fields=("plan", "updated_at"))
    assert dispatch_milestone_reminders() == 1
    assert (
        Notification.objects.filter(
            data__milestone_id=str(milestone.id),
            kind="milestone_reminder",
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_couple_create_retries_return_the_same_space(api_client, user):
    api_client.force_authenticate(user)
    payload = {
        "name": "Our Space",
        "city": "Bhubaneswar",
        "relationshipStartDate": "2024-02-14",
    }
    created = api_client.post("/api/v1/couples/", payload, format="json")
    assert created.status_code == 201, created.data

    retry = api_client.post(
        "/api/v1/couples/",
        {
            "name": "  our space  ",
            "city": "BHUBANESWAR",
            "relationshipStartDate": "2024-02-14",
        },
        format="json",
    )
    assert retry.status_code == 200, retry.data
    assert retry.data["id"] == created.data["id"]
    assert Couple.objects.filter(created_by=user).count() == 1

    different = api_client.post(
        "/api/v1/couples/",
        {
            "name": "A different space",
            "city": "Bhubaneswar",
            "relationshipStartDate": "2024-02-14",
        },
        format="json",
    )
    assert different.status_code == 400
    assert Couple.objects.filter(created_by=user).count() == 1


@pytest.mark.django_db
def test_contact_rejects_header_injection_and_hides_enqueue_failures(
    api_client, settings, monkeypatch
):
    cache.clear()
    settings.CONTACT_EMAIL = "contact@example.com"
    queued = []
    monkeypatch.setattr(
        "apps.core.views.payments.enqueue_transactional_email",
        lambda *args: queued.append(args),
    )
    base_payload = {
        "name": "Visitor",
        "email": "visitor@example.com",
        "subject": "Help",
        "message": "Could you help me plan a date?",
    }
    bad_name = api_client.post(
        "/api/v1/public/contact/",
        {**base_payload, "name": "Visitor\r\nBcc: target@example.com"},
        format="json",
    )
    bad_subject = api_client.post(
        "/api/v1/public/contact/",
        {**base_payload, "subject": "Help\nBcc: target@example.com"},
        format="json",
    )
    assert bad_name.status_code == 400
    assert bad_subject.status_code == 400
    assert queued == []

    def fail_enqueue(*_args):
        raise RuntimeError("queue unavailable")

    monkeypatch.setattr(
        "apps.core.views.payments.enqueue_transactional_email",
        fail_enqueue,
    )
    accepted = api_client.post(
        "/api/v1/public/contact/",
        base_payload,
        format="json",
    )
    assert accepted.status_code == 202
    assert accepted.data == {"detail": "Thanks. Your message has been received."}
