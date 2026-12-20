from datetime import date, timedelta

import pytest
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.core.models import (
    Couple,
    CoupleMembership,
    DatePlan,
    MatchSession,
    Memory,
    MemoryImage,
    MemoryPrivateNote,
    Milestone,
    PartnerInvitation,
    SurpriseInvitation,
)


def _couple(user, partner):
    couple = Couple.objects.create(name="Shared home", created_by=user)
    CoupleMembership.objects.create(couple=couple, user=user, role=CoupleMembership.Role.OWNER)
    CoupleMembership.objects.create(couple=couple, user=partner)
    return couple


def _shared_records(user, partner, couple):
    plan = DatePlan.objects.create(
        owner=user,
        couple=couple,
        title="Shared plan",
        occasion="Anniversary",
        plan_date=date.today() + timedelta(days=2),
        preferences_snapshot={
            "additional_notes": "Private health detail",
            "allergies": ["Sensitive allergy"],
            "start_location": "Private home address",
        },
    )
    milestone = Milestone.objects.create(
        owner=user,
        couple=couple,
        title="Shared milestone",
        occasion="Anniversary",
        event_date=date.today() + timedelta(days=10),
        email_enabled=False,
    )
    memory = Memory.objects.create(
        owner=user,
        couple=couple,
        title="Shared memory",
        memory_date=date.today(),
    )
    partner_note = MemoryPrivateNote.objects.create(
        memory=memory, user=partner, note="Keep this private note"
    )
    partner_image = MemoryImage.objects.create(
        memory=memory,
        owner=partner,
        image=ContentFile(b"partner image", name="partner.jpg"),
        original_name="partner.jpg",
    )
    departing_image = MemoryImage.objects.create(
        memory=memory,
        owner=user,
        image=ContentFile(b"departing image", name="departing.jpg"),
        original_name="departing.jpg",
    )
    session = MatchSession.objects.create(created_by=user, couple=couple)
    invitation, raw = SurpriseInvitation.issue(
        date_plan=plan,
        creator=user,
        recipient_name="Guest",
        sender_name="Owner",
    )
    return {
        "plan": plan,
        "milestone": milestone,
        "memory": memory,
        "partner_note": partner_note,
        "partner_image": partner_image,
        "departing_image": departing_image,
        "session": session,
        "invitation": invitation,
        "raw": raw,
    }


@pytest.mark.django_db
def test_account_deletion_preserves_shared_partner_records(
    api_client, user, partner, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    couple = _couple(user, partner)
    records = _shared_records(user, partner, couple)
    api_client.force_authenticate(user)
    response = api_client.delete(
        "/api/v1/users/me/",
        {"password": "Strong-test-pass-493!", "confirmation": "DELETE"},
        format="json",
    )
    assert response.status_code == 204

    for name, model, owner_field in (
        ("plan", DatePlan, "owner_id"),
        ("milestone", Milestone, "owner_id"),
        ("memory", Memory, "owner_id"),
        ("session", MatchSession, "created_by_id"),
    ):
        preserved = model.objects.get(pk=records[name].pk)
        assert getattr(preserved, owner_field) == partner.id
    assert DatePlan.objects.get(pk=records["plan"].pk).preferences_snapshot == {}
    assert MemoryPrivateNote.objects.filter(pk=records["partner_note"].pk).exists()
    assert MemoryImage.objects.filter(pk=records["partner_image"].pk).exists()
    assert not MemoryImage.objects.filter(pk=records["departing_image"].pk).exists()
    assert not SurpriseInvitation.objects.filter(pk=records["invitation"].pk).exists()


@pytest.mark.django_db
def test_leaving_removes_access_and_transfers_shared_content(
    api_client, user, partner, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    couple = _couple(user, partner)
    records = _shared_records(user, partner, couple)
    api_client.force_authenticate(user)
    assert api_client.post(f"/api/v1/couples/{couple.id}/leave/").status_code == 204

    assert api_client.get(f"/api/v1/date-plans/{records['plan'].id}/").status_code == 404
    assert api_client.get(f"/api/v1/milestones/{records['milestone'].id}/").status_code == 404
    assert api_client.get(f"/api/v1/memories/{records['memory'].id}/").status_code == 404
    assert (
        api_client.get(f"/api/v1/memory-images/{records['partner_image'].id}/").status_code == 404
    )
    assert api_client.get("/api/v1/surprise-invitations/").data == []

    api_client.force_authenticate(partner)
    assert api_client.get(f"/api/v1/date-plans/{records['plan'].id}/").status_code == 200
    assert api_client.get(f"/api/v1/memories/{records['memory'].id}/").status_code == 200
    assert not SurpriseInvitation.objects.filter(pk=records["invitation"].pk).exists()


@pytest.mark.django_db
def test_deleting_shared_memory_tombstones_partner_private_artifacts(
    api_client, user, partner, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    couple = _couple(user, partner)
    records = _shared_records(user, partner, couple)
    api_client.force_authenticate(user)
    deleted = api_client.delete(f"/api/v1/memories/{records['memory'].id}/")
    assert deleted.status_code == 204

    memory = Memory.objects.get(pk=records["memory"].pk)
    assert memory.owner_id == partner.id
    assert memory.couple_id is None
    assert memory.title == "Removed shared memory"
    assert MemoryPrivateNote.objects.filter(pk=records["partner_note"].pk).exists()
    assert MemoryImage.objects.filter(pk=records["partner_image"].pk).exists()
    assert not MemoryImage.objects.filter(pk=records["departing_image"].pk).exists()


@pytest.mark.django_db
def test_owner_can_list_recent_partner_invitations(api_client, user, partner):
    couple = _couple(user, partner)
    invitation, _ = PartnerInvitation.issue(
        couple=couple,
        email="future@example.com",
        invited_by=user,
        expires_at=timezone.now() + timedelta(days=2),
    )
    api_client.force_authenticate(user)
    response = api_client.get(f"/api/v1/couples/{couple.id}/invitations/")
    assert response.status_code == 200
    assert response.data[0]["id"] == str(invitation.id)
    assert "token" not in str(response.data).lower()

    api_client.force_authenticate(partner)
    assert api_client.get(f"/api/v1/couples/{couple.id}/invitations/").status_code == 200
