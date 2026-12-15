"""Expose one guarded browser surface for MFA factor management."""

from allauth.core.exceptions import ReauthenticationRequired
from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from allauth.headless.base.views import AuthenticatedAPIView
from allauth.headless.mfa import inputs, views
from allauth.mfa.adapter import get_adapter as get_mfa_adapter
from allauth.mfa.models import Authenticator
from allauth.mfa.webauthn.internal import auth as webauthn_auth
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse

from apps.identity.models import RecoveryCode, RecoveryFailure
from apps.identity.services.mfa_policy import (
    FACTOR_TYPES, has_enrolled_factor, policy_requires_mfa,
)
from apps.identity.services.factor_failures import FACTOR_FAILURE_CEILING
from apps.identity.services.recent_authentication import (
    consume_factor_confirmation, recent_factor_confirmation, recently_authorized_factor_change,
)
from apps.identity.services.recovery_codes import RECOVERY_FAILURE_CEILING, replace_recovery_codes


def _last_required_factor(request, removing):
    if not policy_requires_mfa(request.user):
        return False
    return not Authenticator.objects.filter(
        user=request.user, type__in=FACTOR_TYPES,
        identity_failure__disabled_at__isnull=True,
    ).exclude(pk__in=removing).exists()


def _finish_factor_change(request, response):
    if response.status_code < 400:
        if not has_enrolled_factor(request.user):
            RecoveryCode.objects.filter(user=request.user).delete()
        request.user.revoke_sessions()
    return response


class RecentFactorChangeMixin(AuthenticatedAPIView):
    def consume_confirmation(self, request):
        return consume_factor_confirmation(request)

    def handle(self, request, *args, **kwargs):
        authorized = (recently_authorized_factor_change(request) if request.method == 'GET'
                      else self.consume_confirmation(request))
        if not authorized:
            raise ReauthenticationRequired()
        return super().handle(request, *args, **kwargs)


class ManageTOTPView(RecentFactorChangeMixin, views.ManageTOTPView):
    """Reserve setup proof before exposing a secret and consume the attempt once."""

    def consume_confirmation(self, request):
        if request.method == 'POST':
            proof = recent_factor_confirmation(request)
            if proof and proof['at'] == request.session.get('identity_totp_setup_proof_at'):
                return consume_factor_confirmation(request, purpose='totp_setup')
        return super().consume_confirmation(request)

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        if response.status_code == 404:
            proof = consume_factor_confirmation(request)
            if proof is None:
                raise ReauthenticationRequired()
            request.session['identity_totp_setup_proof_at'] = proof['at']
        response['Cache-Control'] = 'no-store'
        return response

    def delete(self, request, *args, **kwargs):
        authenticator = self._get_authenticator()
        if authenticator and _last_required_factor(request, [authenticator.pk]):
            return JsonResponse({'error': 'last_required_factor'}, status=409)
        with transaction.atomic():
            response = super().delete(request, *args, **kwargs)
            return _finish_factor_change(request, response)

    def post(self, request, *args, **kwargs):
        with transaction.atomic():
            response = super().post(request, *args, **kwargs)
            return _finish_factor_change(request, response)


class SameOriginAddWebAuthnInput(inputs.AddWebAuthnInput):
    """Reject browser ceremonies embedded under a different top-level origin."""

    def clean(self):
        credential = self.cleaned_data.get('credential')
        if credential:
            parsed = webauthn_auth.parse_registration_response(credential)
            client_data = parsed.response.client_data
            if client_data.cross_origin or client_data.top_origin is not None:
                raise get_mfa_adapter().validation_error('incorrect_code')
        return super().clean()


class ManageWebAuthnView(RecentFactorChangeMixin, views.ManageWebAuthnView):
    input_class = {**views.ManageWebAuthnView.input_class, 'POST': SameOriginAddWebAuthnInput}

    def consume_confirmation(self, request):
        if request.method == 'POST':
            proof = recent_factor_confirmation(request)
            if proof and proof['at'] == request.session.get('identity_webauthn_setup_proof_at'):
                return consume_factor_confirmation(request, purpose='webauthn_setup')
            return None
        return super().consume_confirmation(request)

    def get(self, request, *args, **kwargs):
        if 'passwordless' in request.GET:
            return JsonResponse({'error': 'passwordless_disabled'}, status=400)
        response = super().get(request, *args, **kwargs)
        if response.status_code == 200:
            proof = consume_factor_confirmation(request)
            if proof is None:
                raise ReauthenticationRequired()
            request.session['identity_webauthn_setup_proof_at'] = proof['at']
        response['Cache-Control'] = 'no-store'
        return response

    def delete(self, request, *args, **kwargs):
        removing = [factor.pk for factor in self.input.cleaned_data['authenticators']]
        if _last_required_factor(request, removing):
            return JsonResponse({'error': 'last_required_factor'}, status=409)
        with transaction.atomic():
            response = super().delete(request, *args, **kwargs)
            return _finish_factor_change(request, response)

    def post(self, request, *args, **kwargs):
        with transaction.atomic():
            response = super().post(request, *args, **kwargs)
            return _finish_factor_change(request, response)

    def put(self, request, *args, **kwargs):
        with transaction.atomic():
            response = super().put(request, *args, **kwargs)
            return _finish_factor_change(request, response)


class AuthenticatorsView(AuthenticatedAPIView):
    def get(self, request, *args, **kwargs):
        factors = []
        if has_enrolled_factor(request.user):
            authenticators = Authenticator.objects.filter(
                user=request.user, type__in=FACTOR_TYPES,
            ).select_related('identity_failure')
            for authenticator in authenticators:
                failure = getattr(authenticator, 'identity_failure', None)
                factor = {
                    'id': authenticator.pk, 'type': authenticator.type,
                    'available': failure is None or (
                        failure.disabled_at is None and failure.attempts < FACTOR_FAILURE_CEILING
                    ),
                }
                if authenticator.type == Authenticator.Type.WEBAUTHN:
                    name = authenticator.data.get('name')
                    if isinstance(name, str) and name:
                        factor['name'] = name
                factors.append(factor)
        response = JsonResponse({'factors': factors})
        response['Cache-Control'] = 'no-store'
        return response


class ManageRecoveryCodesView(AuthenticatedAPIView):
    """Show a count or replace codes, displaying new values only once."""

    def get(self, request, *args, **kwargs):
        if not has_enrolled_factor(request.user):
            return JsonResponse({'error': 'factor_required'}, status=409)
        remaining = RecoveryCode.objects.filter(
            user=request.user, used_at__isnull=True,
        ).count()
        locked = RecoveryFailure.objects.filter(user=request.user).filter(
            Q(disabled_at__isnull=False) | Q(attempts__gte=RECOVERY_FAILURE_CEILING),
        ).exists()
        response = JsonResponse({'remaining': remaining, 'locked': locked})
        response['Cache-Control'] = 'no-store'
        return response

    def post(self, request, *args, **kwargs):
        if not has_enrolled_factor(request.user):
            return JsonResponse({'error': 'factor_required'}, status=409)
        if not consume_factor_confirmation(request):
            raise ReauthenticationRequired()
        if not request.user.email or not EmailAddress.objects.filter(
            user=request.user, email__iexact=request.user.email, verified=True,
        ).exists():
            return JsonResponse({'error': 'verified_email_required'}, status=409)
        limited = ratelimit.consume_or_429(
            request, action='recovery_codes_replace', user=request.user,
        )
        if limited:
            return limited
        with transaction.atomic():
            codes = replace_recovery_codes(request.user)
            get_adapter(request).send_mail(
                'identity/email/recovery_codes_updated', request.user.email, {},
            )
            request.user.revoke_sessions()
        response = JsonResponse({'codes': codes})
        response['Cache-Control'] = 'no-store'
        return response
