"""Expose safe account records through the identity management policy."""

from allauth.core.exceptions import ReauthenticationRequired
from allauth.headless.base.views import AuthenticatedAPIView
from allauth.headless.internal.restkit import inputs
from django.db import IntegrityError, transaction
from django.http import JsonResponse

from apps.identity.models import User
from .claim import send_claim_link
from apps.identity.policies.account_management import (
    may_manage_accounts, may_manage_target, visible_accounts,
)
from apps.identity.services.account_states import ManagedStateError, change_managed_state
from apps.identity.services.recent_authentication import recently_authorized_factor_change


PAGE_SIZE = 50


class CreateAccountInput(inputs.Input):
    email = inputs.EmailField()
    username = inputs.CharField(required=False, max_length=150)


class UpdateAccountInput(inputs.Input):
    username = inputs.CharField(required=False, max_length=150)
    state = inputs.ChoiceField(
        choices=[
            (User.State.ACTIVE, 'Active'),
            (User.State.SUSPENDED, 'Suspended'),
        ],
        required=False,
    )


def _account_data(user):
    return {
        'id': str(user.pk),
        'email': user.email,
        'username': user.username,
        'state': user.state,
        'is_superuser': user.is_superuser,
    }


class ManagedAccountAPIView(AuthenticatedAPIView):
    def handle(self, request, *args, **kwargs):
        if not may_manage_accounts(request.user):
            return JsonResponse({'error': 'forbidden'}, status=403)
        return super().handle(request, *args, **kwargs)


class ManagedAccountsView(ManagedAccountAPIView):
    input_class = {'POST': CreateAccountInput}

    def get(self, request, *args, **kwargs):
        offset_text = request.GET.get('offset', '0')
        if not offset_text.isdecimal() or len(offset_text) > 9:
            return JsonResponse({'error': 'invalid_offset'}, status=400)
        offset = int(offset_text)
        accounts = list(visible_accounts(request.user).order_by(
            'date_joined', 'pk',
        )[offset:offset + PAGE_SIZE + 1])
        response = JsonResponse({
            'accounts': [_account_data(user) for user in accounts[:PAGE_SIZE]],
            'next_offset': offset + PAGE_SIZE if len(accounts) > PAGE_SIZE else None,
        })
        response['Cache-Control'] = 'no-store'
        return response

    def post(self, request, *args, **kwargs):
        if set(self.data or {}) - {'email', 'username'}:
            return JsonResponse({'error': 'invalid_account_fields'}, status=400)
        email = self.data['email'].strip()
        username = self.input.cleaned_data.get('username') or None
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email, None, username=username, claimable=True,
                )
                send_claim_link(request, user)
        except IntegrityError:
            return JsonResponse({'error': 'account_unavailable'}, status=409)
        return JsonResponse(_account_data(user), status=201)


class ManagedAccountView(ManagedAccountAPIView):
    input_class = {'PATCH': UpdateAccountInput}

    def get(self, request, user_id, *args, **kwargs):
        target = visible_accounts(request.user).filter(pk=user_id).first()
        if target is None:
            return JsonResponse({'error': 'not_found'}, status=404)
        response = JsonResponse(_account_data(target))
        response['Cache-Control'] = 'no-store'
        return response

    def patch(self, request, user_id, *args, **kwargs):
        fields = set(self.data or {})
        if fields not in ({'username'}, {'state'}):
            return JsonResponse({'error': 'invalid_account_fields'}, status=400)
        if 'state' in fields:
            if not recently_authorized_factor_change(request):
                raise ReauthenticationRequired()
            try:
                updated = change_managed_state(
                    request.user, user_id, self.input.cleaned_data['state'],
                )
            except ManagedStateError as exc:
                return JsonResponse({'error': exc.code}, status=exc.status)
            return JsonResponse(_account_data(updated))
        try:
            with transaction.atomic():
                target = User.objects.select_for_update().filter(pk=user_id).first()
                if target is None or not may_manage_target(request.user, target):
                    return JsonResponse({'error': 'not_found'}, status=404)
                target.username = self.input.cleaned_data['username'].strip() or None
                target.save(update_fields=['username'])
        except IntegrityError:
            return JsonResponse({'error': 'username_unavailable'}, status=409)
        return JsonResponse(_account_data(target))
