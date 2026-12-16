"""Seed permission-free example roles for the initial account policy."""

from django.db import migrations


EXAMPLE_ROLES = ('Viewer', 'Contributor', 'Manager', 'System Administrator')


def seed_roles(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Role = apps.get_model('identity', 'Role')
    database = schema_editor.connection.alias

    for position, name in enumerate(EXAMPLE_ROLES):
        group, _ = Group.objects.using(database).get_or_create(name=name)
        Role.objects.using(database).get_or_create(
            group=group,
            defaults={'is_default': position == 0, 'requires_mfa': False},
        )


class Migration(migrations.Migration):
    dependencies = [
        ('identity', '0002_role_roleassignment_role_identity_one_default_role_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_roles, migrations.RunPython.noop),
    ]
