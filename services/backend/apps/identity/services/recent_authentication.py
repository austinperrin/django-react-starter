"""Require a fresh, account-bound proof before changing authenticators."""

import hashlib
import time
from datetime import timedelta

from allauth.account.internal.flows.login import get_authentication_records
from allauth.mfa.models import Authenticator
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.identity.models import UsedAuthenticationProof

from .mfa_policy import FACTOR_TYPES, has_enrolled_factor


def recent_factor_confirmation(request):
    """Return a fresh account-bound proof for a sensitive operation."""
    user = request.user
    if not user.is_authenticated:
        return None
    enrolled = has_enrolled_factor(user)
    now = time.time()
    for record in reversed(get_authentication_records(request, user)):
        if not isinstance(record, dict) or not record.get('reauthenticated'):
            continue
        at = record.get('at')
        if not isinstance(at, (int, float)) or isinstance(at, bool):
            continue
        if not 0 <= now - at <= settings.ACCOUNT_REAUTHENTICATION_TIMEOUT:
            continue
        if not enrolled:
            if record.get('method') == 'password' and user.has_usable_password():
                return record
            continue
        if record.get('method') != 'mfa' or record.get('passwordless'):
            continue
        if record.get('type') == 'recovery_codes':
            if record.get('source') == 'identity':
                return record
            continue
        factor_id = record.get('id')
        if type(factor_id) is not int or record.get('type') not in FACTOR_TYPES:
            continue
        if Authenticator.objects.filter(
            pk=factor_id, user=user, type=record['type'],
            identity_failure__disabled_at__isnull=True,
        ).exists():
            return record
    return None


def consume_factor_confirmation(request, *, purpose=None):
    """Consume a fresh proof once, across concurrent requests and workers."""
    proof = recent_factor_confirmation(request)
    session_key = request.session.session_key
    if proof is None or not session_key:
        return None
    value = f"{request.user.pk}:{proof['at']}"
    if purpose is not None:
        value += f":{purpose}"
    value = value.encode('utf-8')
    digest = hashlib.sha256(value).hexdigest()
    now = timezone.now()
    try:
        with transaction.atomic():
            UsedAuthenticationProof.objects.filter(expires_at__lt=now).delete()
            UsedAuthenticationProof.objects.create(
                digest=digest,
                expires_at=now + timedelta(seconds=settings.ACCOUNT_REAUTHENTICATION_TIMEOUT),
            )
    except IntegrityError:
        return None
    return proof


def recently_authorized_factor_change(request) -> bool:
    """Use fresh MFA for enrolled accounts and a fresh password for first binding."""
    return recent_factor_confirmation(request) is not None


def recently_authorized_grant_change(request) -> bool:
    """Accept a recent session-bound login or confirmation for grant changes."""
    from .mfa_policy import policy_requires_mfa

    user = request.user
    if not user.is_authenticated:
        return False
    enrolled = has_enrolled_factor(user)
    if not enrolled and policy_requires_mfa(user):
        return False
    now = time.time()
    for record in reversed(get_authentication_records(request, user)):
        if not isinstance(record, dict):
            continue
        at = record.get('at')
        if record.get('reauthenticated') and at != request.session.get('identity_grant_confirmation_at'):
            continue
        if not isinstance(at, (int, float)) or isinstance(at, bool):
            continue
        if not 0 <= now - at <= settings.IDENTITY_GRANT_AUTHENTICATION_TIMEOUT:
            continue
        if not enrolled:
            if record.get('method') == 'password' and user.has_usable_password():
                return True
            continue
        if record.get('method') != 'mfa' or record.get('passwordless'):
            continue
        if record.get('type') == 'recovery_codes':
            if record.get('source') == 'identity':
                return True
            continue
        factor_id = record.get('id')
        if type(factor_id) is not int or record.get('type') not in FACTOR_TYPES:
            continue
        if Authenticator.objects.filter(
            pk=factor_id, user=user, type=record['type'],
            identity_failure__disabled_at__isnull=True,
        ).exists():
            return True
    return False
