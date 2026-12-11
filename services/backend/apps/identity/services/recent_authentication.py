"""Require a fresh, account-bound proof before changing authenticators."""

import time

from allauth.account.internal.flows.login import get_authentication_records
from allauth.mfa.models import Authenticator
from django.conf import settings

from .mfa_policy import FACTOR_TYPES, has_enrolled_factor


def recently_authorized_factor_change(request) -> bool:
    """Use fresh MFA for enrolled accounts and a fresh password for first binding."""
    user = request.user
    if not user.is_authenticated:
        return False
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
