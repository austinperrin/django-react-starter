"""Let an authenticated account owner manage their safe account fields."""

from allauth.core.exceptions import ReauthenticationRequired
from allauth.headless.account.views import ChangePasswordView
from allauth.headless.base.views import AuthenticatedAPIView
from allauth.headless.internal.restkit import inputs
from django.db import IntegrityError, transaction
from django.http import JsonResponse

from apps.identity.models import User
from apps.identity.services.recent_authentication import recently_authorized_factor_change


class ProfileInput(inputs.Input):
    username = inputs.CharField(required=False, max_length=150)


class ProfileView(AuthenticatedAPIView):
    input_class = {'PUT': ProfileInput}

    def get(self, request, *args, **kwargs):
        user = request.user
        response = JsonResponse({
            'id': str(user.pk),
            'email': user.email,
            'username': user.username,
            'state': user.state,
        })
        response['Cache-Control'] = 'no-store'
        return response

    def put(self, request, *args, **kwargs):
        if set(self.data or {}) != {'username'}:
            return JsonResponse({'error': 'invalid_profile_fields'}, status=400)
        username = self.input.cleaned_data['username'].strip() or None
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                user.username = username
                user.save(update_fields=['username'])
        except IntegrityError:
            return JsonResponse({'error': 'username_unavailable'}, status=409)
        request.user.username = username
        return self.get(request)


class RecentChangePasswordView(ChangePasswordView):
    """Require fresh account-bound proof and revoke old browser sessions."""

    def handle(self, request, *args, **kwargs):
        if request.user.is_authenticated and not recently_authorized_factor_change(request):
            raise ReauthenticationRequired()
        return super().handle(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code < 400:
            request.user.revoke_sessions()
        return response
