"""Limit sessions missing a required MFA factor or its authentication step."""

from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

from apps.identity.services.mfa_policy import (
    has_current_mfa_proof, has_enrolled_factor, needs_mfa_enrollment,
)


ENROLLMENT_ROUTES = {
    'identity_password_reauthenticate': frozenset({'POST'}),
    'identity_totp_manage': frozenset({'GET', 'POST'}),
    'identity_webauthn_manage': frozenset({'GET', 'POST'}),
}
SESSION_ROUTES = {
    'identity_csrf': frozenset({'GET'}),
    'identity_session': frozenset({'GET', 'DELETE'}),
    'backend-live': frozenset({'GET'}),
}
CHALLENGE_ROUTES = {
    'identity_mfa_reauthenticate': frozenset({'POST'}),
    'identity_webauthn_reauthenticate': frozenset({'GET', 'POST'}),
    'identity_recovery_reauthenticate': frozenset({'POST'}),
}


class MFAEnrollmentMiddleware(MiddlewareMixin):
    """Deny ordinary views until a required factor is bound and proven."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        if not user.is_authenticated:
            return None

        route_name = request.resolver_match.url_name
        allowed_methods = SESSION_ROUTES.get(route_name, frozenset())
        if needs_mfa_enrollment(user):
            allowed_methods |= ENROLLMENT_ROUTES.get(route_name, frozenset())
        elif has_enrolled_factor(user) and not has_current_mfa_proof(request):
            allowed_methods |= CHALLENGE_ROUTES.get(route_name, frozenset())
        else:
            return None
        if request.method in allowed_methods:
            return None
        return JsonResponse({'error': 'mfa_required'}, status=403)
