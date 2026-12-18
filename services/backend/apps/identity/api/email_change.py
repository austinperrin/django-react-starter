"""Verify a replacement login address before changing account identity."""

import hashlib
import uuid
from urllib.parse import quote

from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from allauth.core.exceptions import ReauthenticationRequired
from allauth.headless.base.views import AuthenticatedAPIView
from allauth.headless.internal.restkit import inputs
from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from apps.identity.models import User
from apps.identity.services.recent_authentication import consume_factor_confirmation


EMAIL_CHANGE_SALT = 'apps.identity.email_change'
EMAIL_CHANGE_MAX_AGE_SECONDS = 30 * 60


class EmailChangeRequestInput(inputs.Input):
    email = inputs.EmailField()


class EmailChangeCompleteInput(inputs.Input):
    token = inputs.CharField(max_length=2048)


def _binding(user):
    value = f'{user.email}:{user.session_version}'.encode('utf-8')
    return hashlib.sha256(value).hexdigest()


def _target(token, user):
    try:
        payload = signing.loads(
            token, salt=EMAIL_CHANGE_SALT, max_age=EMAIL_CHANGE_MAX_AGE_SECONDS,
        )
        if not isinstance(payload, dict) or uuid.UUID(payload.get('user')) != user.pk:
            return None
    except (signing.BadSignature, TypeError, ValueError, AttributeError):
        return None
    email = payload.get('email')
    binding = payload.get('binding')
    if (
        not isinstance(email, str) or not isinstance(binding, str)
        or not constant_time_compare(binding, _binding(user))
        or user.state != User.State.ACTIVE
    ):
        return None
    return email


class RecentEmailChangeView(AuthenticatedAPIView):
    """Require fresh proof for both requesting and finishing an address change."""

    def handle(self, request, *args, **kwargs):
        if not consume_factor_confirmation(request):
            raise ReauthenticationRequired()
        return super().handle(request, *args, **kwargs)


class EmailChangeRequestView(RecentEmailChangeView):
    input_class = EmailChangeRequestInput

    def post(self, request, *args, **kwargs):
        limited = ratelimit.consume_or_429(
            request, action='email_change_request', user=request.user,
        )
        if limited:
            return limited
        # Validation normalizes the address; retain the owner's spelling for delivery.
        email = self.data['email'].strip()
        if email.casefold() == (request.user.email or '').casefold():
            return JsonResponse({'error': 'address_unchanged'}, status=400)
        if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            return JsonResponse({'error': 'address_unavailable'}, status=409)
        token = signing.dumps({
            'user': str(request.user.pk), 'email': email,
            'binding': _binding(request.user),
        }, salt=EMAIL_CHANGE_SALT)
        path = f'/account/email/change/{quote(token, safe="")}'
        link = f'{settings.FRONTEND_ORIGIN}{path}' if settings.DEBUG else request.build_absolute_uri(path)
        get_adapter(request).send_mail(
            'identity/email/email_change_request', email, {'change_url': link},
        )
        return JsonResponse({'status': 'verification_sent'})


class EmailChangeCompleteView(RecentEmailChangeView):
    input_class = EmailChangeCompleteInput

    def post(self, request, *args, **kwargs):
        limited = ratelimit.consume_or_429(
            request, action='email_change_complete', user=request.user,
        )
        if limited:
            return limited
        token = self.input.cleaned_data['token']
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                email = _target(token, user)
                if email is None:
                    return JsonResponse({'error': 'invalid_verification'}, status=400)
                if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
                    return JsonResponse({'error': 'address_unavailable'}, status=409)
                old_email = user.email
                EmailAddress.objects.filter(user=user).delete()
                EmailAddress.objects.create(
                    user=user, email=email.lower(), verified=True, primary=True,
                )
                user.email = email
                user.email_verified_at = timezone.now()
                user.revoke_sessions()
                user.save(update_fields=['email', 'email_verified_at'])
                if old_email:
                    get_adapter(request).send_mail(
                        'identity/email/email_changed', old_email,
                        {'new_email': email},
                    )
        except IntegrityError:
            return JsonResponse({'error': 'address_unavailable'}, status=409)
        return JsonResponse({'status': 'address_changed'})
