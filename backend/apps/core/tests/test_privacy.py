from datetime import date, timedelta

import pytest

from apps.core.models import (
    Couple,
    CoupleMembership,
    DatePlan,
    Memory,
    MemoryPrivateNote,
    SurpriseInvitation,
    UserPreference,
)


@pytest.fixture
def couple(user, partner):
    couple = Couple.objects.create(name="Private space", created_by=user)
    CoupleMembership.objects.create(couple=couple, user=user, role=CoupleMembership.Role.OWNER)
    CoupleMembership.objects.create(couple=couple, user=partner)
    return couple


@pytest.mark.django_db
def test_match_responses_are_private_and_results_only_mutual(api_client, user, partner, couple):
    api_client.force_authenticate(user)
    created = api_client.post("/api/v1/match-sessions/", {"couple": str(couple.id)}, format="json")
    session_id = created.data["id"]
    options = api_client.get(f"/api/v1/match-sessions/{session_id}/options/").data
    first, second = options[:2]
    for index, option in enumerate(options):
        choice = "like" if index == 0 else "dislike"
        api_client.post(
            f"/api/v1/match-sessions/{session_id}/respond/",
            {"optionId": option["id"], "choice": choice},
            format="json",
        )
    submitted = api_client.post(f"/api/v1/match-sessions/{session_id}/submit/", {}, format="json")
    assert submitted.data["ready"] is False
    assert api_client.get(f"/api/v1/match-sessions/{session_id}/results/").status_code == 409

    api_client.force_authenticate(partner)
    partner_options = api_client.get(f"/api/v1/match-sessions/{session_id}/options/").data
    assert partner_options[0]["my_response"] is None
    for index, option in enumerate(partner_options):
        choice = "maybe" if index == 0 else "skip"
        api_client.post(
            f"/api/v1/match-sessions/{session_id}/respond/",
            {"optionId": option["id"], "choice": choice},
            format="json",
        )
    submitted = api_client.post(f"/api/v1/match-sessions/{session_id}/submit/", {}, format="json")
    assert submitted.data["ready"] is True
    results = api_client.get(f"/api/v1/match-sessions/{session_id}/results/").data
    assert results["mutual_match_count"] == 1
    serialized = str(results).lower()
    assert "dislike" not in serialized


@pytest.mark.django_db
def test_surprise_invitation_pin_and_visibility(api_client, user):
    plan = DatePlan.objects.create(
        owner=user,
        title="Secret date",
        summary="Private itinerary",
        occasion="Surprise",
        plan_date=date.today() + timedelta(days=2),
        start_time="18:00",
        budget=1000,
    )
    invitation, raw = SurpriseInvitation.issue(
        date_plan=plan,
        creator=user,
        pin="4937",
        recipient_name="Guest",
        sender_name="Someone",
        visible_fields=["occasion", "date"],
    )
    api_client.force_authenticate(None)
    required = api_client.get(f"/api/v1/public/invitations/{raw}/")
    assert required.status_code == 403
    wrong = api_client.get(f"/api/v1/public/invitations/{raw}/", HTTP_X_INVITATION_PIN="0000")
    assert wrong.status_code == 403
    visible = api_client.get(f"/api/v1/public/invitations/{raw}/", HTTP_X_INVITATION_PIN="4937")
    assert visible.status_code == 200
    assert visible.data["occasion"] == "Surprise"
    assert "itinerary" not in visible.data
    assert "email" not in str(visible.data).lower()


@pytest.mark.django_db
def test_private_memory_notes_never_cross_users(api_client, user, partner, couple):
    memory = Memory.objects.create(
        owner=user,
        couple=couple,
        title="A shared day",
        memory_date=date.today(),
    )
    MemoryPrivateNote.objects.create(memory=memory, user=user, note="Only I see this")
    MemoryPrivateNote.objects.create(memory=memory, user=partner, note="Partner private")

    api_client.force_authenticate(user)
    owner_data = api_client.get(f"/api/v1/memories/{memory.id}/").data
    assert owner_data["private_note"] == "Only I see this"
    assert "Partner private" not in str(owner_data)

    api_client.force_authenticate(partner)
    partner_data = api_client.get(f"/api/v1/memories/{memory.id}/").data
    assert partner_data["private_note"] == "Partner private"
    assert "Only I see this" not in str(partner_data)


@pytest.mark.django_db
def test_preference_scope_cannot_be_moved_to_another_couple(api_client, user, partner):
    preference = UserPreference.objects.create(user=user)
    outsider_couple = Couple.objects.create(name="Other space", created_by=partner)
    CoupleMembership.objects.create(
        couple=outsider_couple,
        user=partner,
        role=CoupleMembership.Role.OWNER,
    )
    api_client.force_authenticate(user)

    response = api_client.patch(
        f"/api/v1/users/preferences/{preference.id}/",
        {"couple": str(outsider_couple.id)},
        format="json",
    )

    assert response.status_code == 400
    preference.refresh_from_db()
    assert preference.couple_id is None
