"""Verify account recovery cannot bypass an enrolled MFA factor."""

import base64
import json
import re
from io import BytesIO
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
from django.core import mail
from django.core.cache import caches
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from apps.identity.models import User
from apps.identity.services.recovery_codes import replace_recovery_codes
from config.settings import runtime_secrets


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
NEW_PASSWORD = 'Rd7!wP4#kM2sV8qT6@zN9bL3'
TEST_KEYS = {
    'mfa_encryption_keys': {'test': base64.b64encode(b't' * 32).decode('ascii')},
    'mfa_active_key_id': 'test',
}
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}


@override_settings(ROOT_URLCONF='apps.identity.api.urls', MAILERS=TEST_MAILERS)
class MFACompletionTests(TestCase):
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
        self.user = User.objects.create_user('recovered@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, verified=True, primary=True,
        )
        TOTP.activate(self.user, generate_totp_secret())
        self.legacy_code = RecoveryCodes.activate(self.user).generate_codes()[0]
        self.project_code = replace_recovery_codes(self.user)[0]
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def post(self, path, payload):
        return self.client.post(
            path, data=json.dumps(payload), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def refresh_csrf(self):
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def test_password_reset_and_email_ownership_leave_mfa_required(self):
        self.assertEqual(self.post('/auth/password/request/', {
            'email': self.user.email,
        }).status_code, 200)
        url = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert url is not None
        reset_key = unquote(urlsplit(url.group(0)).path.rsplit('/', 1)[-1])
        reset = self.post('/auth/password/reset/', {
            'key': reset_key, 'password': NEW_PASSWORD,
        })
        self.assertEqual(reset.status_code, 401, reset.content)
        self.assertTrue(self.user.email_verified_at)
        self.assertTrue(EmailAddress.objects.filter(user=self.user, verified=True).exists())
        self.assertTrue(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.TOTP,
        ).exists())

        self.refresh_csrf()
        login = self.post('/auth/login/', {
            'email': self.user.email, 'password': NEW_PASSWORD,
        })
        self.assertEqual(login.status_code, 401, login.content)
        self.refresh_csrf()
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
        self.assertEqual(self.post('/auth/mfa/authenticate/', {
            'code': self.legacy_code,
        }).status_code, 400)
        self.assertEqual(self.client.delete(
            '/auth/totp/', HTTP_X_CSRFTOKEN=self.csrf,
        ).status_code, 401)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

        completed = self.post('/auth/mfa/recovery/authenticate/', {
            'code': self.project_code,
        })
        self.assertEqual(completed.status_code, 200, completed.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 200)

    def test_email_verification_cannot_satisfy_pre_enrolled_mfa(self):
        signup = self.post('/auth/signup/', {
            'email': 'new@example.test', 'password': TEST_PASSWORD,
        })
        self.assertEqual(signup.status_code, 401, signup.content)
        new_user = User.objects.get(email='new@example.test')
        TOTP.activate(new_user, generate_totp_secret())
        verification = re.search(r'\b([A-Z]{4}-[A-Z]{4})\b', str(mail.outbox[-1].body))
        assert verification is not None
        self.refresh_csrf()
        verified = self.post('/auth/email/verify/', {
            'key': verification.group(1),
        })
        self.assertEqual(verified.status_code, 401, verified.content)
        new_user.refresh_from_db()
        self.assertEqual(new_user.state, User.State.ACTIVE)
        self.assertTrue(EmailAddress.objects.filter(user=new_user, verified=True).exists())
        self.assertEqual(self.client.get('/auth/factors/').status_code, 401)
        self.refresh_csrf()
        self.client.delete('/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.refresh_csrf()
        login = self.post('/auth/login/', {
            'email': new_user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 401, login.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

    def test_claimed_account_keeps_pre_enrolled_mfa_challenge(self):
        claimable = User.objects.create_user('claim@example.test', None, claimable=True)
        TOTP.activate(claimable, generate_totp_secret())
        code = replace_recovery_codes(claimable)[0]
        self.assertEqual(self.post('/auth/claim/request/', {
            'email': claimable.email,
        }).status_code, 200)
        url = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert url is not None
        claim_token = unquote(urlsplit(url.group(0)).path.rsplit('/', 1)[-1])
        self.assertEqual(self.post('/auth/claim/complete/', {
            'token': claim_token, 'password': TEST_PASSWORD,
        }).status_code, 200)
        self.refresh_csrf()
        login = self.post('/auth/login/', {
            'email': claimable.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(login.status_code, 401, login.content)
        self.refresh_csrf()
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
        self.assertEqual(self.post('/auth/mfa/recovery/authenticate/', {
            'code': code,
        }).status_code, 200)
