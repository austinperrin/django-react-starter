# ======================================================================
# BACKEND SETTINGS
# Django configuration for the backend service, including application
# wiring, security, database access, and runtime settings.
# ======================================================================

import os
from ipaddress import ip_address
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .runtime_secrets import load_backend_secrets

# ======================================================================
# PATHS
# ======================================================================

BASE_DIR = Path(__file__).resolve().parent.parent
runtime_secrets = load_backend_secrets()


# ======================================================================
# SECURITY AND HOSTS
# ======================================================================

SECRET_KEY = runtime_secrets['django_secret_key']

DEBUG = os.environ.get('BACKEND_DEBUG') == '1'

ALLOWED_HOSTS: list[str] = []

proxy_addresses = os.environ.get('BACKEND_TRUSTED_PROXY_IPS', '')
try:
    TRUSTED_PROXY_IPS = frozenset(
        ip_address(address.strip()) for address in proxy_addresses.split(',')
    ) if proxy_addresses else frozenset()
except ValueError:
    raise ImproperlyConfigured(
        'BACKEND_TRUSTED_PROXY_IPS must contain only IP addresses.'
    ) from None


# ======================================================================
# APPLICATIONS
# ======================================================================

INSTALLED_APPS = [
    # DJANGO APPLICATIONS
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # THIRD-PARTY APPLICATIONS
    'rest_framework',
    'allauth',
    'allauth.account',
    'allauth.headless',
    'allauth.mfa',

    # PROJECT APPLICATIONS
    'apps.identity.apps.IdentityConfig',
    'apps.system.apps.SystemConfig',
]

# ======================================================================
# MIDDLEWARE
# ======================================================================

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'apps.identity.middleware.readiness.IdentityReadinessMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'apps.identity.middleware.sessions.SessionLimitMiddleware',
    'apps.identity.middleware.mfa_enrollment.MFAEnrollmentMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'allauth.account.middleware.AccountMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# ======================================================================
# ROUTING AND TEMPLATES
# ======================================================================

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# ======================================================================
# DATABASE
# ======================================================================

postgres_host = os.environ.get('POSTGRES_HOST', '127.0.0.1')
try:
    postgres_is_local = ip_address(postgres_host).is_loopback
except ValueError:
    postgres_is_local = (
        not postgres_host
        or postgres_host.lower() == 'localhost'
        or postgres_host.startswith('/')
    )

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': runtime_secrets['postgres_db'],
        'USER': runtime_secrets['postgres_user'],
        'PASSWORD': runtime_secrets['postgres_password'],
        'HOST': postgres_host,
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
        'OPTIONS': {} if postgres_is_local else {'sslmode': 'verify-full'},
    }
}


# ======================================================================
# SHARED CACHE
# Rate-limit state is shared across backend workers through a dedicated
# Valkey or Redis-compatible endpoint; the connection is supplied at runtime.
# ======================================================================

cache_options = {}
if runtime_secrets.get('cache_username'):
    cache_options['username'] = runtime_secrets['cache_username']
if runtime_secrets.get('cache_password'):
    cache_options['password'] = runtime_secrets['cache_password']
if runtime_secrets['cache_url'].startswith('rediss://'):
    cache_options['ssl_cert_reqs'] = 'required'
    cache_options['ssl_check_hostname'] = True
    if runtime_secrets.get('cache_ca_cert'):
        cache_options['ssl_ca_certs'] = runtime_secrets['cache_ca_cert']

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': runtime_secrets['cache_url'],
        'OPTIONS': cache_options,
        'KEY_PREFIX': 'backend-auth',
    },
}


# ======================================================================
# AUTHENTICATION AND PASSWORD VALIDATION
# ======================================================================

AUTH_USER_MODEL = 'identity.User'
AUTHENTICATION_BACKENDS = ['apps.identity.backends.RoleBackend']

ACCOUNT_ADAPTER = 'apps.identity.adapters.AccountAdapter'
ACCOUNT_LOGIN_METHODS = {'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*', 'password2*']
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_EMAIL_VERIFICATION = 'mandatory'
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_EMAIL_VERIFICATION_SUPPORTS_RESEND = True
ACCOUNT_PREVENT_ENUMERATION = True
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
ACCOUNT_REAUTHENTICATION_METHODS = {'password', 'mfa'}
ACCOUNT_REAUTHENTICATION_TIMEOUT = 5 * 60
IDENTITY_GRANT_AUTHENTICATION_TIMEOUT = 60 * 60
ACCOUNT_RATE_LIMITS = {
    'registration_request': '20/h/ip,3/h/key',
    'registration_complete': '20/m/ip',
    'claim_request': '10/h/ip,3/h/key',
    'claim_check': '40/m/ip',
    'claim_complete': '20/m/ip',
    'recovery_codes_replace': '5/h/user',
    'email_change_request': '5/h/user',
    'email_change_complete': '20/m/user',
    'reactivation_request': '10/h/ip,3/h/key',
    'reactivation_complete': '20/m/ip',
}
HEADLESS_ONLY = True
HEADLESS_ADAPTER = 'apps.identity.headless.HeadlessAdapter'
HEADLESS_CLIENTS = ('browser',)
# Vite and Django use separate ports locally; deployed routing is same-origin.
FRONTEND_ORIGIN = 'http://localhost:5173' if DEBUG else ''
HEADLESS_FRONTEND_URLS = {
    'account_reset_password': f'{FRONTEND_ORIGIN}/account/password/reset',
    'account_reset_password_from_key': f'{FRONTEND_ORIGIN}/account/password/reset/key/{{key}}',
    'account_signup': f'{FRONTEND_ORIGIN}/account/signup',
}
MFA_ADAPTER = 'apps.identity.mfa_adapter.MFAAdapter'
MFA_SUPPORTED_TYPES = ['totp', 'webauthn']
MFA_WEBAUTHN_USER_VERIFICATION = 'required'
MFA_PASSKEY_LOGIN_ENABLED = False
MFA_PASSKEY_SIGNUP_ENABLED = False
MFA_TRUST_ENABLED = False
IDENTITY_SUPERUSER_MFA_REQUIRED = True

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.ScryptPasswordHasher',
]

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 15},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
    {
        'NAME': 'apps.identity.password_policy.PwnedPasswordValidator',
    },
]


# ======================================================================
# SESSIONS AND CSRF
# ======================================================================

SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_AGE = 15 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_USE_SESSIONS = True
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = not DEBUG
if DEBUG:
    CSRF_TRUSTED_ORIGINS = [
        'http://127.0.0.1:5173',
        'http://localhost:5173',
    ]


# ======================================================================
# DJANGO REST FRAMEWORK
# ======================================================================


# ======================================================================
# INTERNATIONALIZATION
# ======================================================================

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# ======================================================================
# STATIC AND MEDIA FILES
# ======================================================================

STATIC_URL = 'static/'


# ======================================================================
# EMAIL DELIVERY
# ======================================================================

if runtime_secrets.get('mail_host'):
    DEFAULT_FROM_EMAIL = runtime_secrets['mail_from_address']
    MAILERS = {
        'default': {
            'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
            'OPTIONS': {
                'host': runtime_secrets['mail_host'],
                'port': runtime_secrets['mail_port'],
                'username': runtime_secrets.get('mail_username'),
                'password': runtime_secrets.get('mail_password'),
                'use_tls': runtime_secrets['mail_security'] == 'starttls',
                'use_ssl': runtime_secrets['mail_security'] == 'tls',
                'timeout': 10,
            },
        },
    }
elif DEBUG:
    MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.console.EmailBackend'}}
else:
    raise ImproperlyConfigured('Production mail delivery requires runtime SMTP settings.')


# ======================================================================
# LOGGING
# ======================================================================
