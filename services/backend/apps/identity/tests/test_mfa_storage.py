"""Verify encrypted TOTP seeds and hash-only recovery storage."""

import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import (
    TOTP, format_hotp_value, generate_totp_secret, hotp_value,
)
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import connection, connections
from django.test import SimpleTestCase

from apps.identity.mfa_adapter import MFAAdapter
from apps.identity.models import RecoveryCode, RecoveryFailure, User
from apps.identity.services.recovery_codes import (
    RECOVERY_CODE_COUNT, RECOVERY_FAILURE_CEILING, redeem_recovery_code,
    redeem_recovery_code_with_limit, replace_recovery_codes,
)
from config.settings import runtime_secrets
from config.runtime_secrets import load_backend_secrets
from apps.identity.tests.support import IdentityTestCase as TestCase, IdentityTransactionTestCase as TransactionTestCase


SECOND_TEST_KEY = base64.b64encode(b'b' * 32).decode('ascii')

TEST_KEYS = {
    'mfa_encryption_keys': {
        'first': base64.b64encode(b'a' * 32).decode('ascii'),
        'second': SECOND_TEST_KEY,
    },
    'mfa_active_key_id': 'first',
}


class MFAEncryptionTests(SimpleTestCase):
    @patch.dict(runtime_secrets, TEST_KEYS)
    def test_ciphertext_hides_seed_and_rotation_preserves_old_seeds(self):
        adapter = MFAAdapter()
        first = adapter.encrypt('JBSWY3DPEHPK3PXP')
        self.assertTrue(first.startswith('v1:first:'))
        self.assertNotIn('JBSWY3DPEHPK3PXP', first)
        self.assertEqual(adapter.decrypt(first), 'JBSWY3DPEHPK3PXP')
        with patch.dict(runtime_secrets, {'mfa_active_key_id': 'second'}):
            second = adapter.encrypt('JBSWY3DPEHPK3PXP')
            self.assertTrue(second.startswith('v1:second:'))
            self.assertEqual(adapter.decrypt(first), 'JBSWY3DPEHPK3PXP')
            self.assertEqual(adapter.decrypt(second), 'JBSWY3DPEHPK3PXP')

    @patch.dict(runtime_secrets, TEST_KEYS)
    def test_tampered_or_missing_key_fails_closed(self):
        adapter = MFAAdapter()
        encrypted = adapter.encrypt('JBSWY3DPEHPK3PXP')
        version, key_id, encoded = encrypted.split(':', 2)
        payload = bytearray(base64.b64decode(encoded))
        payload[-1] ^= 1
        tampered = ':'.join((version, key_id, base64.b64encode(payload).decode()))
        with self.assertRaises(ImproperlyConfigured) as caught:
            adapter.decrypt(tampered)
        self.assertNotIn('JBSWY3DPEHPK3PXP', str(caught.exception))
        with patch.dict(runtime_secrets, {
            'mfa_encryption_keys': {'second': SECOND_TEST_KEY},
            'mfa_active_key_id': 'second',
        }):
            with self.assertRaises(ImproperlyConfigured):
                adapter.decrypt(encrypted)

    def test_missing_runtime_key_blocks_enrollment(self):
        with patch.dict(runtime_secrets, {
            'mfa_encryption_keys': None, 'mfa_active_key_id': None,
        }):
            with self.assertRaises(ImproperlyConfigured):
                MFAAdapter().encrypt('JBSWY3DPEHPK3PXP')


class TOTPStorageTests(TestCase):
    def test_runtime_file_supplies_enrollment_and_rotation_keys(self):
        user = User.objects.create_user('runtime-totp@example.test', 'test-password-only-12345')
        with tempfile.TemporaryDirectory(prefix='mfa-runtime-test-') as directory:
            path = Path(directory) / 'backend.json'
            values = {
                'django_secret_key': 'test-only-' * 7,
                'postgres_db': 'test_db',
                'postgres_user': 'test_user',
                'postgres_password': 'disposable-test-value',
                'cache_url': 'redis://127.0.0.1:6379/0',
                **TEST_KEYS,
            }

            def render():
                path.write_text(json.dumps(values))
                path.chmod(0o600)
                return load_backend_secrets()

            with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(path)}):
                with patch.dict(runtime_secrets, render(), clear=True):
                    authenticator = TOTP.activate(user, generate_totp_secret())
                    first = authenticator.instance.data['secret']
                    self.assertTrue(first.startswith('v1:first:'))

                    values['mfa_active_key_id'] = 'second'
                    runtime_secrets.update(render())  # Simulate the next startup.
                    call_command('rewrap_totp_secrets', verbosity=0)
                    authenticator.instance.refresh_from_db()
                    second = authenticator.instance.data['secret']
                    self.assertTrue(second.startswith('v1:second:'))

                    values['mfa_encryption_keys'] = {'second': SECOND_TEST_KEY}
                    runtime_secrets.update(render())
                    self.assertTrue(MFAAdapter().decrypt(second))

    @patch.dict(runtime_secrets, TEST_KEYS)
    def test_allauth_totp_uses_encrypted_seed(self):
        user = User.objects.create_user('totp@example.test', 'test-password-only-12345')
        secret = generate_totp_secret()
        authenticator = TOTP.activate(user, secret)
        stored = Authenticator.objects.get(pk=authenticator.instance.pk)
        self.assertNotEqual(stored.data['secret'], secret)
        self.assertTrue(stored.data['secret'].startswith('v1:first:'))
        self.assertFalse(Authenticator.objects.filter(
            user=user, type=Authenticator.Type.RECOVERY_CODES,
        ).exists())
        fixed_time = 1_700_000_000
        code = format_hotp_value(hotp_value(secret, fixed_time // 30))
        with patch('allauth.mfa.totp.internal.auth.time.time', return_value=fixed_time):
            self.assertTrue(TOTP(stored).validate_code(code))

    @patch.dict(runtime_secrets, TEST_KEYS)
    def test_rewrap_allows_old_key_to_be_retired(self):
        user = User.objects.create_user(
            'rotation@example.test', 'test-password-only-12345'
        )
        authenticator = TOTP.activate(user, generate_totp_secret())
        with patch.dict(runtime_secrets, {'mfa_active_key_id': 'second'}):
            call_command('rewrap_totp_secrets', verbosity=0)
            authenticator.instance.refresh_from_db()
            encrypted = authenticator.instance.data['secret']
            self.assertTrue(encrypted.startswith('v1:second:'))
            with patch.dict(runtime_secrets, {
                'mfa_encryption_keys': {'second': SECOND_TEST_KEY},
            }):
                self.assertTrue(MFAAdapter().decrypt(encrypted))


class RecoveryCodeStorageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            'recovery@example.test', 'test-password-only-12345'
        )

    def test_codes_are_random_hash_only_single_use_and_replaceable(self):
        codes = replace_recovery_codes(self.user)
        self.assertEqual(len(codes), RECOVERY_CODE_COUNT)
        self.assertEqual(len(set(codes)), RECOVERY_CODE_COUNT)
        self.assertTrue(all(len(base64.urlsafe_b64decode(code + '==')) >= 16
                            for code in codes))
        digests = set(RecoveryCode.objects.filter(user=self.user)
                      .values_list('digest', flat=True))
        self.assertTrue(all(code not in digests for code in codes))
        self.assertTrue(redeem_recovery_code(self.user, codes[0]))
        self.assertFalse(redeem_recovery_code(self.user, codes[0]))
        self.assertFalse(redeem_recovery_code(self.user, 'invalid'))
        replacements = replace_recovery_codes(self.user)
        self.assertEqual(len(replacements), RECOVERY_CODE_COUNT)
        self.assertFalse(redeem_recovery_code(self.user, codes[1]))
        self.assertTrue(redeem_recovery_code(self.user, replacements[0]))


class RecoveryCodeConcurrencyTests(TransactionTestCase):
    serialized_rollback = True

    def test_only_one_worker_can_redeem_a_code(self):
        if connection.vendor != 'postgresql':
            self.skipTest('PostgreSQL concurrency check')
        user = User.objects.create_user(
            'concurrency@example.test', 'test-password-only-12345'
        )
        code = replace_recovery_codes(user)[0]

        def redeem(_):
            try:
                return redeem_recovery_code(user, code)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(redeem, range(12)))
        self.assertEqual(sum(results), 1)

    def test_limited_redemption_accepts_one_code_across_workers(self):
        if connection.vendor != 'postgresql':
            self.skipTest('PostgreSQL concurrency check')
        user = User.objects.create_user(
            'limited-concurrency@example.test', 'test-password-only-12345'
        )
        code = replace_recovery_codes(user)[0]

        def redeem(_):
            try:
                return redeem_recovery_code_with_limit(user, code)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(redeem, range(12)))
        self.assertEqual(sum(results), 1)
        self.assertLessEqual(
            RecoveryFailure.objects.get(user=user).attempts, 11,
        )

    def test_limited_redemption_stops_at_ceiling_across_workers(self):
        if connection.vendor != 'postgresql':
            self.skipTest('PostgreSQL concurrency check')
        user = User.objects.create_user(
            'recovery-ceiling@example.test', 'test-password-only-12345'
        )
        RecoveryFailure.objects.create(user=user)

        def attempt(_):
            try:
                return redeem_recovery_code_with_limit(user, 'invalid')
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(attempt, range(120)))
        state = RecoveryFailure.objects.get(user=user)
        self.assertFalse(any(results))
        self.assertEqual(state.attempts, RECOVERY_FAILURE_CEILING)
        self.assertIsNotNone(state.disabled_at)
