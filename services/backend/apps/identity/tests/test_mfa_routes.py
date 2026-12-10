"""Check that the curated MFA challenge excludes legacy recovery records."""

import base64
import json
import time
from unittest.mock import patch

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import (
    TOTP, format_hotp_value, generate_totp_secret, hotp_value,
)
from django.core.cache import caches
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from apps.identity.models import FactorFailure, User
from apps.identity.services.factor_failures import FACTOR_FAILURE_CEILING
from config.settings import runtime_secrets


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
TEST_KEYS = {
    'mfa_encryption_keys': {
        'test': base64.b64encode(b't' * 32).decode('ascii'),
    },
    'mfa_active_key_id': 'test',
}


@override_settings(ROOT_URLCONF='apps.identity.api.urls')
class MFAChallengeRouteTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        self.keys = patch.dict(runtime_secrets, TEST_KEYS)
        self.keys.start()
        self.addCleanup(self.keys.stop)
        self.user = User.objects.create_user('mfa-route@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, verified=True, primary=True,
        )
        self.secret = generate_totp_secret()
        TOTP.activate(self.user, self.secret)
        self.legacy_code = RecoveryCodes.activate(self.user).generate_codes()[0]
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def post_json(self, path, payload):
        return self.client.post(
            path,
            data=json.dumps(payload),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def test_legacy_code_cannot_complete_login_but_totp_can(self):
        factor = Authenticator.objects.get(user=self.user, type=Authenticator.Type.TOTP)
        failures = FactorFailure.objects.create(authenticator=factor, attempts=17)
        login = self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 401, login.content)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        denied = self.post_json('/auth/mfa/authenticate/', {
            'code': self.legacy_code,
        })
        self.assertEqual(denied.status_code, 400, denied.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

        code = format_hotp_value(hotp_value(self.secret, int(time.time()) // 30))
        accepted = self.post_json('/auth/mfa/authenticate/', {'code': code})
        self.assertEqual(accepted.status_code, 200, accepted.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 200)
        failures.refresh_from_db()
        self.assertEqual(failures.attempts, 0)
        self.assertIsNone(failures.disabled_at)

    def test_legacy_code_cannot_satisfy_reauthentication(self):
        login = self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 401, login.content)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        code = format_hotp_value(hotp_value(self.secret, int(time.time()) // 30))
        self.assertEqual(self.post_json('/auth/mfa/authenticate/', {
            'code': code,
        }).status_code, 200)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        caches['default'].clear()  # Keep the separate challenge outside the TOTP replay cache.

        denied = self.post_json('/auth/mfa/reauthenticate/', {
            'code': self.legacy_code,
        })
        self.assertEqual(denied.status_code, 400, denied.content)
        future_code = format_hotp_value(hotp_value(
            self.secret, int(time.time()) // 30 + 1,
        ))
        with override_settings(MFA_TOTP_TOLERANCE=1):
            accepted = self.post_json('/auth/mfa/reauthenticate/', {
                'code': future_code,
            })
        self.assertEqual(accepted.status_code, 200, accepted.content)

    def test_failed_totp_attempt_disables_that_factor_at_ceiling(self):
        factor = Authenticator.objects.get(user=self.user, type=Authenticator.Type.TOTP)
        failures = FactorFailure.objects.create(
            authenticator=factor, attempts=FACTOR_FAILURE_CEILING - 1,
        )
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post_json('/auth/mfa/authenticate/', {
            'code': 'invalid',
        }).status_code, 400)
        failures.refresh_from_db()
        self.assertEqual(failures.attempts, FACTOR_FAILURE_CEILING)
        self.assertIsNotNone(failures.disabled_at)

        caches['default'].clear()  # Ending the rolling window cannot reenable the factor.
        code = format_hotp_value(hotp_value(self.secret, int(time.time()) // 30))
        self.assertEqual(self.post_json('/auth/mfa/authenticate/', {
            'code': code,
        }).status_code, 400)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
