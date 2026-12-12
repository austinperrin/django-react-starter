"""Track consumed session-bound confirmations for sensitive operations."""

from django.db import models


class UsedAuthenticationProof(models.Model):
    digest = models.CharField(max_length=64, primary_key=True)
    expires_at = models.DateTimeField()
