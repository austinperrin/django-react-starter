"""Verify factor changes require fresh proof and preserve required MFA."""

import base64
import json
import time
from types import SimpleNamespace
from unittest.mock import patch

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    TOTP, format_hotp_value, generate_totp_secret, hotp_value,
)
from django.core import mail
from django.core.cache import caches
from django.conf import settings
from django.db import transaction
from django.test import Client, RequestFactory, override_settings
from django.utils import timezone

from apps.identity.adapters import AccountAdapter
from apps.identity.models import FactorFailure, RecoveryCode, RecoveryFailure, SecurityEvent, User
from apps.identity.services.recent_authentication import recently_authorized_factor_change
from apps.identity.services.recovery_codes import (
    redeem_recovery_code, replace_recovery_codes,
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
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}
SAME_ORIGIN_REGISTRATION = SimpleNamespace(response=SimpleNamespace(
    client_data=SimpleNamespace(cross_origin=False, top_origin=None),
))


@override_settings(ROOT_URLCONF='apps.identity.api.urls', MAILERS=TEST_MAILERS)
class FactorManagementTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        keys = patch.dict(runtime_secrets, TEST_KEYS)
        keys.start()
        self.addCleanup(keys.stop)
        self.user = User.objects.create_user('factor@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, primary=True, verified=True,
        )
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def post(self, path, payload):
        return self.client.post(
            path, data=json.dumps(payload), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def login(self):
        response = self.post('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        })
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        return response

    def current_code(self, secret, *, offset=0):
        return format_hotp_value(hotp_value(secret, int(time.time()) // 30 + offset))

    def test_security_method_list_is_private_and_not_cached(self):
        self.assertEqual(self.client.get('/auth/factors/').status_code, 401)
        other = User.objects.create_user('other-factor@example.test', TEST_PASSWORD)
        TOTP.activate(other, generate_totp_secret())
        self.assertEqual(self.login().status_code, 200)
        response = self.client.get('/auth/factors/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['factors'], [])
        self.assertEqual(response['Cache-Control'], 'no-store')

    def test_security_method_notification_requires_verified_address_and_commit(self):
        adapter = AccountAdapter()
        mail.get_connection()
        EmailAddress.objects.filter(user=self.user).update(verified=False)
        with self.captureOnCommitCallbacks(execute=True):
            adapter.send_notification_mail('mfa/email/webauthn_added', self.user)
        self.assertEqual(len(mail.outbox), 0)
        EmailAddress.objects.filter(user=self.user).update(verified=True)
        with self.captureOnCommitCallbacks(execute=True):
            try:
                with transaction.atomic():
                    adapter.send_notification_mail('mfa/email/webauthn_added', self.user)
                    raise ValueError('roll back')
            except ValueError:
                pass
        self.assertEqual(len(mail.outbox), 0)

    def test_security_method_list_contains_only_owned_methods(self):
        secret = generate_totp_secret()
        factor = TOTP.activate(self.user, secret).instance
        other = User.objects.create_user('other-factor@example.test', TEST_PASSWORD)
        TOTP.activate(other, generate_totp_secret())
        self.assertEqual(self.login().status_code, 401)
        with override_settings(MFA_TOTP_TOLERANCE=1):
            self.assertEqual(self.post('/auth/mfa/authenticate/', {
                'code': self.current_code(secret),
            }).status_code, 200)
        response = self.client.get('/auth/factors/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['factors'], [{'id': factor.pk, 'type': 'totp', 'available': True}])
        self.assertEqual(response['Cache-Control'], 'no-store')

    def test_first_totp_enrollment_requires_password_reauthentication(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.get('/auth/totp/').status_code, 401)
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)

        setup = self.client.get('/auth/totp/')
        self.assertEqual(setup.status_code, 404, setup.content)
        self.assertEqual(setup['Cache-Control'], 'no-store')
        secret = setup.json()['meta']['secret']
        self.assertEqual(self.post('/auth/email/change/request/', {
            'email': 'new-factor@example.test',
        }).status_code, 401)
        with self.captureOnCommitCallbacks(execute=True):
            activated = self.post('/auth/totp/', {'code': self.current_code(secret)})
        self.assertEqual(activated.status_code, 200, activated.content)
        factor = Authenticator.objects.get(user=self.user, type=Authenticator.Type.TOTP)
        self.assertNotEqual(factor.data['secret'], secret)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.FACTOR_ADDED, subject_id=self.user.pk,
        ).exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertIn('authenticator app', mail.outbox[0].body)
        self.assertIn('If you did not make this change', mail.outbox[0].body)
        self.assertNotIn(secret, mail.outbox[0].body)
        self.assertFalse(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.RECOVERY_CODES,
        ).exists())
        self.assertEqual(self.client.get('/auth/recovery-codes/').status_code, 401)

    def test_totp_setup_confirmation_cannot_be_reused_after_an_attempt(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        setup = self.client.get('/auth/totp/')
        self.assertEqual(setup.status_code, 404, setup.content)
        secret = setup.json()['meta']['secret']
        invalid = self.post('/auth/totp/', {'code': 'not-a-code'})
        self.assertEqual(invalid.status_code, 400, invalid.content)
        retry = self.post('/auth/totp/', {'code': self.current_code(secret)})
        self.assertEqual(retry.status_code, 401, retry.content)
        self.assertFalse(Authenticator.objects.filter(user=self.user, type=Authenticator.Type.TOTP).exists())

    def test_required_account_can_reauthenticate_for_first_factor_setup(self):
        self.user.is_superuser = True
        self.user.save(update_fields=['is_superuser'])
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.get('/auth/totp/').status_code, 401)
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        self.assertEqual(self.client.get('/auth/totp/').status_code, 404)

    def test_recovery_codes_require_fresh_mfa_and_notify_without_code_values(self):
        secret = generate_totp_secret()
        TOTP.activate(self.user, secret)
        self.assertEqual(self.login().status_code, 401)
        with override_settings(MFA_TOTP_TOLERANCE=1):
            self.assertEqual(self.post('/auth/mfa/authenticate/', {
                'code': self.current_code(secret),
            }).status_code, 200)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        self.assertEqual(self.post('/auth/recovery-codes/', {}).status_code, 401)

        caches['default'].clear()  # The reauthentication uses the next TOTP interval.
        with override_settings(MFA_TOTP_TOLERANCE=1):
            self.assertEqual(self.post('/auth/mfa/reauthenticate/', {
                'code': self.current_code(secret, offset=1),
            }).status_code, 200)
        first = self.post('/auth/recovery-codes/', {})
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(first['Cache-Control'], 'no-store')
        codes = first.json()['codes']
        self.assertEqual(len(codes), 10)
        self.assertEqual(RecoveryCode.objects.filter(user=self.user).count(), 10)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(all(code not in mail.outbox[0].body for code in codes))
        self.assertEqual(self.client.get('/auth/recovery-codes/').status_code, 401)

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.post('/auth/mfa/recovery/authenticate/', {
            'code': codes[0],
        }).status_code, 200)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.client.get('/auth/recovery-codes/').json()['remaining'], 9)
        self.assertEqual(self.post('/auth/mfa/recovery/reauthenticate/', {
            'code': codes[1],
        }).status_code, 200)
        replaced = self.post('/auth/recovery-codes/', {})
        self.assertEqual(replaced.status_code, 200, replaced.content)
        self.assertEqual(len(mail.outbox), 2)
        self.assertFalse(redeem_recovery_code(self.user, codes[2]))

    def test_recovery_status_reports_lockout_even_with_unused_codes(self):
        secret = generate_totp_secret()
        TOTP.activate(self.user, secret)
        replace_recovery_codes(self.user)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.post('/auth/mfa/authenticate/', {
            'code': self.current_code(secret),
        }).status_code, 200)
        status = self.client.get('/auth/recovery-codes/')
        self.assertEqual(status.json(), {'remaining': 10, 'locked': False})
        self.assertEqual(status['Cache-Control'], 'no-store')
        failure = RecoveryFailure.objects.create(user=self.user, attempts=100)
        self.assertEqual(self.client.get('/auth/recovery-codes/').json(), {'remaining': 10, 'locked': True})
        failure.attempts = 0
        failure.disabled_at = timezone.now()
        failure.save(update_fields=['attempts', 'disabled_at'])
        self.assertEqual(self.client.get('/auth/recovery-codes/').json(), {'remaining': 10, 'locked': True})

    def test_required_account_cannot_remove_its_last_factor(self):
        self.user.is_superuser = True
        self.user.save(update_fields=['is_superuser'])
        secret = generate_totp_secret()
        TOTP.activate(self.user, secret)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.post('/auth/mfa/authenticate/', {
            'code': self.current_code(secret),
        }).status_code, 200)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        caches['default'].clear()
        with override_settings(MFA_TOTP_TOLERANCE=1):
            self.assertEqual(self.post('/auth/mfa/reauthenticate/', {
                'code': self.current_code(secret, offset=1),
            }).status_code, 200)
        disabled_spare = Authenticator.objects.create(
            user=self.user, type=Authenticator.Type.WEBAUTHN, data={},
        )
        FactorFailure.objects.create(
            authenticator=disabled_spare, disabled_at=timezone.now(),
        )
        blocked = self.client.delete('/auth/totp/', HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(blocked.status_code, 409, blocked.content)
        self.assertEqual(blocked.json()['error'], 'last_required_factor')
        self.assertTrue(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.TOTP,
        ).exists())

    def test_saved_recovery_code_can_rebind_a_disabled_factor(self):
        self.user.is_superuser = True
        self.user.save(update_fields=['is_superuser'])
        factor = TOTP.activate(self.user, generate_totp_secret()).instance
        FactorFailure.objects.create(
            authenticator=factor, disabled_at=timezone.now(), attempts=100,
        )
        codes = replace_recovery_codes(self.user)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.post('/auth/mfa/recovery/authenticate/', {
            'code': codes[0],
        }).status_code, 200)
        self.assertEqual(self.client.get('/auth/factors/').json()['factors'], [{
            'id': factor.pk, 'type': 'totp', 'available': False,
        }])
        failure = FactorFailure.objects.get(authenticator=factor)
        failure.disabled_at = None
        failure.save(update_fields=['disabled_at'])
        self.assertEqual(self.client.get('/auth/factors/').json()['factors'], [{
            'id': factor.pk, 'type': 'totp', 'available': False,
        }])
        failure.disabled_at = timezone.now()
        failure.save(update_fields=['disabled_at'])
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post('/auth/mfa/recovery/reauthenticate/', {
            'code': codes[1],
        }).status_code, 200)
        self.assertEqual(self.client.get('/auth/webauthn/').status_code, 200)
        with patch('allauth.mfa.webauthn.internal.auth.parse_registration_response',
                   return_value=SAME_ORIGIN_REGISTRATION), patch(
            'allauth.mfa.webauthn.internal.auth.complete_registration'
        ):
            rebound = self.post('/auth/webauthn/', {
                'name': 'Replacement key', 'credential': {'id': 'replacement'},
            })
        self.assertEqual(rebound.status_code, 200, rebound.content)
        self.assertTrue(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.WEBAUTHN,
        ).exists())

    def test_optional_account_can_remove_factor_after_fresh_mfa(self):
        secret = generate_totp_secret()
        TOTP.activate(self.user, secret)
        old_code = replace_recovery_codes(self.user)[0]
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.post('/auth/mfa/authenticate/', {
            'code': self.current_code(secret),
        }).status_code, 200)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.client.delete(
            '/auth/totp/', HTTP_X_CSRFTOKEN=self.csrf,
        ).status_code, 401)
        caches['default'].clear()
        with override_settings(MFA_TOTP_TOLERANCE=1):
            self.assertEqual(self.post('/auth/mfa/reauthenticate/', {
                'code': self.current_code(secret, offset=1),
            }).status_code, 200)
        with self.captureOnCommitCallbacks(execute=True):
            removed = self.client.delete('/auth/totp/', HTTP_X_CSRFTOKEN=self.csrf)
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertIn('removed', mail.outbox[0].body)
        self.assertIn('If you did not make this change', mail.outbox[0].body)
        self.assertNotIn(secret, mail.outbox[0].body)
        self.assertFalse(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.TOTP,
        ).exists())
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.FACTOR_REMOVED, subject_id=self.user.pk,
        ).exists())
        self.assertFalse(RecoveryCode.objects.filter(user=self.user).exists())
        self.assertFalse(redeem_recovery_code(self.user, old_code))
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

    def test_stale_proof_and_email_method_cannot_authorize_factor_change(self):
        self.assertNotIn('code', settings.ACCOUNT_REAUTHENTICATION_METHODS)
        request = RequestFactory().post('/auth/totp/')
        request.user = self.user
        with patch(
            'apps.identity.services.recent_authentication.get_authentication_records',
            return_value=[{
                'method': 'password', 'reauthenticated': True,
                'at': time.time() - 301,
            }],
        ):
            self.assertFalse(recently_authorized_factor_change(request))
        with patch(
            'apps.identity.services.recent_authentication.get_authentication_records',
            return_value=[{
                'method': 'code', 'reauthenticated': True,
                'at': time.time(),
            }],
        ):
            self.assertFalse(recently_authorized_factor_change(request))

    def test_passkey_setup_disallows_passwordless_registration(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.get('/auth/webauthn/').status_code, 401)
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        options = self.client.get('/auth/webauthn/')
        self.assertEqual(options.status_code, 200, options.content)
        self.assertEqual(options['Cache-Control'], 'no-store')
        self.assertIn('creation_options', options.json()['data'])
        self.assertEqual(self.client.get('/auth/webauthn/').status_code, 401)
        self.assertEqual(self.post('/auth/email/change/request/', {
            'email': 'new-factor@example.test',
        }).status_code, 401)
        forbidden = self.client.get('/auth/webauthn/?passwordless')
        self.assertEqual(forbidden.status_code, 400)
        with patch('allauth.mfa.webauthn.internal.auth.parse_registration_response',
                   return_value=SAME_ORIGIN_REGISTRATION), patch(
            'allauth.mfa.webauthn.internal.auth.complete_registration'
        ):
            created = self.post('/auth/webauthn/', {
                'name': 'Test key', 'credential': {'id': 'test-credential'},
            })
        self.assertEqual(created.status_code, 200, created.content)
        self.assertEqual(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.WEBAUTHN,
        ).count(), 1)
        self.assertEqual(self.client.get('/auth/factors/').status_code, 401)
        denied = self.client.delete(
            '/auth/webauthn/',
            data=json.dumps({'authenticators': [created.json()['data']['id']]}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )
        self.assertEqual(denied.status_code, 401)
