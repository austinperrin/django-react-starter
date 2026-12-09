"""Keep role policy alongside Django's built-in permission groups."""

from django.contrib.auth.models import Group
from django.db import models


class Role(models.Model):
    """Attach access policy to a Django group without copying permissions."""

    group = models.OneToOneField(Group, on_delete=models.CASCADE, related_name='identity_role')
    is_default = models.BooleanField(default=False)
    requires_mfa = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['is_default'],
                condition=models.Q(is_default=True),
                name='identity_one_default_role',
            ),
        ]

    def __str__(self) -> str:
        return self.group.name
