# Consolidated identity baseline.

import django.db.models.deletion
import django.db.models.functions.text
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):


    dependencies = [
        ('identity', '0004_mfa_protection'),
    ]

    operations = [
        migrations.CreateModel(
            name='SecurityEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('account_created', 'Account Created'), ('account_activated', 'Account Activated'), ('account_pending', 'Account Pending'), ('account_deactivated', 'Account Deactivated'), ('account_suspended', 'Account Suspended'), ('auth_password', 'Auth Password'), ('auth_password_failed', 'Auth Password Failed'), ('auth_totp', 'Auth Totp'), ('auth_webauthn', 'Auth Webauthn'), ('auth_recovery', 'Auth Recovery'), ('auth_factor_failed', 'Auth Factor Failed'), ('session_started', 'Session Started'), ('password_reset', 'Password Reset'), ('password_reset_requested', 'Password Reset Requested'), ('password_changed', 'Password Changed'), ('claim_requested', 'Claim Requested'), ('claim_completed', 'Claim Completed'), ('operator_recovery', 'Operator Recovery'), ('recovery_code_failed', 'Recovery Code Failed'), ('recovery_codes_replaced', 'Recovery Codes Replaced'), ('factor_added', 'Factor Added'), ('factor_removed', 'Factor Removed'), ('grant_assigned', 'Grant Assigned'), ('grant_changed', 'Grant Changed'), ('grant_removed', 'Grant Removed'), ('role_permissions_changed', 'Role Permissions Changed'), ('role_created', 'Role Created'), ('role_changed', 'Role Changed'), ('role_removed', 'Role Removed')], editable=False, max_length=40)),
                ('subject_id', models.UUIDField(blank=True, editable=False, null=True)),
                ('role_id', models.BigIntegerField(blank=True, editable=False, null=True)),
                ('occurred_at', models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ('actor_id', models.UUIDField(blank=True, editable=False, null=True)),
            ],
            options={
                'indexes': [models.Index(fields=['subject_id', '-occurred_at'], name='identity_se_subject_559b7d_idx')],
            },
        ),
    ]
