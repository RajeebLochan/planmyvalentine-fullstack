from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models.consent import ConsentRecord


def current_consent_version(kind: str) -> str:
    if kind == ConsentRecord.Kind.TERMS_PRIVACY:
        return settings.TERMS_PRIVACY_VERSION
    if kind == ConsentRecord.Kind.AI_PROCESSING:
        return settings.AI_PROCESSING_CONSENT_VERSION
    raise ValueError("Unsupported consent kind")


def has_current_consent(user, kind: str) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    return ConsentRecord.objects.filter(
        user=user,
        kind=kind,
        version=current_consent_version(kind),
        granted=True,
        revoked_at__isnull=True,
    ).exists()


@transaction.atomic
def record_consent(*, user, kind: str, granted: bool, source: str) -> ConsentRecord:
    version = current_consent_version(kind)
    record, _ = ConsentRecord.objects.select_for_update().get_or_create(
        user=user,
        kind=kind,
        version=version,
        defaults={"source": source},
    )
    now = timezone.now()
    record.granted = granted
    record.source = source[:32]
    if granted:
        record.granted_at = now
        record.revoked_at = None
    else:
        record.revoked_at = now
    record.save()
    return record


def consent_status(user) -> list[dict]:
    output = []
    for kind, _label in ConsentRecord.Kind.choices:
        version = current_consent_version(kind)
        record = ConsentRecord.objects.filter(user=user, kind=kind, version=version).first()
        output.append(
            {
                "kind": kind,
                "version": version,
                "granted": bool(record and record.granted and not record.revoked_at),
                "granted_at": record.granted_at if record else None,
                "revoked_at": record.revoked_at if record else None,
            }
        )
    return output
