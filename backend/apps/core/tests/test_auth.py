from datetime import timedelta

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.models import Couple, CoupleMembership, EmailVerificationToken, User


def csrf_client():
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf/")
    assert response.status_code == 200
    token = response.cookies[settings.CSRF_COOKIE_NAME].value
    return client, token


@pytest.mark.django_db
def test_registration_login_refresh_and_logout():
    client, csrf = csrf_client()
    response = client.post(
        "/api/v1/auth/register/",
        {
            "email": "new@example.com",
            "displayName": "New user",
            "password": "A-strong-password-284!",
            "termsPrivacyConsent": True,
        },
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert response.status_code == 201
    assert response.data["email"] == "new@example.com"
    assert settings.AUTH_COOKIE_ACCESS in response.cookies
    assert response.cookies[settings.AUTH_COOKIE_ACCESS]["httponly"]
    assert User.objects.get(email="new@example.com").subscription.plan == "free"

    client.cookies.clear()
    client.get("/api/v1/auth/csrf/")
    csrf = client.cookies[settings.CSRF_COOKIE_NAME].value
    response = client.post(
        "/api/v1/auth/login/",
        {"email": "new@example.com", "password": "A-strong-password-284!"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf,
    )
    assert response.status_code == 200
    csrf = client.cookies[settings.CSRF_COOKIE_NAME].value
    assert (
        client.post("/api/v1/auth/refresh/", format="json", HTTP_X_CSRFTOKEN=csrf).status_code
        == 200
    )
    assert (
        client.post("/api/v1/auth/logout/", format="json", HTTP_X_CSRFTOKEN=csrf).status_code == 204
    )


@pytest.mark.django_db
def test_login_is_csrf_protected(user):
    client = APIClient(enforce_csrf_checks=True)
    response = client.post(
        "/api/v1/auth/login/",
        {"email": user.email, "password": "Strong-test-pass-493!"},
        format="json",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_authenticated_user_can_replace_expired_verification_link(api_client, user):
    user.email_verified = False
    user.save(update_fields=("email_verified", "updated_at"))
    old, _ = EmailVerificationToken.issue(user, lifetime=timedelta(hours=1))
    api_client.force_authenticate(user)

    response = api_client.post("/api/v1/auth/resend-verification/", format="json")

    assert response.status_code == 200
    old.refresh_from_db()
    assert old.used_at is not None
    assert EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).count() == 1


@pytest.mark.django_db
def test_data_export_excludes_secret_hashes(api_client, user):
    api_client.force_authenticate(user)
    response = api_client.get("/api/v1/users/me/export/")
    assert response.status_code == 200
    payload = response.content.decode()
    assert "token_hash" not in payload
    assert "pin_hash" not in payload


@pytest.mark.django_db
def test_account_deletion_requires_password(api_client, user):
    api_client.force_authenticate(user)
    denied = api_client.delete(
        "/api/v1/users/me/",
        {"password": "wrong", "confirmation": "DELETE"},
        format="json",
    )
    assert denied.status_code == 400
    response = api_client.delete(
        "/api/v1/users/me/",
        {"password": "Strong-test-pass-493!", "confirmation": "DELETE"},
        format="json",
    )
    assert response.status_code == 204
    assert not User.objects.filter(pk=user.pk).exists()


@pytest.mark.django_db
def test_account_deletion_removes_orphaned_solo_couple_metadata(api_client, user):
    couple = Couple.objects.create(
        name="Sensitive relationship name",
        relationship_start_date=timezone.localdate(),
        city="Private city",
        created_by=user,
    )
    CoupleMembership.objects.create(
        couple=couple,
        user=user,
        role=CoupleMembership.Role.OWNER,
    )
    api_client.force_authenticate(user)

    response = api_client.delete(
        "/api/v1/users/me/",
        {"password": "Strong-test-pass-493!", "confirmation": "DELETE"},
        format="json",
    )

    assert response.status_code == 204
    assert not Couple.objects.filter(pk=couple.pk).exists()
