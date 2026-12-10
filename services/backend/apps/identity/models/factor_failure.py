"""Persist consecutive failed attempts against an enrolled MFA factor."""

import uuid

from allauth.mfa.models import Authenticator
from django.db import models


class FactorFailure(models.Model):
    """Keep one factor's failure ceiling across workers and time windows."""

    authenticator = models.OneToOneField(
        Authenticator,
        on_delete=models.CASCADE,
        related_name='identity_failure',
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    generation = models.UUIDField(default=uuid.uuid4, editable=False)
    disabled_at = models.DateTimeField(blank=True, null=True)
