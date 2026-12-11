"""Encrypt django-allauth TOTP seeds with versioned runtime keys."""

import base64
import binascii
import os

from allauth.mfa.adapter import DefaultMFAAdapter
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.core.exceptions import ImproperlyConfigured

from config.runtime_secrets import decode_mfa_keys
from config.settings import runtime_secrets


def configured_mfa_keys():
    return decode_mfa_keys(runtime_secrets)


class MFAAdapter(DefaultMFAAdapter):
    """Keep TOTP seeds encrypted while permitting reviewed key rotation."""

    def encrypt(self, text: str) -> str:
        keys, active = configured_mfa_keys()
        nonce = os.urandom(12)
        aad = f'identity.totp.v1:{active}'.encode('ascii')
        ciphertext = AESGCM(keys[active]).encrypt(nonce, text.encode('utf-8'), aad)
        payload = base64.b64encode(nonce + ciphertext).decode('ascii')
        return f'v1:{active}:{payload}'

    def decrypt(self, encrypted_text: str) -> str:
        keys, _ = configured_mfa_keys()
        try:
            version, key_id, encoded = encrypted_text.split(':', 2)
            if version != 'v1' or key_id not in keys:
                raise ValueError
            payload = base64.b64decode(encoded, validate=True)
            if len(payload) < 28:
                raise ValueError
            aad = f'identity.totp.v1:{key_id}'.encode('ascii')
            plaintext = AESGCM(keys[key_id]).decrypt(payload[:12], payload[12:], aad)
            return plaintext.decode('utf-8')
        except (AttributeError, binascii.Error, InvalidTag, UnicodeDecodeError, ValueError):
            raise ImproperlyConfigured('An MFA secret could not be decrypted.') from None
