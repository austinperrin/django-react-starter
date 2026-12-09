"""Verify local password hashing and compromised-choice validation."""

import hashlib
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from django.contrib.auth.hashers import check_password, get_hasher, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from apps.identity.password_policy import PwnedPasswordValidator


SAFE_PASSWORD = 'a-long-private-passphrase-with-words-2026'


class PasswordPolicyTests(SimpleTestCase):
    def test_argon2id_is_default_and_legacy_pbkdf2_still_verifies(self):
        self.assertEqual(get_hasher().algorithm, 'argon2')
        self.assertTrue(make_password(SAFE_PASSWORD).startswith('argon2$argon2id$'))
        old_hash = make_password(SAFE_PASSWORD, hasher='pbkdf2_sha256')
        self.assertTrue(check_password(SAFE_PASSWORD, old_hash))

    @patch('apps.identity.password_policy.urlopen')
    def test_minimum_length_and_long_passphrases(self, urlopen):
        urlopen.side_effect = lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n')
        with self.assertRaises(ValidationError):
            validate_password('short-but-okay')
        validate_password(SAFE_PASSWORD)
        validate_password(SAFE_PASSWORD * 30)

    @patch('apps.identity.password_policy.urlopen')
    def test_common_and_numeric_only_choices_are_rejected(self, urlopen):
        urlopen.side_effect = lambda *args, **kwargs: BytesIO(b'0' * 35 + b':0\n')
        with self.assertRaises(ValidationError) as common:
            validate_password('password')
        with self.assertRaises(ValidationError) as numeric:
            validate_password('12345678901234567890')
        self.assertIn('password_too_common', [item.code for item in common.exception.error_list])
        self.assertIn('password_entirely_numeric', [item.code for item in numeric.exception.error_list])

    @patch('apps.identity.password_policy.urlopen')
    def test_compromised_choice_sends_only_sha1_prefix_with_padding(self, urlopen):
        digest = hashlib.sha1(SAFE_PASSWORD.encode(), usedforsecurity=False).hexdigest().upper()
        urlopen.return_value = BytesIO(f'{digest[5:]}:17\n'.encode())

        with self.assertRaises(ValidationError) as raised:
            PwnedPasswordValidator().validate(SAFE_PASSWORD)

        self.assertEqual(raised.exception.code, 'password_compromised')
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, f'https://api.pwnedpasswords.com/range/{digest[:5]}')
        self.assertEqual(request.get_header('Add-padding'), 'true')
        self.assertNotIn(SAFE_PASSWORD, request.full_url)
        self.assertNotIn(digest, request.full_url)
        self.assertEqual(urlopen.call_args.kwargs['timeout'], 3)

    @patch('apps.identity.password_policy.urlopen')
    def test_padding_entries_do_not_block_a_password(self, urlopen):
        digest = hashlib.sha1(SAFE_PASSWORD.encode(), usedforsecurity=False).hexdigest().upper()
        urlopen.return_value = BytesIO(f'{digest[5:]}:0\n'.encode())
        PwnedPasswordValidator().validate(SAFE_PASSWORD)

    @patch('apps.identity.password_policy.urlopen', side_effect=URLError('offline'))
    def test_service_failure_fails_closed_without_password_in_error(self, urlopen):
        with self.assertRaises(ValidationError) as raised:
            PwnedPasswordValidator().validate(SAFE_PASSWORD)
        self.assertEqual(raised.exception.code, 'password_check_unavailable')
        self.assertNotIn(SAFE_PASSWORD, str(raised.exception))
        urlopen.assert_called_once()
