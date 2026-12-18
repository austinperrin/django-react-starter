"""Verify self-service fields and protected password changes."""

import json
import re
from io import BytesIO
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import caches
from django.test import Client, override_settings
from django.utils import timezone

from apps.identity.models import User
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
NEW_PASSWORD = 'Rd7!wP4#kM2sV8qT6@zN9bL3'
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}


@override_settings(ROOT_URLCONF='apps.identity.api.urls', MAILERS=TEST_MAILERS)
class SelfServiceTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        breach_lookup = patch(
            'apps.identity.password_policy.urlopen',
            side_effect=lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n'),
        )
        breach_lookup.start()
        self.addCleanup(breach_lookup.stop)
        self.user = User.objects.create_user('owner@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, verified=True, primary=True,
        )
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def post(self, path, payload):
        return self.client.post(
            path, data=json.dumps(payload), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def put(self, path, payload):
        return self.client.put(
            path, data=json.dumps(payload), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def login(self):
        result = self.post('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(result.status_code, 200, result.content)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def test_profile_only_exposes_and_changes_safe_fields(self):
        self.assertEqual(self.client.get('/auth/profile/').status_code, 401)
        self.login()
        profile = self.client.get('/auth/profile/')
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile['Cache-Control'], 'no-store')
        self.assertEqual(set(profile.json()), {'id', 'email', 'username', 'state'})
        self.assertEqual(self.put('/auth/profile/', {
            'username': 'owner', 'is_superuser': True,
        }).status_code, 400)
        self.assertEqual(self.put('/auth/profile/', {
            'email': 'other@example.test',
        }).status_code, 400)
        changed = self.put('/auth/profile/', {'username': ' owner '})
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(changed.json()['username'], 'owner')
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'owner')
        self.assertFalse(self.user.is_superuser)
        self.assertEqual(self.user.email, 'owner@example.test')

    def test_profile_rejects_duplicate_handle_and_missing_csrf(self):
        User.objects.create_user('other@example.test', TEST_PASSWORD, username='taken')
        self.login()
        self.assertEqual(self.put('/auth/profile/', {'username': 'taken'}).status_code, 409)
        self.assertEqual(self.client.put(
            '/auth/profile/', data=json.dumps({'username': 'owner'}),
            content_type='application/json',
        ).status_code, 403)

    def test_password_change_needs_fresh_proof_and_revokes_session(self):
        self.login()
        denied = self.post('/auth/password/change/', {
            'current_password': TEST_PASSWORD, 'new_password': NEW_PASSWORD,
        })
        self.assertNotEqual(denied.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(TEST_PASSWORD))

        proof = self.post('/auth/reauthenticate/', {'password': TEST_PASSWORD})
        self.assertEqual(proof.status_code, 200, proof.content)
        changed = self.post('/auth/password/change/', {
            'current_password': TEST_PASSWORD, 'new_password': NEW_PASSWORD,
        })
        self.assertLess(changed.status_code, 400, changed.content)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

    @override_settings(DEBUG=False)
    def test_email_change_needs_proof_and_new_address_verification(self):
        self.login()
        payload = {'email': 'New.Owner@Example.test'}
        denied = self.post('/auth/email/change/request/', payload)
        self.assertNotEqual(denied.status_code, 200)
        self.assertEqual(self.user.email, 'owner@example.test')
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        requested = self.post('/auth/email/change/request/', payload)
        self.assertEqual(requested.status_code, 200, requested.content)
        self.assertEqual(mail.outbox[-1].to, ['New.Owner@Example.test'])
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'owner@example.test')
        prior_verification = self.user.email_verified_at

        link = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert link is not None
        self.assertEqual(urlsplit(link.group(0)).netloc, 'testserver')
        token = unquote(urlsplit(link.group(0)).path.rsplit('/', 1)[-1])
        self.assertEqual(self.post('/auth/email/change/complete/', {'token': token}).status_code, 401)
        self.assertEqual(self.post('/auth/reauthenticate/', {'password': TEST_PASSWORD}).status_code, 200)
        changed = self.post('/auth/email/change/complete/', {'token': token})
        self.assertEqual(changed.status_code, 200, changed.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'New.Owner@Example.test')
        assert prior_verification is not None
        assert self.user.email_verified_at is not None
        self.assertGreater(self.user.email_verified_at, prior_verification)
        self.assertEqual(mail.outbox[-1].to, ['owner@example.test'])
        self.assertEqual(EmailAddress.objects.get(user=self.user).email,
                         'new.owner@example.test')
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
        self.assertEqual(self.post('/auth/email/change/complete/', {
            'token': token,
        }).status_code, 401)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        signed_in = self.post('/auth/login/', {
            'email': 'new.owner@example.TEST', 'password': TEST_PASSWORD,
        })
        self.assertEqual(signed_in.status_code, 200, signed_in.content)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        self.assertEqual(self.post('/auth/email/change/complete/', {
            'token': token,
        }).status_code, 400)

    def test_personal_confirmation_cannot_be_reused_for_another_action(self):
        self.login()
        self.assertEqual(self.post('/auth/reauthenticate/', {'password': TEST_PASSWORD}).status_code, 200)
        self.assertEqual(self.post('/auth/email/change/request/', {'email': 'new@example.test'}).status_code, 200)
        self.assertEqual(self.post('/auth/deactivate/', {}).status_code, 401)
        self.user.refresh_from_db()
        self.assertEqual(self.user.state, User.State.ACTIVE)
        self.assertEqual(self.post('/auth/reauthenticate/', {'password': TEST_PASSWORD}).status_code, 200)
        self.assertEqual(self.post('/auth/deactivate/', {}).status_code, 200)

    def test_email_change_rejects_address_owned_by_another_account(self):
        other = User.objects.create_user('taken@example.test', TEST_PASSWORD)
        self.login()
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        result = self.post('/auth/email/change/request/', {
            'email': 'TAKEN@example.test',
        })
        self.assertEqual(result.status_code, 409)
        self.assertFalse(any(other.email in message.to for message in mail.outbox))

    @override_settings(DEBUG=False)
    def test_voluntary_deactivation_and_verified_reactivation(self):
        self.login()
        denied = self.post('/auth/deactivate/', {})
        self.assertNotEqual(denied.status_code, 200)
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        deactivated = self.post('/auth/deactivate/', {})
        self.assertEqual(deactivated.status_code, 200, deactivated.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.state, User.State.SELF_DEACTIVATED)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        unknown = self.post('/auth/reactivate/request/', {
            'email': 'unknown@example.test',
        })
        known = self.post('/auth/reactivate/request/', {
            'email': 'OWNER@example.TEST',
        })
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(unknown.content, known.content)
        self.assertEqual(mail.outbox[-1].to, ['owner@example.test'])
        link = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert link is not None
        self.assertEqual(urlsplit(link.group(0)).netloc, 'testserver')
        token = unquote(urlsplit(link.group(0)).path.rsplit('/', 1)[-1])
        restored = self.post('/auth/reactivate/complete/', {'token': token})
        self.assertEqual(restored.status_code, 200, restored.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.state, User.State.ACTIVE)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
        self.assertEqual(self.post('/auth/reactivate/complete/', {
            'token': token,
        }).status_code, 400)
        self.login()

    @override_settings(DEBUG=True, FRONTEND_ORIGIN='http://localhost:5173')
    def test_reactivation_email_uses_development_frontend_origin(self):
        self.user.state = User.State.SELF_DEACTIVATED
        self.user.save(update_fields=['state'])
        self.assertEqual(self.post('/auth/reactivate/request/', {'email': self.user.email}).status_code, 200)
        self.assertIn('http://localhost:5173/account/reactivate/', str(mail.outbox[-1].body))

    @override_settings(DEBUG=True, FRONTEND_ORIGIN='http://localhost:5173')
    def test_email_change_uses_development_frontend_origin(self):
        self.login()
        self.assertEqual(self.post('/auth/reauthenticate/', {'password': TEST_PASSWORD}).status_code, 200)
        self.assertEqual(self.post('/auth/email/change/request/', {'email': 'new@example.test'}).status_code, 200)
        self.assertIn('http://localhost:5173/account/email/change/', str(mail.outbox[-1].body))

    def test_suspension_blocks_a_previously_requested_reactivation(self):
        self.user.state = User.State.SELF_DEACTIVATED
        self.user.save(update_fields=['state'])
        requested = self.post('/auth/reactivate/request/', {
            'email': self.user.email,
        })
        self.assertEqual(requested.status_code, 200)
        link = re.search(r'https?://[^\s<>]+', str(mail.outbox[-1].body))
        assert link is not None
        token = unquote(urlsplit(link.group(0)).path.rsplit('/', 1)[-1])
        self.user.state = User.State.SUSPENDED
        self.user.save(update_fields=['state'])
        self.assertEqual(self.post('/auth/reactivate/complete/', {
            'token': token,
        }).status_code, 400)
        self.assertEqual(self.post('/auth/reactivate/request/', {
            'email': self.user.email,
        }).status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(IDENTITY_SUPERUSER_MFA_REQUIRED=False)
    def test_last_active_superuser_cannot_self_deactivate(self):
        self.user.is_superuser = True
        self.user.save(update_fields=['is_superuser'])
        self.login()
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        denied = self.post('/auth/deactivate/', {})
        self.assertEqual(denied.status_code, 409, denied.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.state, User.State.ACTIVE)
