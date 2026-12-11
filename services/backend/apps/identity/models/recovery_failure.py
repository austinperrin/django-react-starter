"""Persist failed attempts against an account's recovery-code set."""

from django.conf import settings
from django.db import models


class RecoveryFailure(models.Model):
    """Keep the recovery-code failure ceiling across workers and windows."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='recovery_failure',
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    disabled_at = models.DateTimeField(blank=True, null=True)
