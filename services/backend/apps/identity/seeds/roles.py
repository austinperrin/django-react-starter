"""Provision the optional example roles and a default for new accounts."""

from django.contrib.auth.models import Group
from django.db import transaction

from apps.identity.models import Role


@transaction.atomic
def seed_roles():
    """Add missing examples without changing existing roles or their permissions."""
    has_default = Role.objects.filter(is_default=True).exists()
    for name in ('Viewer', 'Contributor', 'Manager', 'System Administrator'):
        group, _ = Group.objects.get_or_create(name=name)
        role, created = Role.objects.get_or_create(
            group=group, defaults={'is_default': name == 'Viewer' and not has_default}
        )
        if name == 'Viewer' and not has_default and not created:
            role.is_default = True
            role.save(update_fields=['is_default'])
