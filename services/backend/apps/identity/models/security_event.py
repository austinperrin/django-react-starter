"""Keep a limited, credential-free record of identity security actions."""

from django.db import models
from django.utils import timezone


class SecurityEvent(models.Model):
    """Record only an approved event name and stable account or role keys."""

    class Kind(models.TextChoices):
        ACCOUNT_CREATED = 'account_created'
        ACCOUNT_ACTIVATED = 'account_activated'
        ACCOUNT_PENDING = 'account_pending'
        ACCOUNT_DEACTIVATED = 'account_deactivated'
        ACCOUNT_SUSPENDED = 'account_suspended'
        AUTH_PASSWORD = 'auth_password'
        AUTH_PASSWORD_FAILED = 'auth_password_failed'
        AUTH_TOTP = 'auth_totp'
        AUTH_WEBAUTHN = 'auth_webauthn'
        AUTH_RECOVERY = 'auth_recovery'
        AUTH_FACTOR_FAILED = 'auth_factor_failed'
        SESSION_STARTED = 'session_started'
        PASSWORD_RESET = 'password_reset'
        PASSWORD_RESET_REQUESTED = 'password_reset_requested'
        PASSWORD_CHANGED = 'password_changed'
        CLAIM_REQUESTED = 'claim_requested'
        CLAIM_COMPLETED = 'claim_completed'
        OPERATOR_RECOVERY = 'operator_recovery'
        RECOVERY_CODE_FAILED = 'recovery_code_failed'
        RECOVERY_CODES_REPLACED = 'recovery_codes_replaced'
        FACTOR_ADDED = 'factor_added'
        FACTOR_REMOVED = 'factor_removed'
        GRANT_ASSIGNED = 'grant_assigned'
        GRANT_CHANGED = 'grant_changed'
        GRANT_REMOVED = 'grant_removed'
        ROLE_PERMISSIONS_CHANGED = 'role_permissions_changed'
        ROLE_CREATED = 'role_created'
        ROLE_CHANGED = 'role_changed'
        ROLE_REMOVED = 'role_removed'

    kind = models.CharField(max_length=40, choices=Kind.choices, editable=False)
    subject_id = models.UUIDField(blank=True, null=True, editable=False)
    actor_id = models.UUIDField(blank=True, null=True, editable=False)
    role_id = models.BigIntegerField(blank=True, null=True, editable=False)
    occurred_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        indexes = [models.Index(fields=['subject_id', '-occurred_at'])]
