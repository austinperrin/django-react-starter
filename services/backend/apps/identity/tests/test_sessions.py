"""Verify authenticated browser session limits and revocation."""

from django.contrib.auth import HASH_SESSION_KEY, SESSION_KEY
from django.contrib.auth.models import Group
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.test import Client, override_settings
from django.urls import path
from django.utils import timezone

from apps.identity.middleware.sessions import (
    IDLE_SECONDS,
    OVERALL_SECONDS,
    SESSION_LAST_ACTIVITY_KEY,
    SESSION_STARTED_KEY,
)
from apps.identity.models import Role, RoleAssignment, User
from apps.identity.tests.support import IdentityTestCase as TestCase


TEST_PASSWORD = 'Hg8@wpD9q!Rm2sT4z#Lv6nB1'


def protected_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({'authenticated': False}, status=401)
    return JsonResponse({'authenticated': True})


def csrf_token_view(request):
    return JsonResponse({'csrfToken': get_token(request)})


urlpatterns = [
    path('protected/', protected_view),
    path('csrf-token/', csrf_token_view),
]


@override_settings(ROOT_URLCONF=__name__)
class SessionSecurityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('session@example.test', TEST_PASSWORD)
        self.user.state = User.State.ACTIVE
        self.user.save(update_fields=['state'])
        self.client.force_login(self.user)

    def test_login_marks_session_and_allows_current_account(self):
        session = self.client.session
        self.assertIn(SESSION_KEY, session)
        self.assertIn(SESSION_STARTED_KEY, session)
        self.assertIn(SESSION_LAST_ACTIVITY_KEY, session)
        self.assertEqual(self.client.get('/protected/').status_code, 200)

    def test_idle_limit_expires_session(self):
        session = self.client.session
        session[SESSION_LAST_ACTIVITY_KEY] = timezone.now().timestamp() - IDLE_SECONDS
        session.save()

        self.assertEqual(self.client.get('/protected/').status_code, 401)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_overall_limit_expires_active_session(self):
        session = self.client.session
        session[SESSION_STARTED_KEY] = timezone.now().timestamp() - OVERALL_SECONDS
        session.save()

        self.assertEqual(self.client.get('/protected/').status_code, 401)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_account_wide_revoke_invalidates_concurrent_sessions(self):
        other_client = Client()
        other_client.force_login(self.user)
        self.assertEqual(self.client.get('/protected/').status_code, 200)
        self.assertEqual(other_client.get('/protected/').status_code, 200)

        self.user.revoke_sessions()
        self.assertEqual(self.client.get('/protected/').status_code, 401)
        self.assertEqual(other_client.get('/protected/').status_code, 401)

    def test_suspension_and_role_loss_do_not_restore_old_session(self):
        self.user.state = User.State.SUSPENDED
        self.user.save(update_fields=['state'])
        self.assertEqual(self.client.get('/protected/').status_code, 401)

        self.user.state = User.State.ACTIVE
        self.user.save(update_fields=['state'])
        self.assertEqual(self.client.get('/protected/').status_code, 401)

        self.client.force_login(self.user)
        assignment = self.user.role_assignments.get()
        assignment.enabled = False
        assignment.save(update_fields=['enabled'])
        self.assertEqual(self.client.get('/protected/').status_code, 401)

        assignment.enabled = True
        assignment.save(update_fields=['enabled'])
        self.assertEqual(self.client.get('/protected/').status_code, 401)

    def test_role_reenable_without_intervening_request_cannot_restore_session(self):
        session = self.client.session
        original_hash = session[HASH_SESSION_KEY]
        assignment = self.user.role_assignments.get()
        assignment.enabled = False
        assignment.save(update_fields=['enabled'])
        assignment.enabled = True
        assignment.save(update_fields=['enabled'])

        self.user.refresh_from_db()
        self.assertNotEqual(original_hash, self.user.get_session_auth_hash())
        self.assertEqual(self.client.get('/protected/').status_code, 401)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_new_role_assignment_revokes_existing_session(self):
        role = Role.objects.create(group=Group.objects.create(name='Additional role'))
        RoleAssignment.objects.create(user=self.user, role=role)

        self.assertEqual(self.client.get('/protected/').status_code, 401)

    def test_removed_role_assignment_revokes_existing_session(self):
        self.user.role_assignments.get().delete()

        self.assertEqual(self.client.get('/protected/').status_code, 401)

    def test_post_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post('/protected/').status_code, 403)

        token = client.get('/csrf-token/').json()['csrfToken']
        self.assertEqual(client.post('/protected/', HTTP_X_CSRFTOKEN=token).status_code, 200)
