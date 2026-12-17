# Consolidated identity baseline.

import django.db.models.deletion
import django.db.models.functions.text
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):


    dependencies = [
        ('identity', '0003_authentication_protection'),
        ('mfa', '0003_authenticator_type_uniq'),
    ]

    operations = [
        migrations.CreateModel(
            name='FactorFailure',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('attempts', models.PositiveSmallIntegerField(default=0)),
                ('generation', models.UUIDField(default=uuid.uuid4, editable=False)),
                ('disabled_at', models.DateTimeField(blank=True, null=True)),
                ('authenticator', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='identity_failure', to='mfa.authenticator')),
            ],
        ),
    ]
