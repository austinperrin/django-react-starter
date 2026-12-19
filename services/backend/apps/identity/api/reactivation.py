"""Separate voluntary account deactivation from administrator suspension."""

import hashlib
import uuid
from urllib.parse import quote

from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from allauth.core.exceptions import ReauthenticationRequired
from allauth.headless.base.views import APIView, AuthenticatedAPIView
from allauth.headless.internal.restkit import inputs
from django.conf import settings
from django.core import signing
from django.db import transaction
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare

from apps.identity.models import RoleAssignment, User
from apps.identity.services.recent_authentication import consume_factor_confirmation


REACTIVATION_SALT = 'apps.identity.account_reactivation'
REACTIVATION_MAX_AGE_SECONDS = 60 * 60


class ReactivationRequestInput(inputs.Input):
    email = inputs.EmailField()


class ReactivationCompleteInput(inputs.Input):
    token = inputs.CharField(max_length=2048)


def _eligible(user):
    return (
        user.state == User.State.SELF_DEACTIVATED
        and user.email is not None
        and user.email_verified_at is not None
        and EmailAddress.objects.filter(
            user=user, email__iexact=user.email, verified=True,
        ).exists()
    )


def _binding(user):
    value = f'{user.email}:{user.session_version}'.encode('utf-8')
    return hashlib.sha256(value).hexdigest()


def _target(token):
    try:
        payload = signing.loads(
            token, salt=REACTIVATION_SALT,
            max_age=REACTIVATION_MAX_AGE_SECONDS,
        )
        if not isinstance(payload, dict):
            return None
        user_id = uuid.UUID(payload.get('user'))
    except (signing.BadSignature, TypeError, ValueError, AttributeError):
        return None
    user = User.objects.filter(pk=user_id).first()
    binding = payload.get('binding')
    if (
        not user or not _eligible(user) or not isinstance(binding, str)
        or not constant_time_compare(binding, _binding(user))
    ):
        return None
    return user


class DeactivateView(AuthenticatedAPIView):
    def post(self, request, *args, **kwargs):
        if not consume_factor_confirmation(request):
            raise ReauthenticationRequired()
        with transaction.atomic():
            active_admins = list(User.objects.select_for_update().filter(
                is_superuser=True, state=User.State.ACTIVE,
                pk__in=RoleAssignment.objects.filter(enabled=True).values('user_id'),
            ).order_by('pk'))
            user = User.objects.select_for_update().get(pk=request.user.pk)
            if user.state != User.State.ACTIVE:
                return JsonResponse({'error': 'account_not_active'}, status=409)
            if user.is_superuser and len(active_admins) <= 1:
                return JsonResponse({'error': 'last_superuser'}, status=409)
            user.state = User.State.SELF_DEACTIVATED
            user.save(update_fields=['state'])
        return JsonResponse({'status': 'deactivated'})


class ReactivationRequestView(APIView):
    input_class = ReactivationRequestInput

    def post(self, request, *args, **kwargs):
        email = self.input.cleaned_data['email'].strip()
        limited = ratelimit.consume_or_429(
            request, action='reactivation_request', key=email.lower(),
        )
        if limited:
            return limited
        try:
            user = User.objects.get_by_natural_key(email)
        except User.DoesNotExist:
            user = None
        if user and _eligible(user):
            token = signing.dumps({
                'user': str(user.pk), 'binding': _binding(user),
            }, salt=REACTIVATION_SALT)
            path = f'/account/reactivate/{quote(token, safe="")}'
            link = f'{settings.FRONTEND_ORIGIN}{path}' if settings.DEBUG else request.build_absolute_uri(path)
            get_adapter(request).send_mail(
                'identity/email/account_reactivation', user.email,
                {'reactivation_url': link},
            )
        return JsonResponse({'status': 'request_received'})


class ReactivationCompleteView(APIView):
    input_class = ReactivationCompleteInput

    def post(self, request, *args, **kwargs):
        limited = ratelimit.consume_or_429(request, action='reactivation_complete')
        if limited:
            return limited
        token = self.input.cleaned_data['token']
        candidate = _target(token)
        if not candidate:
            return JsonResponse({'error': 'invalid_verification'}, status=400)
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=candidate.pk)
            if not _eligible(user) or not constant_time_compare(
                _binding(user), _binding(candidate)
            ):
                return JsonResponse({'error': 'invalid_verification'}, status=400)
            user.state = User.State.ACTIVE
            user.save(update_fields=['state'])
        return JsonResponse({'status': 'reactivated'})
