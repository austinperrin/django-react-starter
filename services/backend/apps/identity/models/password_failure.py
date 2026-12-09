"""Persist the local password authenticator's consecutive failure state."""

import uuid

from django.conf import settings
from django.db import models


class PasswordFailure(models.Model):
    """Keep a bounded failure count independent of rolling request limits."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='password_failure',
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    generation = models.UUIDField(default=uuid.uuid4, editable=False)
    disabled_at = models.DateTimeField(blank=True, null=True)
