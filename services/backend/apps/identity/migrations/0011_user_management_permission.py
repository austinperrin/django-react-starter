"""Register the permission for delegated ordinary-account management."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('identity', '0010_securityevent'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='user',
            options={'permissions': [('manage_user', 'Can manage ordinary accounts')]},
        ),
    ]
