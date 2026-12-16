"""Guard privileged identity APIs with live account and assurance checks."""

from allauth.core.exceptions import ReauthenticationRequired
from allauth.headless.base.views import AuthenticatedAPIView
from django.http import JsonResponse

from apps.identity.services.recent_authentication import (
    consume_factor_confirmation, recently_authorized_grant_change,
)


class SystemAdministratorView(AuthenticatedAPIView):
    """Guard management actions at the API before reading or changing grants."""

    def handle(self, request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            return JsonResponse({'error': 'forbidden'}, status=403)
        if request.method not in {'GET', 'HEAD', 'OPTIONS'} and not (
            recently_authorized_grant_change(request)
        ):
            raise ReauthenticationRequired()
        return super().handle(request, *args, **kwargs)


class GrantAuthorizationView(AuthenticatedAPIView):
    """Bind a fresh administrator confirmation to this browser session."""

    def post(self, request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            return JsonResponse({'error': 'forbidden'}, status=403)
        proof = consume_factor_confirmation(request)
        if proof is None:
            raise ReauthenticationRequired()
        request.session['identity_grant_confirmation_at'] = proof['at']
        response = JsonResponse({'status': 'authorized'})
        response['Cache-Control'] = 'no-store'
        return response
