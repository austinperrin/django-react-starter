"""Define the project-owned user and its email-based account manager."""

from __future__ import annotations

import uuid
from typing import Any

from asgiref.sync import sync_to_async

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.conf import settings
from django.db import models, transaction
from django.db.models import Value
from django.db.models.functions import Lower
from django.utils.crypto import salted_hmac


class UserManager(BaseUserManager['User']):
    """Create users and resolve email sign-in without bypassing verification."""

    def get_by_natural_key(self, email: str | None) -> User:
        """Look up a local login address without regard to letter case."""
        if not email or not email.strip():
            raise self.model.DoesNotExist

        return self.alias(email_key=Lower('email')).get(
            email_key=Lower(Value(email.strip())),
        )

    def _create_account(
        self,
        email: str,
        password: str | None,
        *,
        is_superuser: bool,
        **extra_fields: Any,
    ) -> User:
        if not email or not email.strip():
            raise ValueError('A local account requires an email address.')

        if 'state' in extra_fields or 'email_verified_at' in extra_fields:
            raise ValueError('Account verification state cannot be set on creation.')
        if extra_fields.get('claimable') and (password is not None or is_superuser):
            raise ValueError('Only an unprivileged account without a password can be claimable.')

        extra_fields['is_superuser'] = is_superuser
        extra_fields['state'] = self.model.State.PENDING_VERIFICATION
        extra_fields['email_verified_at'] = None

        if not extra_fields.get('username'):
            extra_fields['username'] = None

        account = self.model(email=email.strip(), **extra_fields)
        account.set_password(password)
        from .role import Role
        from .role_assignment import RoleAssignment

        with transaction.atomic(using=self._db):
            account.save(using=self._db)
            default_role = Role.objects.using(self._db).get(is_default=True)
            RoleAssignment.objects.using(self._db).create(
                user=account, role=default_role, enabled=True
            )

        return account

    def create_user(self, email: str, password: str | None = None, **extra_fields: Any) -> User:
        """Create an unprivileged account pending email verification."""
        if extra_fields.pop('is_superuser', False):
            raise ValueError('Use create_superuser for a privileged account.')

        return self._create_account(email, password, is_superuser=False, **extra_fields)

    def create_superuser(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> User:
        """Create a privileged account that still needs email verification."""
        if extra_fields.pop('is_superuser', True) is False:
            raise ValueError('A system administrator must be a superuser.')

        return self._create_account(email, password, is_superuser=True, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Stable account identity independent of email and future providers."""

    # Account states
    class State(models.TextChoices):
        PENDING_VERIFICATION = 'pending_verification', 'Pending verification'
        ACTIVE = 'active', 'Active'
        SELF_DEACTIVATED = 'self_deactivated', 'Self-deactivated'
        SUSPENDED = 'suspended', 'Suspended'

    # Primary identity fields
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(blank=True, null=True, unique=True)
    username = models.CharField(max_length=150, blank=True, null=True, unique=True)

    # Account status and verification
    state = models.CharField(
        max_length=24,
        choices=State.choices,
        default=State.PENDING_VERIFICATION,
    )
    email_verified_at = models.DateTimeField(blank=True, null=True)
    claimable = models.BooleanField(default=False)

    # Account lifecycle
    date_joined = models.DateTimeField(auto_now_add=True)
    session_version = models.UUIDField(default=uuid.uuid4, editable=False)

    # Manager
    objects = UserManager()

    # Authentication configuration
    USERNAME_FIELD = 'email'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        permissions = [
            ('manage_user', 'Can manage ordinary accounts'),
        ]
        constraints = [
            models.UniqueConstraint(
                Lower('email'),
                condition=models.Q(email__isnull=False),
                name='identity_user_email_lower_unique',
            ),
            models.CheckConstraint(
                condition=models.Q(state__in=[
                    'pending_verification',
                    'active',
                    'self_deactivated',
                    'suspended',
                ]),
                name='identity_user_valid_state',
            ),
        ]

    @property
    def is_active(self) -> bool:  # type: ignore[override]
        """Permit authentication only for active accounts."""
        return (
            self.state == self.State.ACTIVE
            and self.pk is not None
            and self.role_assignments.filter(enabled=True).exists()
        )

    async def ais_active(self) -> bool:
        """Check current account state and enabled role grants for async auth."""
        return (
            self.state == self.State.ACTIVE
            and self.pk is not None
            and await self.role_assignments.filter(enabled=True).aexists()
        )

    async def ahas_perm(self, perm, obj=None):
        """Evaluate live grants safely from an async request."""
        return await sync_to_async(self.has_perm)(perm, obj=obj)

    async def ahas_module_perms(self, app_label):
        """Evaluate live module grants safely from an async request."""
        return await sync_to_async(self.has_module_perms)(app_label)

    def _get_session_auth_hash(self, secret=None):
        """Bind Django sessions to both the password and revocation version."""
        return salted_hmac(
            'apps.identity.User.session_auth_hash',
            f'{self.password}:{self.session_version}',
            secret=secret or settings.SECRET_KEY,
            algorithm='sha256',
        ).hexdigest()

    def revoke_sessions(self) -> None:
        """Invalidate every existing session for this account."""
        self.session_version = uuid.uuid4()
        self.save(update_fields=['session_version'])

    def save(self, *args, **kwargs):
        """Invalidate sessions and claim links when account authority changes."""
        update_fields = kwargs.get('update_fields')
        should_check_eligibility = not self._state.adding and (
            update_fields is None or bool(
                {'state', 'claimable', 'is_superuser'} & set(update_fields)
            )
        )
        if should_check_eligibility:
            database = kwargs.get('using') or self._state.db
            previous = type(self).objects.using(database).filter(pk=self.pk).values(
                'state', 'claimable', 'is_superuser'
            ).first()
            if previous is not None and (
                previous['state'] != self.state or previous['claimable'] != self.claimable
                or previous['is_superuser'] != self.is_superuser
            ):
                self.session_version = uuid.uuid4()
                if update_fields is not None:
                    kwargs['update_fields'] = set(update_fields) | {'session_version'}
        super().save(*args, **kwargs)

    def clean(self) -> None:
        """Normalize optional identifiers while preserving email case."""
        super().clean()
        self.email = self.email.strip() if self.email else None
        self.username = self.username.strip() if self.username else None
