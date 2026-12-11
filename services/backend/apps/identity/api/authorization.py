"""Guard privileged identity APIs with live account and assurance checks."""

from allauth.core.exceptions import ReauthenticationRequired
from allauth.headless.base.views import AuthenticatedAPIView
from django.http import JsonResponse

from apps.identity.services.recent_authentication import recently_authorized_factor_change


class SystemAdministratorView(AuthenticatedAPIView):
    """Guard management actions at the API before reading or changing grants."""

    def handle(self, request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            return JsonResponse({'error': 'forbidden'}, status=403)
        if request.method not in {'GET', 'HEAD', 'OPTIONS'} and not (
            recently_authorized_factor_change(request)
        ):
            raise ReauthenticationRequired()
        return super().handle(request, *args, **kwargs)
