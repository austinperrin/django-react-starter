"""Load and validate private backend settings delivered at runtime."""

import json
import os
from pathlib import Path
import stat
from ipaddress import ip_address
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import validate_email


REQUIRED_KEYS = (
    'django_secret_key',
    'postgres_db',
    'postgres_user',
    'postgres_password',
    'cache_url',
)
MAX_BYTES = 64 * 1024


def load_backend_secrets():
    """Read a private runtime file without exposing values in error messages."""
    configured_path = os.environ.get('BACKEND_SECRETS_FILE')
    if not configured_path:
        raise ImproperlyConfigured('BACKEND_SECRETS_FILE must name a runtime secret file.')

    path = Path(configured_path)
    if not path.is_absolute():
        raise ImproperlyConfigured('BACKEND_SECRETS_FILE must be an absolute path.')

    repository_root = Path(__file__).resolve().parents[3]
    if path.resolve().is_relative_to(repository_root):
        raise ImproperlyConfigured('The runtime secret file must be outside the repository.')

    flags = os.O_RDONLY
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    try:
        descriptor: int | None = os.open(path, flags)
    except OSError:
        raise ImproperlyConfigured('The runtime secret file is unavailable.') from None

    try:
        assert descriptor is not None
        details = os.fstat(descriptor)
        if not stat.S_ISREG(details.st_mode):
            raise ImproperlyConfigured('The runtime secret path must be a regular file.')
        if os.name == 'posix' and details.st_mode & 0o077:
            raise ImproperlyConfigured('The runtime secret file must have owner-only access.')
        if hasattr(os, 'getuid') and details.st_uid != os.getuid():
            raise ImproperlyConfigured('The runtime secret file must belong to this user.')
        with os.fdopen(descriptor, 'rb') as source:
            descriptor = None
            contents = source.read(MAX_BYTES + 1)
    finally:
        if descriptor is not None:
            os.close(descriptor)

    if len(contents) > MAX_BYTES:
        raise ImproperlyConfigured('The runtime secret file is too large.')
    try:
        values = json.loads(contents)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ImproperlyConfigured('The runtime secret file must contain valid JSON.') from None
    if not isinstance(values, dict):
        raise ImproperlyConfigured('The runtime secret file must contain an object.')
    for key in REQUIRED_KEYS:
        if not isinstance(values.get(key), str) or not values[key]:
            raise ImproperlyConfigured(f'The runtime secret file is missing {key}.')
    if len(values['django_secret_key']) < 50:
        raise ImproperlyConfigured('The Django signing key must be at least 50 characters.')
    try:
        cache = urlsplit(values['cache_url'])
        cache_host = cache.hostname
    except ValueError:
        raise ImproperlyConfigured('cache_url must be a valid cache address.') from None
    if cache.query or cache.fragment:
        raise ImproperlyConfigured('Keep cache connection options out of cache_url.')
    if cache.username is not None or cache.password is not None:
        raise ImproperlyConfigured('Keep cache credentials in separate runtime fields.')
    for optional_key in ('cache_username', 'cache_password', 'cache_ca_cert'):
        if optional_key in values and not isinstance(values[optional_key], str):
            raise ImproperlyConfigured(f'{optional_key} must be a string.')
    if cache.scheme not in {'redis', 'rediss', 'unix'}:
        raise ImproperlyConfigured('cache_url must use redis, rediss, or unix.')
    if cache.scheme == 'unix':
        if not cache.path:
            raise ImproperlyConfigured('A unix cache_url needs a socket path.')
    elif not cache_host:
        raise ImproperlyConfigured('A network cache_url needs a host.')
    elif cache.scheme == 'redis':
        try:
            local = ip_address(cache_host).is_loopback
        except ValueError:
            local = cache_host.lower() == 'localhost'
        if not local:
            raise ImproperlyConfigured('A remote cache_url must use verified TLS.')
    if values.get('cache_ca_cert') and not os.path.isabs(values['cache_ca_cert']):
        raise ImproperlyConfigured('cache_ca_cert must be an absolute path.')
    mail_fields = ('mail_host', 'mail_from_address', 'mail_security', 'mail_port')
    mail_configured = any(field in values for field in mail_fields)
    mail_configured |= 'mail_username' in values or 'mail_password' in values
    if mail_configured:
        for field in ('mail_host', 'mail_from_address', 'mail_security'):
            if not isinstance(values.get(field), str) or not values[field]:
                raise ImproperlyConfigured(f'Mail delivery requires {field}.')
        if values['mail_security'] not in {'starttls', 'tls'}:
            raise ImproperlyConfigured('mail_security must be starttls or tls.')
        port = values.get('mail_port')
        if type(port) is not int or not 1 <= port <= 65535:
            raise ImproperlyConfigured('mail_port must be a valid TCP port.')
        try:
            validate_email(values['mail_from_address'])
        except ValidationError:
            raise ImproperlyConfigured(
                'mail_from_address must be a valid email address.'
            ) from None
        for field in ('mail_username', 'mail_password'):
            if field in values and (
                not isinstance(values[field], str) or not values[field]
            ):
                raise ImproperlyConfigured(f'{field} must be a nonempty string.')
        if bool(values.get('mail_username')) != bool(values.get('mail_password')):
            raise ImproperlyConfigured('Mail authentication needs both username and password.')
    return values
