"""Store only digests of single-use MFA recovery codes."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class RecoveryCode(models.Model):
    """Bind one high-entropy recovery code to one account and one use."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='recovery_codes',
    )
    digest = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    used_at = models.DateTimeField(blank=True, null=True)
