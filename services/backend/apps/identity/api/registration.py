"""Register an account only after its owner proves email access."""

import hashlib
import secrets
from datetime import timedelta
from urllib.parse import quote

from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from allauth.headless.base.views import APIView
from allauth.headless.internal.restkit import inputs
from allauth.headless.internal.restkit.response import APIResponse, ErrorResponse
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.identity.models import RegistrationRequest, User
from .claim import _eligible, send_claim_link


REGISTRATION_LIFETIME = timedelta(hours=1)


def _digest(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


class RegistrationRequestInput(inputs.Input):
    email = inputs.EmailField()


class RegistrationCompleteInput(inputs.Input):
    token = inputs.CharField(max_length=128)
    password = inputs.CharField()


class RegistrationRequestView(APIView):
    input_class = RegistrationRequestInput

    def post(self, request, *args, **kwargs):
        if set(self.data or {}) != {'email'}:
            return APIResponse(request, status=400)
        email = self.data['email'].strip()
        limited = ratelimit.consume_or_429(request, action='registration_request', key=email.lower())
        if limited:
            return limited
        try:
            user = User.objects.get_by_natural_key(email)
        except User.DoesNotExist:
            user = None
        if user and _eligible(user):
            send_claim_link(request, user)
        elif user:
            path = '/account/password/reset'
            recovery_url = f'{settings.FRONTEND_ORIGIN}{path}' if settings.DEBUG else request.build_absolute_uri(path)
            get_adapter(request).send_mail(
                'identity/email/registration_existing', user.email,
                {'recovery_url': recovery_url, 'verified': user.email_verified_at is not None},
            )
        else:
            RegistrationRequest.objects.filter(
                created_at__lt=timezone.now() - REGISTRATION_LIFETIME,
            ).delete()
            token = secrets.token_urlsafe(32)
            RegistrationRequest.objects.create(token_hash=_digest(token), email=email)
            path = f'/account/register/{quote(token, safe="")}'
            link = f'{settings.FRONTEND_ORIGIN}{path}' if settings.DEBUG else request.build_absolute_uri(path)
            get_adapter(request).send_mail('identity/email/registration', email, {'registration_url': link})
        return APIResponse(request)


class RegistrationCompleteView(APIView):
    input_class = RegistrationCompleteInput

    def post(self, request, *args, **kwargs):
        limited = ratelimit.consume_or_429(request, action='registration_complete')
        if limited:
            return limited
        token_hash = _digest(self.input.cleaned_data['token'])
        password = self.input.cleaned_data['password']
        try:
            with transaction.atomic():
                ticket = RegistrationRequest.objects.select_for_update().filter(token_hash=token_hash).first()
                if not ticket or ticket.used_at or ticket.created_at < timezone.now() - REGISTRATION_LIFETIME:
                    return APIResponse(request, status=400)
                if User.objects.filter(email__iexact=ticket.email).exists():
                    return APIResponse(request, status=400)
                candidate = User(email=ticket.email)
                try:
                    validate_password(password, user=candidate)
                except ValidationError as exc:
                    return ErrorResponse(request, exception=exc)
                user = User.objects.create_user(ticket.email, password)
                EmailAddress.objects.create(user=user, email=ticket.email.lower(), verified=True, primary=True)
                user.state = User.State.ACTIVE
                user.email_verified_at = timezone.now()
                user.save(update_fields=['state', 'email_verified_at'])
                ticket.used_at = timezone.now()
                ticket.save(update_fields=['used_at'])
        except IntegrityError:
            return APIResponse(request, status=400)
        return APIResponse(request)
