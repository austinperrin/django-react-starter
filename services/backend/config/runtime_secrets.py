"""Load and validate private backend settings delivered at runtime."""

import json
import os
from pathlib import Path
import stat

from django.core.exceptions import ImproperlyConfigured


REQUIRED_KEYS = (
    'django_secret_key',
    'postgres_db',
    'postgres_user',
    'postgres_password',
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
    return values
