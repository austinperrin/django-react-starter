"""Issue and redeem one-time MFA recovery codes without storing their text."""

import hashlib
import secrets

from django.db import transaction
from django.utils import timezone

from apps.identity.models import RecoveryCode, User


RECOVERY_CODE_COUNT = 10


def _digest(code: str) -> str:
    return hashlib.sha256(b'identity.recovery.v1\0' + code.encode('ascii')).hexdigest()


def replace_recovery_codes(user: User) -> tuple[str, ...]:
    """Replace a user's set and return new codes for one-time display."""
    with transaction.atomic():
        User.objects.select_for_update().get(pk=user.pk)
        RecoveryCode.objects.filter(user=user).delete()
        codes = tuple(secrets.token_urlsafe(16) for _ in range(RECOVERY_CODE_COUNT))
        RecoveryCode.objects.bulk_create(
            RecoveryCode(user=user, digest=_digest(code)) for code in codes
        )
    return codes


def redeem_recovery_code(user: User, code: str) -> bool:
    """Mark one matching code used atomically across workers."""
    if not isinstance(code, str) or not code or len(code) > 128:
        return False
    try:
        digest = _digest(code)
    except UnicodeEncodeError:
        return False
    return RecoveryCode.objects.filter(
        user=user, digest=digest, used_at__isnull=True,
    ).update(used_at=timezone.now()) == 1
