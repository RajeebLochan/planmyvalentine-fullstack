from datetime import date, timedelta

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.core.models import (
    Couple,
    CoupleMembership,
    DatePlan,
    PartnerInvitation,
    User,
)


@pytest.mark.django_db
def test_couple_permissions_and_partner_acceptance(api_client, user, partner):
    api_client.force_authenticate(user)
    created = api_client.post(
        "/api/v1/couples/",
        {"name": "Our space", "city": "Bhubaneswar"},
        format="json",
    )
    assert created.status_code == 201
    couple = Couple.objects.get(pk=created.data["id"])

    outsider = User.objects.create_user(email="outsider@example.com", password="Outsider-pass-492!")
    api_client.force_authenticate(outsider)
    assert api_client.get(f"/api/v1/couples/{couple.id}/").status_code == 404

    invitation, raw = PartnerInvitation.issue(couple=couple, email=partner.email, invited_by=user)
    api_client.force_authenticate(partner)
    accepted = api_client.post("/api/v1/couples/invitations/accept/", {"token": raw}, format="json")
    assert accepted.status_code == 200
    invitation.refresh_from_db()
    assert invitation.status == PartnerInvitation.Status.ACCEPTED
    assert couple.memberships.filter(
        user=partner, join_status=CoupleMembership.JoinStatus.ACTIVE
    ).exists()


@pytest.mark.django_db
def test_maximum_two_active_members_enforced(user, partner):
    couple = Couple.objects.create(name="Two only", created_by=user)
    CoupleMembership.objects.create(couple=couple, user=user, role=CoupleMembership.Role.OWNER)
    CoupleMembership.objects.create(couple=couple, user=partner)
    third = User.objects.create_user(email="third@example.com", password="Third-pass-249!")
    with pytest.raises(DjangoValidationError):
        CoupleMembership.objects.create(couple=couple, user=third)


@pytest.mark.django_db
def test_partners_have_equal_shared_space_control(api_client, user, partner):
    couple = Couple.objects.create(name="Shared control", created_by=user)
    CoupleMembership.objects.create(couple=couple, user=user, role=CoupleMembership.Role.OWNER)
    CoupleMembership.objects.create(couple=couple, user=partner)
    invitation, _ = PartnerInvitation.issue(
        couple=couple, email="future@example.com", invited_by=user
    )
    api_client.force_authenticate(partner)
    assert (
        api_client.patch(
            f"/api/v1/couples/{couple.id}/", {"name": "Changed"}, format="json"
        ).status_code
        == 200
    )
    assert api_client.get(f"/api/v1/couples/{couple.id}/invitations/").status_code == 200
    assert (
        api_client.post(
            f"/api/v1/couples/{couple.id}/invitations/{invitation.id}/revoke/"
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"/api/v1/couples/{couple.id}/invite/",
            {"email": "third@example.com"},
            format="json",
        ).status_code
        == 400
    )


@pytest.mark.django_db
def test_user_in_active_couple_cannot_accept_another_invite(api_client, user, partner):
    first = Couple.objects.create(name="First", created_by=partner)
    CoupleMembership.objects.create(couple=first, user=partner, role=CoupleMembership.Role.OWNER)
    CoupleMembership.objects.create(couple=first, user=user)
    second = Couple.objects.create(name="Second", created_by=partner)
    CoupleMembership.objects.create(couple=second, user=partner, role=CoupleMembership.Role.OWNER)
    invitation, raw = PartnerInvitation.issue(couple=second, email=user.email, invited_by=partner)
    api_client.force_authenticate(user)
    response = api_client.post("/api/v1/couples/invitations/accept/", {"token": raw}, format="json")
    assert response.status_code == 400


@pytest.mark.django_db
def test_owner_leave_promotes_remaining_partner(api_client, user, partner):
    couple = Couple.objects.create(name="Transferable", created_by=user)
    CoupleMembership.objects.create(couple=couple, user=user, role=CoupleMembership.Role.OWNER)
    partner_membership = CoupleMembership.objects.create(couple=couple, user=partner)
    api_client.force_authenticate(user)
    assert api_client.post(f"/api/v1/couples/{couple.id}/leave/").status_code == 204
    partner_membership.refresh_from_db()
    assert partner_membership.role == CoupleMembership.Role.OWNER


@pytest.mark.django_db
def test_date_plan_crud_and_mock_generation(api_client, user, settings):
    settings.AI_PROVIDER = "mock"
    api_client.force_authenticate(user)
    response = api_client.post(
        "/api/v1/date-plans/generate/",
        {
            "occasion": "Casual date",
            "customOccasion": "",
            "country": "India",
            "city": "Bhubaneswar",
            "locality": "",
            "startLocation": "",
            "radiusKm": 10,
            "setting": "home",
            "date": (date.today() + timedelta(days=4)).isoformat(),
            "startTime": "18:00",
            "durationHours": 3,
            "timing": "fixed",
            "dayPart": "evening",
            "budget": 1000,
            "currency": "INR",
            "transportIncluded": True,
            "spendingLevel": "balanced",
            "moods": ["Meaningful"],
            "interests": ["Food"],
            "foodPreferences": "Indian",
            "diet": "vegetarian",
            "allergies": "",
            "avoid": "",
            "accessibility": "",
            "transportMode": "cab",
            "environment": "either",
            "alcoholFree": True,
            "privacy": "private",
            "surpriseMode": False,
            "notes": "",
            "aiProcessingConsent": True,
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    plan = DatePlan.objects.get(pk=response.data["id"])
    assert plan.items.count() == 2
    assert plan.estimated_total <= plan.budget
    assert response.data["itinerary"]

    completed = api_client.post(f"/api/v1/date-plans/{plan.id}/complete/", {}, format="json")
    assert completed.status_code == 200
    assert completed.data["status"] == DatePlan.Status.COMPLETED


@pytest.mark.django_db
def test_full_plan_regeneration_reuses_saved_constraints(api_client, user, monkeypatch):
    plan = DatePlan.objects.create(
        owner=user,
        title="Saved plan",
        occasion="Anniversary",
        city="Bhubaneswar",
        plan_date=date.today() + timedelta(days=8),
        start_time="18:30",
        budget=1500,
        preferences_snapshot={
            "occasion": "Anniversary",
            "country": "India",
            "city": "Bhubaneswar",
            "area": "Saheed Nagar",
            "setting": "outside",
            "date": (date.today() + timedelta(days=8)).isoformat(),
            "start_time": "18:30:00",
            "duration_minutes": 180,
            "total_budget": "1500.00",
            "currency": "INR",
            "moods": ["Meaningful"],
            "dietary_preference": "vegetarian",
            "allergies": ["peanuts"],
            "accessibility_requirements": ["step-free access"],
            "alcohol_free": True,
        },
    )
    captured = {}

    def capture_generation(*, plan, user, request_data, feature, item_id=None):
        captured.update(request_data)
        assert feature == "date_plan"
        assert item_id is None
        return plan

    monkeypatch.setattr(
        "apps.core.views.planning.generate_and_apply_plan",
        capture_generation,
    )
    api_client.force_authenticate(user)
    response = api_client.post(
        f"/api/v1/date-plans/{plan.id}/regenerate/",
        {"aiProcessingConsent": True, "totalBudget": 1800},
        format="json",
    )

    assert response.status_code == 200, response.data
    assert captured["city"] == "Bhubaneswar"
    assert captured["area"] == "Saheed Nagar"
    assert captured["dietary_preference"] == "vegetarian"
    assert captured["allergies"] == ["peanuts"]
    assert captured["accessibility_requirements"] == ["step-free access"]
    assert captured["alcohol_free"] is True
    assert captured["total_budget"] == 1800


@pytest.mark.django_db
def test_ics_export_handles_midnight(api_client, user):
    plan = DatePlan.objects.create(
        owner=user,
        title="Late date",
        occasion="Casual",
        plan_date=date.today() + timedelta(days=1),
        start_time="23:30",
        budget=0,
    )
    api_client.force_authenticate(user)
    response = api_client.get(f"/api/v1/date-plans/{plan.id}/calendar/")
    assert response.status_code == 200
    assert b"BEGIN:VCALENDAR" in response.content


@pytest.mark.django_db
def test_former_member_cannot_rejoin_a_full_couple(api_client, user, partner):
    couple = Couple.objects.create(name="Full again", created_by=user)
    CoupleMembership.objects.create(couple=couple, user=user, role=CoupleMembership.Role.OWNER)
    CoupleMembership.objects.create(
        couple=couple, user=partner, join_status=CoupleMembership.JoinStatus.LEFT
    )
    third = User.objects.create_user(
        email="third@example.com", password="Third-pass-249!", email_verified=True
    )
    CoupleMembership.objects.create(couple=couple, user=third)
    _, raw = PartnerInvitation.issue(couple=couple, email=partner.email, invited_by=user)
    api_client.force_authenticate(partner)
    response = api_client.post(
        "/api/v1/couples/invitations/accept/", {"token": raw}, format="json"
    )
    assert response.status_code == 400
    assert not couple.memberships.filter(
        user=partner, join_status=CoupleMembership.JoinStatus.ACTIVE
    ).exists()


@pytest.mark.django_db
def test_complete_validates_actual_total(api_client, user):
    plan = DatePlan.objects.create(owner=user, title="Dinner", occasion="Date night")
    api_client.force_authenticate(user)
    for bad in ("not-a-number", "-5"):
        response = api_client.post(
            f"/api/v1/date-plans/{plan.id}/complete/", {"actual_total": bad}, format="json"
        )
        assert response.status_code == 400
    plan.refresh_from_db()
    assert plan.status != DatePlan.Status.COMPLETED
    response = api_client.post(
        f"/api/v1/date-plans/{plan.id}/complete/", {"actual_total": "1250.50"}, format="json"
    )
    assert response.status_code == 200
    plan.refresh_from_db()
    assert plan.status == DatePlan.Status.COMPLETED
    assert str(plan.actual_total) == "1250.50"
