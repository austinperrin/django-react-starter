"""Verify live MFA policy and the restricted enrollment session."""

from allauth.account.internal.flows.login import record_authentication
from allauth.mfa.models import Authenticator
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.models import Group
from django.http import JsonResponse
from django.test import Client, RequestFactory, override_settings
from django.urls import path

from apps.identity.models import Role, RoleAssignment, User
from apps.identity.services.mfa_policy import (
    has_enrolled_factor, needs_mfa_at_sign_in, needs_mfa_enrollment,
)
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


def available(request):
    return JsonResponse({'available': True})


urlpatterns = [
    path('protected/', available, name='protected'),
    path('auth/csrf/', available, name='identity_csrf'),
    path('auth/session/', available, name='identity_session'),
    path('auth/totp/', available, name='identity_totp_manage'),
    path('auth/webauthn/', available, name='identity_webauthn_manage'),
    path('auth/mfa/reauthenticate/', available, name='identity_mfa_reauthenticate'),
    path('api/health/live/', available, name='backend-live'),
]


@override_settings(ROOT_URLCONF=__name__)
class MFAPolicyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('mfa-policy@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.save(update_fields=['state'])
        self.client = Client()
        self.client.force_login(self.user)

    def require_role_mfa(self):
        role = Role.objects.create(
            group=Group.objects.create(name='MFA role'), requires_mfa=True,
        )
        RoleAssignment.objects.create(user=self.user, role=role)
        self.user.refresh_from_db()
        self.client.force_login(self.user)
        return role

    def test_default_role_is_optional_and_enrollment_stays_optional(self):
        self.assertFalse(needs_mfa_at_sign_in(self.user))
        self.assertEqual(self.client.get('/protected/').status_code, 200)
        self.assertFalse(needs_mfa_enrollment(self.user))

    def test_superuser_is_required_by_default_but_setting_can_change(self):
        self.user.is_superuser = True
        self.user.save(update_fields=['is_superuser'])
        self.assertTrue(needs_mfa_enrollment(self.user))
        self.client.get('/protected/')
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/protected/').status_code, 403)
        with override_settings(IDENTITY_SUPERUSER_MFA_REQUIRED=False):
            self.assertFalse(needs_mfa_enrollment(self.user))
            self.assertEqual(self.client.get('/protected/').status_code, 200)

    def test_role_requirement_restricts_existing_session_and_allows_enrollment(self):
        role = self.require_role_mfa()
        self.assertTrue(needs_mfa_enrollment(self.user))
        self.assertEqual(self.client.get('/protected/').json()['error'], 'mfa_required')
        self.assertEqual(self.client.get('/auth/csrf/').status_code, 200)
        self.assertEqual(self.client.get('/auth/session/').status_code, 200)
        self.assertEqual(self.client.delete('/auth/session/').status_code, 200)
        self.assertEqual(self.client.get('/auth/totp/').status_code, 200)
        self.assertEqual(self.client.post('/auth/totp/').status_code, 200)
        self.assertEqual(self.client.delete('/auth/totp/').status_code, 403)
        self.assertEqual(self.client.get('/auth/webauthn/').status_code, 200)
        self.assertEqual(self.client.post('/auth/webauthn/').status_code, 200)
        self.assertEqual(self.client.get('/api/health/live/').status_code, 200)
        role.requires_mfa = False
        role.save(update_fields=['requires_mfa'])
        self.assertEqual(self.client.get('/protected/').status_code, 200)

    def test_recovery_code_row_is_not_an_enrolled_factor(self):
        self.require_role_mfa()
        Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.RECOVERY_CODES, data={},
        )
        self.assertFalse(has_enrolled_factor(self.user))
        self.assertEqual(self.client.get('/protected/').status_code, 403)

    def test_enrolled_factor_requires_a_current_mfa_step(self):
        factor = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.TOTP, data={},
        )
        self.assertTrue(needs_mfa_at_sign_in(self.user))
        self.assertEqual(self.client.get('/protected/').status_code, 403)
        self.assertEqual(self.client.post('/auth/mfa/reauthenticate/').status_code, 200)
        self.assertEqual(self.client.get('/auth/totp/').status_code, 403)

        request = RequestFactory().post('/auth/mfa/reauthenticate/')
        request.session = self.client.session
        record_authentication(
            request, self.user, 'mfa', id=factor.pk, type=factor.type,
        )
        request.session.save()
        self.assertEqual(self.client.get('/protected/').status_code, 200)

        factor.delete()
        replacement = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.TOTP, data={},
        )
        self.assertNotEqual(replacement.pk, factor.pk)
        self.assertEqual(self.client.get('/protected/').status_code, 403)

    def test_other_account_factor_record_cannot_unlock_session(self):
        self.require_role_mfa()
        Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.TOTP, data={},
        )
        other = User.objects.create_user('other@example.test', TEST_PASSWORD)
        factor = Authenticator.objects.create(
            user=other, type=Authenticator.Type.TOTP, data={},
        )
        request = RequestFactory().post('/auth/mfa/reauthenticate/')
        request.session = self.client.session
        record_authentication(
            request, self.user, 'mfa', id=factor.pk, type=factor.type,
        )
        request.session.save()
        self.assertEqual(self.client.get('/protected/').status_code, 403)

    def test_passwordless_factor_record_cannot_unlock_session(self):
        factor = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.WEBAUTHN, data={},
        )
        request = RequestFactory().post('/auth/mfa/reauthenticate/')
        request.session = self.client.session
        record_authentication(
            request, self.user, 'mfa', id=factor.pk, type=factor.type,
            passwordless=True,
        )
        request.session.save()
        self.assertEqual(self.client.get('/protected/').status_code, 403)

    def test_legacy_recovery_record_does_not_unlock_session(self):
        self.require_role_mfa()
        Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.TOTP, data={},
        )
        legacy = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.RECOVERY_CODES, data={},
        )
        request = RequestFactory().post('/auth/mfa/reauthenticate/')
        request.session = self.client.session
        record_authentication(
            request, self.user, 'mfa', id=legacy.pk, type=legacy.type,
        )
        request.session.save()
        self.assertEqual(self.client.get('/protected/').status_code, 403)
