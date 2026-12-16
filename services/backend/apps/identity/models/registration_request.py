"""Store one-time registration requests without storing bearer tokens."""

from django.db import models


class RegistrationRequest(models.Model):
    token_hash = models.CharField(max_length=64, unique=True)
    email = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)
