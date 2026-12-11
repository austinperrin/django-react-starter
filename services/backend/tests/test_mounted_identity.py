"""Exercise the published account routes through the backend URL configuration."""

import base64
import json
import re
import time
from io import BytesIO
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    TOTP, format_hotp_value, generate_totp_secret, hotp_value,
)
from django.core import mail
from django.core.cache import caches
from django.test import Client, TestCase, override_settings
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone

from apps.identity.models import FactorFailure, User
from config.settings import runtime_secrets


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
NEW_PASSWORD = 'Rd7!wP4#kM2sV8qT6@zN9bL3'
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}
TEST_KEYS = {
    'mfa_encryption_keys': {'test': base64.b64encode(b't' * 32).decode('ascii')},
    'mfa_active_key_id': 'test',
}


@override_settings(MAILERS=TEST_MAILERS)
class MountedIdentityTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        keys = patch.dict(runtime_secrets, TEST_KEYS)
        keys.start()
        self.addCleanup(keys.stop)
        breach_lookup = patch(
            'apps.identity.password_policy.urlopen',
            side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n'),
        )
        breach_lookup.start()
        self.addCleanup(breach_lookup.stop)
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/api/auth/csrf/').json()['csrfToken']

    def post(self, path, payload):
        return self.client.post(
            path, data=json.dumps(payload), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def refresh_csrf(self):
        self.csrf = self.client.get('/api/auth/csrf/').json()['csrfToken']

    def test_only_curated_account_surface_is_mounted(self):
        self.assertEqual(self.client.get('/api/auth/csrf/')['Cache-Control'], 'no-store')
        self.assertEqual(reverse('identity_login'), '/api/auth/login/')
        self.assertEqual(reverse('identity_recovery_authenticate'),
                         '/api/auth/mfa/recovery/authenticate/')
        self.assertEqual(reverse('identity_request_password_reset'),
                         '/api/auth/password/request/')
        self.assertEqual(reverse('identity_complete_claim'),
                         '/api/auth/claim/complete/')
        self.assertEqual(reverse('identity_webauthn_manage'),
                         '/api/auth/webauthn/')
        self.assertEqual(reverse('identity_profile'), '/api/auth/profile/')
        self.assertEqual(reverse('identity_change_password'),
                         '/api/auth/password/change/')
        self.assertEqual(reverse('identity_request_email_change'),
                         '/api/auth/email/change/request/')
        self.assertEqual(reverse('identity_complete_email_change'),
                         '/api/auth/email/change/complete/')
        self.assertEqual(reverse('identity_deactivate'), '/api/auth/deactivate/')
        self.assertEqual(reverse('identity_request_reactivation'),
                         '/api/auth/reactivate/request/')
        self.assertEqual(reverse('identity_complete_reactivation'),
                         '/api/auth/reactivate/complete/')
        self.assertEqual(reverse('identity_managed_accounts'),
                         '/api/auth/accounts/')
        self.assertEqual(reverse('identity_roles'), '/api/auth/roles/')
        self.assertEqual(reverse('identity_permissions'), '/api/auth/permissions/')
        self.assertEqual(reverse('identity_account_roles', kwargs={
            'user_id': '00000000-0000-0000-0000-000000000001',
        }), '/api/auth/accounts/00000000-0000-0000-0000-000000000001/roles/')
        self.assertEqual(resolve('/api/auth/login/').url_name, 'identity_login')
        self.assertEqual(resolve('/api/auth/webauthn/authenticate/').url_name,
                         'identity_webauthn_authenticate')
        self.assertEqual(self.client.get('/api/health/live/').status_code, 200)
        for path in (
            '/auth/login/', '/accounts/login/',
            '/_allauth/browser/v1/auth/login',
            '/api/_allauth/browser/v1/auth/login',
        ):
            with self.assertRaises(Resolver404):
                resolve(path)

    def test_signup_verification_login_and_csrf_on_mounted_routes(self):
        denied = self.client.post(
            '/api/auth/signup/', data=json.dumps({
                'email': 'new@example.test', 'password': TEST_PASSWORD,
            }), content_type='application/json',
        )
        self.assertEqual(denied.status_code, 403)
        self.assertFalse(User.objects.exists())

        signup = self.post('/api/auth/signup/', {
            'email': 'new@example.test', 'password': TEST_PASSWORD,
        })
        self.assertEqual(signup.status_code, 401, signup.content)
        code = re.search(r'\b([A-Z]{4}-[A-Z]{4})\b', str(mail.outbox[-1].body))
        assert code is not None
        self.refresh_csrf()
        verified = self.post('/api/auth/email/verify/', {'key': code.group(1)})
        self.assertEqual(verified.status_code, 200, verified.content)
        self.refresh_csrf()
        self.client.delete('/api/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.refresh_csrf()
        login = self.post('/api/auth/login/', {
            'email': 'NEW@example.TEST', 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 200, login.content)
        self.assertEqual(self.client.get('/api/auth/factors/').status_code, 200)
        self.refresh_csrf()
        self.client.delete('/api/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(self.client.get('/api/auth/session/').status_code, 401)

    def test_disabled_factor_cannot_keep_a_mounted_session_authorized(self):
        user = User.objects.create_user('mfa@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=user, email=user.email, verified=True, primary=True,
        )
        secret = generate_totp_secret()
        factor = TOTP.activate(user, secret).instance
        login = self.post('/api/auth/login/', {
            'email': user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 401, login.content)
        self.refresh_csrf()
        code = format_hotp_value(hotp_value(secret, int(time.time()) // 30))
        with override_settings(MFA_TOTP_TOLERANCE=1):
            completed = self.post('/api/auth/mfa/authenticate/', {'code': code})
        self.assertEqual(completed.status_code, 200, completed.content)
        self.assertEqual(self.client.get('/api/auth/factors/').status_code, 200)

        FactorFailure.objects.filter(authenticator=factor).update(
            attempts=100, disabled_at=timezone.now(),
        )
        denied = self.client.get('/api/auth/factors/')
        self.assertEqual(denied.status_code, 403, denied.content)
        self.assertEqual(denied.json()['error'], 'mfa_required')

    def test_required_account_has_only_enrollment_access_before_first_factor(self):
        user = User.objects.create_superuser('admin@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=user, email=user.email, verified=True, primary=True,
        )
        login = self.post('/api/auth/login/', {
            'email': user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 200, login.content)
        self.assertEqual(self.client.get('/api/auth/factors/').status_code, 403)
        self.assertEqual(self.client.get('/api/auth/recovery-codes/').status_code, 403)
        self.refresh_csrf()
        self.assertEqual(self.post('/api/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        setup = self.client.get('/api/auth/totp/')
        self.assertEqual(setup.status_code, 404, setup.content)
        self.assertIn('secret', setup.json()['meta'])

    def test_mounted_password_reset_keeps_enrolled_mfa(self):
        user = User.objects.create_user('reset@example.test', TEST_PASSWORD)
        user.state = User.State.ACTIVE
        user.email_verified_at = timezone.now()
        user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=user, email=user.email, verified=True, primary=True,
        )
        TOTP.activate(user, generate_totp_secret())
        self.assertEqual(self.post('/api/auth/password/request/', {
            'email': user.email,
        }).status_code, 200)
        url = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert url is not None
        key = unquote(urlsplit(url.group(0)).path.rsplit('/', 1)[-1])
        changed = self.post('/api/auth/password/reset/', {
            'key': key, 'password': NEW_PASSWORD,
        })
        self.assertEqual(changed.status_code, 401, changed.content)
        self.refresh_csrf()
        login = self.post('/api/auth/login/', {
            'email': user.email, 'password': NEW_PASSWORD,
        })
        self.assertEqual(login.status_code, 401, login.content)
        self.assertEqual(self.client.get('/api/auth/session/').status_code, 401)
        self.assertTrue(Authenticator.objects.filter(
            user=user, type=Authenticator.Type.TOTP,
        ).exists())

    def test_mounted_claim_path_activates_only_claimable_account(self):
        user = User.objects.create_user('claim@example.test', None, claimable=True)
        self.assertEqual(self.post('/api/auth/claim/request/', {
            'email': user.email,
        }).status_code, 200)
        url = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert url is not None
        key = unquote(urlsplit(url.group(0)).path.rsplit('/', 1)[-1])
        completed = self.post('/api/auth/claim/complete/', {
            'token': key, 'password': TEST_PASSWORD,
        })
        self.assertEqual(completed.status_code, 200, completed.content)
        self.assertEqual(self.client.get('/api/auth/session/').status_code, 401)
        user.refresh_from_db()
        self.assertEqual(user.state, User.State.ACTIVE)
        self.assertFalse(user.claimable)
        self.refresh_csrf()
        login = self.post('/api/auth/login/', {
            'email': user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 200, login.content)
