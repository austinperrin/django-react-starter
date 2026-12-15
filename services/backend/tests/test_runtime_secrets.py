"""Verify the backend's private runtime configuration boundary."""

import base64
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
from config.runtime_secrets import load_backend_secrets  # noqa: E402


def load_settings_module():
    """Evaluate settings against the test file without changing Django's cache."""
    spec = importlib.util.spec_from_file_location(
        'config.settings_probe', BACKEND_ROOT / 'config' / 'settings.py'
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RuntimeSecretsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='backend-secrets-test-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'backend.json'
        self.values = {
            'django_secret_key': 'test-only-' * 7,
            'postgres_db': 'test_db',
            'postgres_user': 'test_user',
            'postgres_password': 'disposable-test-value',
            'cache_url': 'redis://127.0.0.1:6379/0',
            'mail_host': 'mail.example.test',
            'mail_port': 587,
            'mail_security': 'starttls',
            'mail_from_address': 'accounts@example.test',
        }
        self.path.write_text(json.dumps(self.values))
        self.path.chmod(0o600)

    def test_settings_use_runtime_file_and_postgresql(self):
        with patch.dict(os.environ, {
            'BACKEND_SECRETS_FILE': str(self.path),
            'POSTGRES_HOST': 'db.internal',
            'POSTGRES_PORT': '5433',
            'BACKEND_DEBUG': '0',
        }):
            settings = load_settings_module()
        self.assertEqual(settings.SECRET_KEY, self.values['django_secret_key'])
        self.assertEqual(settings.DATABASES['default']['ENGINE'],
                         'django.db.backends.postgresql')
        self.assertEqual(settings.DATABASES['default']['PASSWORD'],
                         self.values['postgres_password'])
        self.assertEqual(settings.DATABASES['default']['HOST'], 'db.internal')
        self.assertEqual(settings.DATABASES['default']['PORT'], '5433')
        self.assertEqual(settings.DATABASES['default']['OPTIONS']['sslmode'], 'verify-full')
        self.assertFalse(settings.DEBUG)
        self.assertEqual(settings.CACHES['default']['BACKEND'],
                         'django.core.cache.backends.redis.RedisCache')
        self.assertEqual(settings.CACHES['default']['LOCATION'],
                         self.values['cache_url'])
        self.assertEqual(settings.DEFAULT_FROM_EMAIL, 'accounts@example.test')
        self.assertEqual(settings.MAILERS['default']['OPTIONS']['host'], 'mail.example.test')
        self.assertTrue(settings.MAILERS['default']['OPTIONS']['use_tls'])

    def test_missing_file_location_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ImproperlyConfigured, 'BACKEND_SECRETS_FILE'):
                load_backend_secrets()

    def test_debug_links_use_localhost_for_passkey_compatibility(self):
        with patch.dict(os.environ, {
            'BACKEND_SECRETS_FILE': str(self.path),
            'BACKEND_DEBUG': '1',
        }):
            settings = load_settings_module()
        self.assertEqual(settings.FRONTEND_ORIGIN, 'http://localhost:5173')
        self.assertEqual(
            settings.HEADLESS_FRONTEND_URLS['account_reset_password_from_key'],
            'http://localhost:5173/account/password/reset/key/{key}',
        )

    def test_insecure_permissions_are_rejected(self):
        if os.name != 'posix':
            self.skipTest('POSIX file modes required')
        self.path.chmod(0o644)
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'owner-only'):
                load_backend_secrets()

    def test_invalid_content_does_not_appear_in_error(self):
        self.path.write_text('{secret-value-should-not-appear')
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaises(ImproperlyConfigured) as caught:
                load_backend_secrets()
        self.assertNotIn('secret-value-should-not-appear', str(caught.exception))

    def test_cache_url_requires_tls_when_not_local(self):
        self.values['cache_url'] = 'redis://cache.internal:6379/0'
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'verified TLS'):
                load_backend_secrets()

    def test_cache_url_rejects_embedded_credentials(self):
        self.values['cache_url'] = 'rediss://user:secret@cache.internal:6379/0'
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaises(ImproperlyConfigured) as caught:
                load_backend_secrets()
        self.assertNotIn('secret', str(caught.exception))

    def test_cache_url_cannot_disable_tls_verification(self):
        self.values['cache_url'] = 'rediss://cache.internal:6379/0?ssl_cert_reqs=none'
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'connection options'):
                load_backend_secrets()

    def test_secure_remote_cache_url_is_accepted(self):
        self.values['cache_url'] = 'rediss://cache.internal:6379/0'
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            self.assertEqual(load_backend_secrets()['cache_url'], self.values['cache_url'])

    def test_required_values_must_be_present(self):
        del self.values['postgres_password']
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'postgres_password'):
                load_backend_secrets()

    def test_mail_delivery_requires_verified_transport_and_complete_credentials(self):
        self.values['mail_security'] = 'none'
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'mail_security'):
                load_backend_secrets()

        self.values['mail_security'] = 'tls'
        self.values['mail_username'] = 'mailer'
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            with self.assertRaisesRegex(ImproperlyConfigured, 'both username and password'):
                load_backend_secrets()

    def test_non_debug_startup_rejects_console_only_mail(self):
        for field in ('mail_host', 'mail_port', 'mail_security', 'mail_from_address'):
            del self.values[field]
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {
            'BACKEND_SECRETS_FILE': str(self.path), 'BACKEND_DEBUG': '0',
        }):
            with self.assertRaisesRegex(ImproperlyConfigured, 'Production mail delivery'):
                load_settings_module()

    def test_mfa_key_ring_is_checked_when_runtime_file_loads(self):
        self.values['mfa_encryption_keys'] = {
            'first': base64.b64encode(b'a' * 32).decode('ascii'),
        }
        self.values['mfa_active_key_id'] = 'first'
        self.path.write_text(json.dumps(self.values))
        with patch.dict(os.environ, {'BACKEND_SECRETS_FILE': str(self.path)}):
            self.assertEqual(load_backend_secrets()['mfa_active_key_id'], 'first')
            self.values['mfa_active_key_id'] = 'missing'
            self.path.write_text(json.dumps(self.values))
            with self.assertRaisesRegex(ImproperlyConfigured, 'active MFA encryption key'):
                load_backend_secrets()


if __name__ == '__main__':
    unittest.main()
