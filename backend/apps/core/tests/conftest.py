import pytest
from rest_framework.test import APIClient

from apps.core.models import User


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="one@example.com",
        password="Strong-test-pass-493!",
        display_name="One",
        email_verified=True,
    )


@pytest.fixture
def partner(db):
    return User.objects.create_user(
        email="two@example.com",
        password="Strong-test-pass-582!",
        display_name="Two",
        email_verified=True,
    )
