"""Resolve live MFA requirements from account authority and enrolled factors."""

from allauth.mfa.models import Authenticator
from allauth.account.internal.flows.login import get_authentication_records
from django.conf import settings

from apps.identity.models import User


FACTOR_TYPES = (Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN)


def policy_requires_mfa(user: User) -> bool:
    """Require MFA for superusers or any enabled role that requires it."""
    if user.is_superuser and settings.IDENTITY_SUPERUSER_MFA_REQUIRED:
        return True
    return user.role_assignments.filter(
        enabled=True, role__requires_mfa=True,
    ).exists()


def has_enrolled_factor(user: User) -> bool:
    """Count only live TOTP and WebAuthn factors, not recovery codes."""
    return Authenticator.objects.filter(user=user, type__in=FACTOR_TYPES).exists()


def needs_mfa_enrollment(user: User) -> bool:
    """Restrict a required account until it binds its first usable factor."""
    return policy_requires_mfa(user) and not has_enrolled_factor(user)


def needs_mfa_at_sign_in(user: User) -> bool:
    """Enrolled factors remain required even when every role is optional."""
    return policy_requires_mfa(user) or has_enrolled_factor(user)


def has_current_mfa_proof(request) -> bool:
    """Accept only a factor recorded for this user and still bound to them."""
    user = request.user
    records = get_authentication_records(request, user)
    for record in records:
        if not isinstance(record, dict) or record.get('method') != 'mfa':
            continue
        if record.get('passwordless'):
            continue
        if record.get('type') == 'recovery_codes':
            if record.get('source') == 'identity':
                return True
            continue
        authenticator_id = record.get('id')
        factor_type = record.get('type')
        if not isinstance(authenticator_id, int) or factor_type not in FACTOR_TYPES:
            continue
        if Authenticator.objects.filter(
            pk=authenticator_id, user=user, type=factor_type,
            identity_failure__disabled_at__isnull=True,
        ).exists():
            return True
    return False
