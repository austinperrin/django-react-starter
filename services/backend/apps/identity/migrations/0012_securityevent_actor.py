"""Keep the management actor's stable key with security events."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('identity', '0011_user_management_permission'),
    ]

    operations = [
        migrations.AddField(
            model_name='securityevent',
            name='actor_id',
            field=models.UUIDField(blank=True, editable=False, null=True),
        ),
    ]
