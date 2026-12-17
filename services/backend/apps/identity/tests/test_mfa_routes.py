"""Check that the curated MFA challenge excludes legacy recovery records."""

import base64
import json
import time
from types import SimpleNamespace
from unittest.mock import patch

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import (
    TOTP, format_hotp_value, generate_totp_secret, hotp_value,
)
from django.core.cache import caches
from django.core.exceptions import ValidationError
from django.test import Client, override_settings
from django.utils import timezone

from apps.identity.models import FactorFailure, RecoveryFailure, SecurityEvent, User
from apps.identity.services.factor_failures import FACTOR_FAILURE_CEILING
from apps.identity.services.recovery_codes import (
    RECOVERY_FAILURE_CEILING, replace_recovery_codes,
)
from config.settings import runtime_secrets
from apps.identity.tests.support import IdentityTestCase as TestCase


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
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.AUTH_FACTOR_FAILED, subject_id=self.user.pk,
        ).exists())
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

        code = format_hotp_value(hotp_value(self.secret, int(time.time()) // 30))
        accepted = self.post_json('/auth/mfa/authenticate/', {'code': code})
        self.assertEqual(accepted.status_code, 200, accepted.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.AUTH_TOTP, subject_id=self.user.pk,
        ).exists())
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

    def test_project_recovery_code_completes_login_once(self):
        code = replace_recovery_codes(self.user)[0]
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        completed = self.post_json('/auth/mfa/recovery/authenticate/', {'code': code})
        self.assertEqual(completed.status_code, 200, completed.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.AUTH_RECOVERY, subject_id=self.user.pk,
        ).exists())
        self.assertEqual(self.client.get('/auth/session/').status_code, 200)
        self.assertTrue(any(
            record.get('type') == 'recovery_codes'
            and record.get('source') == 'identity'
            for record in completed.json()['data']['methods']
        ))
        self.assertNotIn(code, completed.content.decode())

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.client.delete('/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post_json('/auth/mfa/recovery/authenticate/', {
            'code': code,
        }).status_code, 400)

    def test_recovery_failure_ceiling_survives_rate_window(self):
        code = replace_recovery_codes(self.user)[0]
        state = RecoveryFailure.objects.create(
            user=self.user, attempts=RECOVERY_FAILURE_CEILING - 1,
        )
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post_json('/auth/mfa/recovery/authenticate/', {
            'code': 'invalid',
        }).status_code, 400)
        state.refresh_from_db()
        self.assertEqual(state.attempts, RECOVERY_FAILURE_CEILING)
        self.assertIsNotNone(state.disabled_at)
        caches['default'].clear()
        self.assertEqual(self.post_json('/auth/mfa/recovery/authenticate/', {
            'code': code,
        }).status_code, 400)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

    def test_recovery_code_provides_fresh_mfa_step(self):
        code = replace_recovery_codes(self.user)[0]
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        totp_code = format_hotp_value(hotp_value(
            self.secret, int(time.time()) // 30,
        ))
        self.assertEqual(self.post_json('/auth/mfa/authenticate/', {
            'code': totp_code,
        }).status_code, 200)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        response = self.post_json('/auth/mfa/recovery/reauthenticate/', {
            'code': code,
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(any(
            method.get('method') == 'mfa'
            and method.get('type') == 'recovery_codes'
            and method.get('reauthenticated')
            for method in response.json()['data']['methods']
        ))

    def test_webauthn_failure_ceiling_and_recovery_code_login(self):
        factor = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.WEBAUTHN, data={},
        )
        state = FactorFailure.objects.create(
            authenticator=factor, attempts=FACTOR_FAILURE_CEILING - 1,
        )
        code = replace_recovery_codes(self.user)[0]
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        parsed = SimpleNamespace(
            raw_id=b'known-id', response=SimpleNamespace(
                client_data=SimpleNamespace(cross_origin=False, top_origin=None),
                authenticator_data=SimpleNamespace(is_user_verified=lambda: True),
            ),
        )
        with patch('apps.identity.api.webauthn.auth.parse_authentication_response', return_value=parsed), patch(
            'apps.identity.api.webauthn.auth.get_state', return_value={'challenge': 'test'},
        ), patch(
            'apps.identity.api.webauthn.auth.get_authenticator_by_credential_id', return_value=factor,
        ), patch(
            'apps.identity.api.webauthn.auth.complete_authentication', side_effect=ValidationError('invalid'),
        ):
            denied = self.post_json('/auth/webauthn/authenticate/', {
                'credential': {'id': 'known-id'},
            })
        self.assertEqual(denied.status_code, 400, denied.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.AUTH_FACTOR_FAILED, subject_id=self.user.pk,
        ).exists())
        state.refresh_from_db()
        self.assertEqual(state.attempts, FACTOR_FAILURE_CEILING)
        self.assertIsNotNone(state.disabled_at)

        caches['default'].clear()
        with patch('apps.identity.api.webauthn.auth.parse_authentication_response', return_value=parsed), patch(
            'apps.identity.api.webauthn.auth.get_state', return_value={'challenge': 'test'},
        ), patch(
            'apps.identity.api.webauthn.auth.get_authenticator_by_credential_id', return_value=factor,
        ), patch(
            'apps.identity.api.webauthn.auth.complete_authentication', return_value=factor,
        ) as complete:
            blocked = self.post_json('/auth/webauthn/authenticate/', {
                'credential': {'id': 'known-id'},
            })
        self.assertEqual(blocked.status_code, 400, blocked.content)
        complete.assert_not_called()
        self.assertEqual(self.post_json('/auth/mfa/recovery/authenticate/', {
            'code': code,
        }).status_code, 200)

    def test_webauthn_requires_user_verification_and_cannot_target_other_user(self):
        factor = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.WEBAUTHN, data={},
        )
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        parsed = SimpleNamespace(
            raw_id=b'known-id', response=SimpleNamespace(
                client_data=SimpleNamespace(cross_origin=False, top_origin=None),
                authenticator_data=SimpleNamespace(is_user_verified=lambda: False),
            ),
        )
        with patch('apps.identity.api.webauthn.auth.parse_authentication_response', return_value=parsed), patch(
            'apps.identity.api.webauthn.auth.get_state', return_value={'challenge': 'test'},
        ), patch(
            'apps.identity.api.webauthn.auth.get_authenticator_by_credential_id', return_value=None,
        ):
            unknown = self.post_json('/auth/webauthn/authenticate/', {
                'credential': {'id': 'other-account-id'},
            })
        self.assertEqual(unknown.status_code, 400, unknown.content)
        self.assertFalse(FactorFailure.objects.filter(authenticator=factor).exists())

        with patch('apps.identity.api.webauthn.auth.parse_authentication_response', return_value=parsed), patch(
            'apps.identity.api.webauthn.auth.get_state', return_value={'challenge': 'test'},
        ), patch(
            'apps.identity.api.webauthn.auth.get_authenticator_by_credential_id', return_value=factor,
        ), patch(
            'apps.identity.api.webauthn.auth.complete_authentication', return_value=factor,
        ):
            denied = self.post_json('/auth/webauthn/authenticate/', {
                'credential': {'id': 'known-id'},
            })
        self.assertEqual(denied.status_code, 400, denied.content)
        self.assertEqual(FactorFailure.objects.get(authenticator=factor).attempts, 1)

    def test_verified_webauthn_proof_completes_login_and_clears_failures(self):
        factor = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.WEBAUTHN, data={},
        )
        state = FactorFailure.objects.create(authenticator=factor, attempts=9)
        self.assertEqual(self.post_json('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        parsed = SimpleNamespace(
            raw_id=b'known-id', response=SimpleNamespace(
                client_data=SimpleNamespace(cross_origin=False, top_origin=None),
                authenticator_data=SimpleNamespace(is_user_verified=lambda: True),
            ),
        )
        with patch('apps.identity.api.webauthn.auth.parse_authentication_response', return_value=parsed), patch(
            'apps.identity.api.webauthn.auth.get_state', return_value={'challenge': 'test'},
        ), patch(
            'apps.identity.api.webauthn.auth.get_authenticator_by_credential_id', return_value=factor,
        ), patch(
            'apps.identity.api.webauthn.auth.complete_authentication', return_value=factor,
        ):
            accepted = self.post_json('/auth/webauthn/authenticate/', {
                'credential': {'id': 'known-id'},
            })
        self.assertEqual(accepted.status_code, 200, accepted.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.AUTH_WEBAUTHN, subject_id=self.user.pk,
        ).exists())
        self.assertEqual(self.client.get('/auth/session/').status_code, 200)
        state.refresh_from_db()
        self.assertEqual(state.attempts, 0)
        self.assertIsNone(state.disabled_at)

        state.attempts = 7
        state.save(update_fields=['attempts'])
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        with patch('apps.identity.api.webauthn.auth.parse_authentication_response', return_value=parsed), patch(
            'apps.identity.api.webauthn.auth.get_state', return_value={'challenge': 'test'},
        ), patch(
            'apps.identity.api.webauthn.auth.get_authenticator_by_credential_id', return_value=factor,
        ), patch(
            'apps.identity.api.webauthn.auth.complete_authentication', return_value=factor,
        ):
            refreshed = self.post_json('/auth/webauthn/reauthenticate/', {
                'credential': {'id': 'known-id'},
            })
        self.assertEqual(refreshed.status_code, 200, refreshed.content)
        state.refresh_from_db()
        self.assertEqual(state.attempts, 0)
