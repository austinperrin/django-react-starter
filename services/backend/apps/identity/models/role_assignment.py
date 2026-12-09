"""Record the explicit roles assigned to each account."""

from django.conf import settings
from django.db import models

from .role import Role


class RoleAssignment(models.Model):
    """An enabled assignment grants its role's Django group permissions."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='role_assignments',
    )
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name='assignments')
    enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'role'],
                name='identity_unique_role_assignment',
            ),
        ]
