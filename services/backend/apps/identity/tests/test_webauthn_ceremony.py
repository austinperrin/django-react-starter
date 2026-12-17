"""Exercise signed WebAuthn registration and authentication through local routes."""

import base64
import hashlib
import json
import secrets
import time
from unittest.mock import patch

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import format_hotp_value, hotp_value
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from django.core import mail
from django.core.cache import caches
from django.test import Client, override_settings
from django.utils import timezone
from fido2.cose import ES256
from fido2.utils import websafe_decode, websafe_encode
from fido2.webauthn import (
    AttestationObject, AttestedCredentialData, AuthenticationResponse,
    AuthenticatorAssertionResponse, AuthenticatorAttestationResponse,
    AuthenticatorData, CollectedClientData, RegistrationResponse,
)

from apps.identity.models import FactorFailure, User
from config.settings import runtime_secrets
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}
RP_ID = 'localhost'
ORIGIN = 'http://localhost'


@override_settings(
    ROOT_URLCONF='apps.identity.api.urls', ALLOWED_HOSTS=[RP_ID], MAILERS=TEST_MAILERS,
)
class WebAuthnCeremonyTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        self.user = User.objects.create_user('passkey@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=['state', 'email_verified_at'])
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, verified=True, primary=True,
        )
        self.client = Client(enforce_csrf_checks=True, HTTP_HOST=RP_ID)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.private_key = ec.generate_private_key(ec.SECP256R1())
        self.credential_id = secrets.token_bytes(32)

    def post(self, path, payload):
        return self.client.post(
            path, data=json.dumps(payload), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def refresh_csrf(self):
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def registration_response(self, challenge, *, cross_origin=False):
        credential_data = AttestedCredentialData.create(
            b'\0' * 16, self.credential_id,
            ES256.from_cryptography_key(self.private_key.public_key()),
        )
        auth_data = AuthenticatorData.create(
            hashlib.sha256(RP_ID.encode()).digest(),
            AuthenticatorData.FLAG.UP | AuthenticatorData.FLAG.UV | AuthenticatorData.FLAG.AT,
            0, credential_data,
        )
        client_data = CollectedClientData.create(
            CollectedClientData.TYPE.CREATE, websafe_decode(challenge), ORIGIN,
            cross_origin=cross_origin,
            top_origin='https://other.example' if cross_origin else None,
        )
        return dict(RegistrationResponse(
            raw_id=self.credential_id,
            response=AuthenticatorAttestationResponse(
                client_data=client_data,
                attestation_object=AttestationObject.create('none', auth_data, {}),
            ),
        ))

    def assertion_response(self, challenge, *, origin=ORIGIN, verified=True, cross_origin=False):
        flags = AuthenticatorData.FLAG.UP
        if verified:
            flags |= AuthenticatorData.FLAG.UV
        auth_data = AuthenticatorData.create(
            hashlib.sha256(RP_ID.encode()).digest(), flags, 1,
        )
        client_data = CollectedClientData.create(
            CollectedClientData.TYPE.GET, websafe_decode(challenge), origin,
            cross_origin=cross_origin,
            top_origin='https://other.example' if cross_origin else None,
        )
        signature = self.private_key.sign(
            bytes(auth_data) + client_data.hash, ec.ECDSA(hashes.SHA256()),
        )
        return dict(AuthenticationResponse(
            raw_id=self.credential_id,
            response=AuthenticatorAssertionResponse(
                client_data=client_data, authenticator_data=auth_data,
                signature=signature,
            ),
        ))

    def enroll(self):
        self.assertEqual(self.post('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 200)
        self.refresh_csrf()
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        options = self.client.get('/auth/webauthn/')
        self.assertEqual(options.status_code, 200, options.content)
        challenge = options.json()['data']['creation_options']['publicKey']['challenge']
        with self.captureOnCommitCallbacks(execute=True):
            created = self.post('/auth/webauthn/', {
                'name': 'Test passkey',
                'credential': self.registration_response(challenge),
            })
        self.assertEqual(created.status_code, 200, created.content)
        self.assertEqual(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.WEBAUTHN,
        ).count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertIn('security key or passkey', mail.outbox[0].body)
        self.assertIn('If you did not make this change', mail.outbox[0].body)

    def start_login(self):
        self.refresh_csrf()
        response = self.post('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(response.status_code, 401, response.content)
        self.refresh_csrf()
        options = self.client.get('/auth/webauthn/authenticate/')
        self.assertEqual(options.status_code, 200, options.content)
        return options.json()['data']['request_options']['publicKey']['challenge']

    def test_signed_passkey_enrollment_login_and_reauthentication(self):
        self.enroll()
        challenge = self.start_login()
        accepted = self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(challenge),
        })
        self.assertEqual(accepted.status_code, 200, accepted.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 200)
        self.refresh_csrf()
        options = self.client.get('/auth/webauthn/reauthenticate/')
        self.assertEqual(options.status_code, 200, options.content)
        challenge = options.json()['data']['request_options']['publicKey']['challenge']
        response = self.post('/auth/webauthn/reauthenticate/', {
            'credential': self.assertion_response(challenge),
        })
        self.assertEqual(response.status_code, 200, response.content)

    def test_list_and_remove_named_passkey_after_fresh_confirmation(self):
        self.enroll()
        challenge = self.start_login()
        self.assertEqual(self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(challenge),
        }).status_code, 200)
        self.refresh_csrf()
        factor = Authenticator.objects.get(user=self.user, type=Authenticator.Type.WEBAUTHN)
        self.assertEqual(self.client.get('/auth/factors/').json()['factors'], [{
            'id': factor.pk, 'type': 'webauthn', 'name': 'Test passkey', 'available': True,
        }])
        payload = json.dumps({'authenticators': [factor.pk]})
        self.assertEqual(self.client.delete(
            '/auth/webauthn/', data=payload, content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        ).status_code, 401)
        options = self.client.get('/auth/webauthn/reauthenticate/')
        challenge = options.json()['data']['request_options']['publicKey']['challenge']
        self.assertEqual(self.post('/auth/webauthn/reauthenticate/', {
            'credential': self.assertion_response(challenge),
        }).status_code, 200)
        with self.captureOnCommitCallbacks(execute=True):
            removed = self.client.delete(
                '/auth/webauthn/', data=payload, content_type='application/json',
                HTTP_X_CSRFTOKEN=self.csrf,
            )
        self.assertEqual(removed.status_code, 200, removed.content)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].to, [self.user.email])
        self.assertIn('removed', mail.outbox[1].body)
        self.assertIn('If you did not make this change', mail.outbox[1].body)
        self.assertFalse(Authenticator.objects.filter(pk=factor.pk).exists())
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)

    def test_cannot_remove_last_required_passkey(self):
        self.enroll()
        self.user.is_superuser = True
        self.user.save(update_fields=['is_superuser'])
        challenge = self.start_login()
        self.assertEqual(self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(challenge),
        }).status_code, 200)
        self.refresh_csrf()
        options = self.client.get('/auth/webauthn/reauthenticate/')
        challenge = options.json()['data']['request_options']['publicKey']['challenge']
        self.assertEqual(self.post('/auth/webauthn/reauthenticate/', {
            'credential': self.assertion_response(challenge),
        }).status_code, 200)
        factor = Authenticator.objects.get(user=self.user, type=Authenticator.Type.WEBAUTHN)
        response = self.client.delete(
            '/auth/webauthn/', data=json.dumps({'authenticators': [factor.pk]}),
            content_type='application/json', HTTP_X_CSRFTOKEN=self.csrf,
        )
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(response.json()['error'], 'last_required_factor')
        self.assertTrue(Authenticator.objects.filter(pk=factor.pk).exists())

    @patch.dict(runtime_secrets, {
        'mfa_encryption_keys': {'test': base64.b64encode(b't' * 32).decode('ascii')},
        'mfa_active_key_id': 'test',
    })
    def test_passkey_can_authorize_adding_authenticator_app(self):
        self.enroll()
        challenge = self.start_login()
        self.assertEqual(self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(challenge),
        }).status_code, 200)
        self.refresh_csrf()
        self.assertEqual(self.client.get('/auth/totp/').status_code, 401)
        options = self.client.get('/auth/webauthn/reauthenticate/')
        challenge = options.json()['data']['request_options']['publicKey']['challenge']
        self.assertEqual(self.post('/auth/webauthn/reauthenticate/', {
            'credential': self.assertion_response(challenge),
        }).status_code, 200)
        setup = self.client.get('/auth/totp/')
        self.assertEqual(setup.status_code, 404, setup.content)
        secret = setup.json()['meta']['secret']
        code = format_hotp_value(hotp_value(secret, int(time.time()) // 30))
        activated = self.post('/auth/totp/', {'code': code})
        self.assertEqual(activated.status_code, 200, activated.content)
        self.assertTrue(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.TOTP,
        ).exists())

    def test_wrong_origin_and_missing_user_verification_fail(self):
        self.enroll()
        challenge = self.start_login()
        wrong_origin = self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(challenge, origin='https://other.example'),
        })
        self.assertEqual(wrong_origin.status_code, 400, wrong_origin.content)
        no_verification = self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(challenge, verified=False),
        })
        self.assertEqual(no_verification.status_code, 400, no_verification.content)
        factor = Authenticator.objects.get(user=self.user, type=Authenticator.Type.WEBAUTHN)
        self.assertEqual(FactorFailure.objects.get(authenticator=factor).attempts, 2)

    def test_cross_origin_registration_and_assertion_are_rejected(self):
        self.assertEqual(self.post('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        }).status_code, 200)
        self.refresh_csrf()
        self.assertEqual(self.post('/auth/reauthenticate/', {
            'password': TEST_PASSWORD,
        }).status_code, 200)
        options = self.client.get('/auth/webauthn/')
        challenge = options.json()['data']['creation_options']['publicKey']['challenge']
        refused = self.post('/auth/webauthn/', {
            'name': 'Other origin',
            'credential': self.registration_response(challenge, cross_origin=True),
        })
        self.assertEqual(refused.status_code, 400, refused.content)
        self.assertFalse(Authenticator.objects.filter(
            user=self.user, type=Authenticator.Type.WEBAUTHN,
        ).exists())

        self.client.delete('/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.refresh_csrf()
        self.enroll()
        challenge = self.start_login()
        refused = self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(challenge, cross_origin=True),
        })
        self.assertEqual(refused.status_code, 400, refused.content)

    def test_wrong_challenge_and_invalid_signature_fail_without_session(self):
        self.enroll()
        challenge = self.start_login()
        wrong_challenge = self.post('/auth/webauthn/authenticate/', {
            'credential': self.assertion_response(websafe_encode(secrets.token_bytes(32))),
        })
        self.assertEqual(wrong_challenge.status_code, 400, wrong_challenge.content)

        invalid = self.assertion_response(challenge)
        invalid['response']['signature'] = websafe_encode(b'invalid-signature')
        bad_signature = self.post('/auth/webauthn/authenticate/', {
            'credential': invalid,
        })
        self.assertEqual(bad_signature.status_code, 400, bad_signature.content)
        self.assertEqual(self.client.get('/auth/session/').status_code, 401)
        factor = Authenticator.objects.get(user=self.user, type=Authenticator.Type.WEBAUTHN)
        self.assertEqual(FactorFailure.objects.get(authenticator=factor).attempts, 2)
