"""Claim explicitly provisioned passwordless accounts after email proof."""

import hashlib
import uuid
from urllib.parse import quote

from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.core import ratelimit
from allauth.headless.base.views import APIView
from allauth.headless.internal.restkit import inputs
from allauth.headless.internal.restkit.response import APIResponse, ErrorResponse
from django.conf import settings
from django.core import signing
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from apps.identity.models import SecurityEvent, User
from apps.identity.services.security_events import record_security_event


CLAIM_SALT = 'apps.identity.account_claim'
CLAIM_MAX_AGE_SECONDS = 60 * 60


class ClaimRequestInput(inputs.Input):
    email = inputs.EmailField()


class ClaimCheckInput(inputs.Input):
    token = inputs.CharField(max_length=2048)


class ClaimCompleteInput(inputs.Input):
    token = inputs.CharField(max_length=2048)
    password = inputs.CharField()


def _eligible(user):
    if (user.state != User.State.PENDING_VERIFICATION or user.is_superuser
            or user.email_verified_at is not None or not user.email):
        return False
    if user.claimable and not user.has_usable_password():
        return True
    # Legacy password-first registrations are safe to claim only when no
    # additional privileges or authenticators were attached before verification.
    return (
        user.has_usable_password()
        and not user.role_assignments.exclude(role__is_default=True).exists()
        and not user.user_permissions.exists()
        and not user.groups.exists()
        and not Authenticator.objects.filter(user=user).exists()
        and not user.recovery_codes.exists()
    )


def _binding(user):
    value = f'{user.email}:{user.session_version}'.encode('utf-8')
    return hashlib.sha256(value).hexdigest()


def _claim_target(token, *, user=None):
    try:
        payload = signing.loads(token, salt=CLAIM_SALT, max_age=CLAIM_MAX_AGE_SECONDS)
        if not isinstance(payload, dict):
            return None
        identifier = payload.get('user')
        if not isinstance(identifier, str):
            return None
        user_id = uuid.UUID(identifier)
    except (signing.BadSignature, TypeError, ValueError):
        return None

    if user is None:
        user = User.objects.filter(pk=user_id).first()
    if not user or user.pk != user_id or not _eligible(user):
        return None
    binding = payload.get('binding')
    if not isinstance(binding, str) or not constant_time_compare(binding, _binding(user)):
        return None
    return user


def send_claim_link(request, user):
    """Send an account-bound setup link without exposing account state."""
    token = signing.dumps({'user': str(user.pk), 'binding': _binding(user)}, salt=CLAIM_SALT)
    path = f'/account/claim/{quote(token, safe="")}'
    link = f'{settings.FRONTEND_ORIGIN}{path}' if settings.DEBUG else request.build_absolute_uri(path)
    get_adapter(request).send_mail('identity/email/account_claim', user.email, {'claim_url': link})


class ClaimRequestView(APIView):
    input_class = ClaimRequestInput

    def post(self, request, *args, **kwargs):
        email = self.input.cleaned_data['email'].strip()
        limited = ratelimit.consume_or_429(request, action='claim_request', key=email.lower())
        if limited:
            return limited

        try:
            user = User.objects.get_by_natural_key(email)
        except User.DoesNotExist:
            user = None
        if user and _eligible(user):
            send_claim_link(request, user)
        record_security_event(SecurityEvent.Kind.CLAIM_REQUESTED)
        return APIResponse(request)


class ClaimCheckView(APIView):
    input_class = ClaimCheckInput

    def post(self, request, *args, **kwargs):
        limited = ratelimit.consume_or_429(request, action='claim_check')
        if limited:
            return limited
        return APIResponse(request, status=200 if _claim_target(self.input.cleaned_data['token']) else 400)


class ClaimCompleteView(APIView):
    input_class = ClaimCompleteInput

    def post(self, request, *args, **kwargs):
        limited = ratelimit.consume_or_429(request, action='claim_complete')
        if limited:
            return limited

        token = self.input.cleaned_data['token']
        user = _claim_target(token)
        if not user:
            return APIResponse(request, status=400)
        password = self.input.cleaned_data['password']
        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            return ErrorResponse(request, exception=exc)

        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=user.pk)
            if _claim_target(token, user=user) is None:
                return APIResponse(request, status=400)
            EmailAddress.objects.filter(user=user).update(primary=False)
            address = EmailAddress.objects.filter(
                user=user, email__iexact=user.email
            ).first()
            if address is None:
                assert user.email is not None
                address = EmailAddress(user=user, email=user.email.lower())
            address.verified = True
            address.primary = True
            address.save()

            user.set_password(password)
            user.claimable = False
            user.state = User.State.ACTIVE
            user.email_verified_at = timezone.now()
            user.save(update_fields=['password', 'claimable', 'state', 'email_verified_at'])
            record_security_event(SecurityEvent.Kind.CLAIM_COMPLETED, subject_id=user.pk)

        return APIResponse(request)
