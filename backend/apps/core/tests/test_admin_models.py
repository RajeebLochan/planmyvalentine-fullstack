from datetime import timedelta

import pytest
from django.contrib import admin
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.models import PromotionalPackage, ReportedContent


@pytest.mark.django_db
def test_promotional_package_normalizes_values_and_enforces_valid_windows():
    now = timezone.now()
    package = PromotionalPackage(
        name="Launch month",
        code=" launch30 ",
        plan=PromotionalPackage.Plan.PREMIUM,
        price_subunits=19900,
        currency="inr",
        access_days=30,
        starts_at=now - timedelta(hours=1),
        ends_at=now + timedelta(days=7),
        redemption_limit=100,
    )
    package.full_clean()
    package.save()
    assert package.code == "LAUNCH30"
    assert package.currency == "INR"
    assert package.is_currently_available is True

    invalid_window = PromotionalPackage(
        name="Invalid window",
        code="INVALID",
        plan=PromotionalPackage.Plan.PREMIUM,
        price_subunits=19900,
        access_days=30,
        starts_at=now,
        ends_at=now,
    )
    with pytest.raises(ValidationError):
        invalid_window.full_clean()

    invalid_lifetime = PromotionalPackage(
        name="Invalid lifetime",
        code="LIFETIME",
        plan=PromotionalPackage.Plan.FOUNDING_LIFETIME,
        price_subunits=499900,
        access_days=30,
        starts_at=now,
    )
    with pytest.raises(ValidationError):
        invalid_lifetime.full_clean()


@pytest.mark.django_db
def test_reported_content_has_one_active_report_and_tracks_resolution(user):
    content_type = ContentType.objects.get_for_model(user)
    report = ReportedContent.objects.create(
        reporter=user,
        content_type=content_type,
        object_id=user.id,
        reason=ReportedContent.Reason.PRIVACY,
        details="Please review this profile.",
    )
    assert report.content_object == user

    with pytest.raises(IntegrityError), transaction.atomic():
        ReportedContent.objects.create(
            reporter=user,
            content_type=content_type,
            object_id=user.id,
            reason=ReportedContent.Reason.OTHER,
        )

    report.status = ReportedContent.Status.RESOLVED
    report.save(update_fields=("status",))
    report.refresh_from_db()
    assert report.resolved_at is not None

    second = ReportedContent.objects.create(
        reporter=user,
        content_type=content_type,
        object_id=user.id,
        reason=ReportedContent.Reason.OTHER,
    )
    second.assigned_to = user
    with pytest.raises(ValidationError):
        second.full_clean()


def test_staff_models_are_registered_with_django_admin():
    assert admin.site.is_registered(ReportedContent)
    assert admin.site.is_registered(PromotionalPackage)
