"""Verify identity events are durable and contain no submitted credentials."""

import json

from allauth.account.models import EmailAddress
from django.contrib.auth.models import Permission
from django.core.cache import caches
from django.test import Client, override_settings

from apps.identity.models import Role, SecurityEvent, User
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'
TEST_MAILERS = {'default': {'BACKEND': 'django.core.mail.backends.locmem.EmailBackend'}}


@override_settings(ROOT_URLCONF='apps.identity.api.urls', MAILERS=TEST_MAILERS)
class SecurityEventTests(TestCase):
    def setUp(self):
        caches['default'].clear()
        self.user = User.objects.create_user('audit@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.save(update_fields=['state'])
        EmailAddress.objects.create(
            user=self.user, email=self.user.email, verified=True, primary=True,
        )
        self.client = Client(enforce_csrf_checks=True)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']

    def post(self, path, data):
        return self.client.post(
            path, data=json.dumps(data), content_type='application/json',
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def test_account_and_grant_changes_record_stable_keys(self):
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ACCOUNT_CREATED, subject_id=self.user.pk,
        ).exists())
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ACCOUNT_ACTIVATED, subject_id=self.user.pk,
        ).exists())
        assignment = self.user.role_assignments.get()
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.GRANT_ASSIGNED,
            subject_id=self.user.pk, role_id=assignment.role_id,
        ).exists())

        assignment.enabled = False
        assignment.save(update_fields=['enabled'])
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.GRANT_CHANGED, subject_id=self.user.pk,
        ).exists())
        assignment.delete()
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.GRANT_REMOVED, subject_id=self.user.pk,
        ).exists())

        role = Role.objects.get(is_default=True)
        permission = Permission.objects.first()
        assert permission is not None
        role.group.permissions.add(permission)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ROLE_PERMISSIONS_CHANGED, role_id=role.pk,
        ).exists())
        before = SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ROLE_PERMISSIONS_CHANGED, role_id=role.pk,
        ).count()
        permission.group_set.clear()
        self.assertGreater(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ROLE_PERMISSIONS_CHANGED, role_id=role.pk,
        ).count(), before)
        self.user.state = User.State.SUSPENDED
        self.user.save(update_fields=['state'])
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.ACCOUNT_SUSPENDED, subject_id=self.user.pk,
        ).exists())

    def test_login_and_recovery_requests_keep_email_and_password_out_of_events(self):
        bad = self.post('/auth/login/', {
            'email': self.user.email, 'password': 'wrong-secret-value',
        })
        self.assertGreaterEqual(bad.status_code, 400)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.AUTH_PASSWORD_FAILED,
        ).exists())

        good = self.post('/auth/login/', {
            'email': self.user.email, 'password': TEST_PASSWORD,
        })
        self.assertEqual(good.status_code, 200, good.content)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.AUTH_PASSWORD, subject_id=self.user.pk,
        ).exists())
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.SESSION_STARTED, subject_id=self.user.pk,
        ).exists())

        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.client.delete('/auth/session/', HTTP_X_CSRFTOKEN=self.csrf)
        self.csrf = self.client.get('/auth/csrf/').json()['csrfToken']
        self.assertEqual(self.post('/auth/password/request/', {
            'email': 'unknown@example.test',
        }).status_code, 200)
        self.assertTrue(SecurityEvent.objects.filter(
            kind=SecurityEvent.Kind.PASSWORD_RESET_REQUESTED,
            subject_id__isnull=True,
        ).exists())

        stored = json.dumps(list(SecurityEvent.objects.values()), default=str)
        self.assertNotIn('audit@example.test', stored)
        self.assertNotIn('unknown@example.test', stored)
        self.assertNotIn(TEST_PASSWORD, stored)
        self.assertNotIn('wrong-secret-value', stored)
