"""Issue and redeem one-time MFA recovery codes without storing their text."""

import hashlib
import secrets

from django.db import transaction
from django.utils import timezone

from apps.identity.models import RecoveryCode, RecoveryFailure, User
from apps.identity.models import SecurityEvent

from .security_events import record_security_event


RECOVERY_CODE_COUNT = 10
RECOVERY_FAILURE_CEILING = 100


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
        record_security_event(SecurityEvent.Kind.RECOVERY_CODES_REPLACED, subject_id=user.pk)
    return codes


def issue_operator_recovery_codes(user: User) -> tuple[str, str]:
    """Issue separate login and reauthentication codes after operator review."""
    with transaction.atomic():
        locked_user = User.objects.select_for_update().get(pk=user.pk)
        RecoveryCode.objects.filter(user=locked_user).delete()
        codes = (secrets.token_urlsafe(16), secrets.token_urlsafe(16))
        RecoveryCode.objects.bulk_create(
            RecoveryCode(user=locked_user, digest=_digest(code)) for code in codes
        )
        RecoveryFailure.objects.filter(user=locked_user).update(
            attempts=0, disabled_at=None,
        )
        locked_user.revoke_sessions()
        record_security_event(SecurityEvent.Kind.OPERATOR_RECOVERY, subject_id=locked_user.pk)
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


def redeem_recovery_code_with_limit(user: User, code: str) -> bool:
    """Consume one code or count a failure under the account's database lock."""
    with transaction.atomic():
        state, _ = RecoveryFailure.objects.select_for_update().get_or_create(user=user)
        if state.disabled_at is not None or state.attempts >= RECOVERY_FAILURE_CEILING:
            return False
        if redeem_recovery_code(user, code):
            state.attempts = 0
            state.save(update_fields=['attempts'])
            return True
        state.attempts += 1
        fields = ['attempts']
        if state.attempts >= RECOVERY_FAILURE_CEILING:
            state.disabled_at = timezone.now()
            fields.append('disabled_at')
        state.save(update_fields=fields)
        return False
