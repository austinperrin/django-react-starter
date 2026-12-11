"""Reject breached password choices using a padded partial-hash query."""

import hashlib
from http.client import HTTPException
from urllib.request import Request, urlopen

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class PwnedPasswordValidator:
    """Check a SHA-1 prefix without sending the password or full hash."""

    def validate(self, password, user=None):
        digest = hashlib.sha1(password.encode('utf-8'), usedforsecurity=False).hexdigest().upper()
        prefix, suffix = digest[:5], digest[5:]
        request = Request(
            f'https://api.pwnedpasswords.com/range/{prefix}',
            headers={'Add-Padding': 'true', 'User-Agent': 'PasswordSafetyCheck/1.0'},
        )
        try:
            with urlopen(request, timeout=3) as response:
                body = response.read(2 * 1024 * 1024 + 1)
            if len(body) > 2 * 1024 * 1024:
                raise ValueError('Oversized password range response.')
            lines = body.decode('ascii').splitlines()
            if not lines:
                raise ValueError('Empty password range response.')
            for line in lines:
                found_suffix, count = line.split(':', 1)
                if len(found_suffix) != 35 or not count.isdecimal():
                    raise ValueError('Malformed password range response.')
                if found_suffix.upper() == suffix and int(count) > 0:
                    raise ValidationError(
                        _('Choose a password that has not appeared in known breaches.'),
                        code='password_compromised',
                    )
        except (OSError, HTTPException, UnicodeError, ValueError) as exc:
            raise ValidationError(
                _('Password safety check is temporarily unavailable. Try again later.'),
                code='password_check_unavailable',
            ) from exc

    def get_help_text(self):
        return _('Your password must not appear in known breaches.')
