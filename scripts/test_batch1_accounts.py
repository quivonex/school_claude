"""
Batch 1 - core authentication.

Checks the single AbstractUser table, the proxy models and the unified
/auth/ endpoints (login, refresh, logout, me, change-password).
"""
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from school_profile.models import AdminProfile
from superuser.models import SuperAdmin

from .helpers import BaseAPITestCase, make_admin, make_school, make_superadmin, make_teacher


class SingleUserTableTests(BaseAPITestCase):

    def test_auth_user_model_is_accounts_user(self):
        self.assertEqual(settings.AUTH_USER_MODEL, 'accounts.User')
        self.assertIs(get_user_model(), User)

    def test_only_one_table_stores_passwords(self):
        """No profile table keeps its own username/password any more."""
        offenders = []
        for model in apps.get_models():
            if model._meta.proxy or model is User:
                continue
            names = {f.name for f in model._meta.get_fields()}
            if 'password' in names:
                offenders.append(model._meta.label)
        self.assertEqual(offenders, [], f'Models still storing passwords: {offenders}')

    def test_superadmin_and_admin_are_proxies_of_user(self):
        self.assertTrue(SuperAdmin._meta.proxy)
        self.assertTrue(AdminProfile._meta.proxy)
        self.assertIs(SuperAdmin._meta.concrete_model, User)
        self.assertIs(AdminProfile._meta.concrete_model, User)

    def test_proxy_managers_filter_by_role(self):
        school = make_school()
        sa = make_superadmin()
        admin = make_admin(school)
        teacher = make_teacher(school)

        self.assertEqual(sa.role, User.Role.SUPERADMIN)
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertEqual(list(SuperAdmin.objects.values_list('pk', flat=True)), [sa.pk])
        self.assertEqual(list(AdminProfile.objects.values_list('pk', flat=True)), [admin.pk])
        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(teacher.user.role, User.Role.TEACHER)

    def test_create_superuser_command_creates_superadmin(self):
        user = User.objects.create_superuser('boss', 'boss@example.com', 'Boss@12345')
        self.assertEqual(user.role, User.Role.SUPERADMIN)
        self.assertTrue(user.is_superuser and user.is_staff)
        self.assertTrue(SuperAdmin.objects.filter(pk=user.pk).exists())

    def test_blank_email_is_stored_as_null_so_many_users_can_skip_email(self):
        u1 = User.objects.create_user('a1', '', 'x', role=User.Role.STUDENT)
        u2 = User.objects.create_user('a2', None, 'x', role=User.Role.STUDENT)
        self.assertIsNone(u1.email)
        self.assertIsNone(u2.email)

    def test_passwords_are_hashed(self):
        sa = make_superadmin(password='Plain@123')
        self.assertNotEqual(sa.password, 'Plain@123')
        self.assertTrue(sa.check_password('Plain@123'))


class UnifiedLoginTests(BaseAPITestCase):
    url = '/auth/login/'

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='admin1', password='Admin@12345')

    def test_login_success_returns_tokens_and_user(self):
        res = self.client.post(self.url, {'username': 'admin1', 'password': 'Admin@12345', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        data = res.data['data']
        self.assertIn('access_token', data)
        self.assertIn('refresh_token', data)
        self.assertEqual(data['user']['role'], 'ADMIN')
        self.assertEqual(data['user']['school'], self.school.id)
        self.assertNoPassword(res.data)

    def test_access_token_carries_role_claims(self):
        res = self.client.post(self.url, {'username': 'admin1', 'password': 'Admin@12345', 'role': 'ADMIN'}, format='json')
        token = AccessToken(res.data['data']['access_token'])
        self.assertEqual(token['user_id'], self.admin.pk)
        self.assertEqual(token['role'], 'ADMIN')
        self.assertEqual(token['school_id'], self.school.id)
        self.assertEqual(token['username'], 'admin1')

    def test_login_is_case_insensitive_on_username(self):
        res = self.client.post(self.url, {'username': 'ADMIN1', 'password': 'Admin@12345', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_wrong_password(self):
        res = self.client.post(self.url, {'username': 'admin1', 'password': 'nope', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_unknown_user(self):
        res = self.client.post(self.url, {'username': 'ghost', 'password': 'x', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_missing_fields(self):
        res = self.client.post(self.url, {'username': 'admin1'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_role_filter(self):
        res = self.client.post(self.url, {'username': 'admin1', 'password': 'Admin@12345', 'role': 'TEACHER'}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_missing_role_is_rejected(self):
        res = self.client.post(self.url, {'username': 'admin1', 'password': 'Admin@12345'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_inactive_user_cannot_login(self):
        self.admin.is_active = False
        self.admin.save()
        res = self.client.post(self.url, {'username': 'admin1', 'password': 'Admin@12345', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_login_ignores_a_stale_authorization_header(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer not-a-real-token')
        res = self.client.post(self.url, {'username': 'admin1', 'password': 'Admin@12345', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)


class TokenLifecycleTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.teacher = make_teacher(self.school, username='t1', password='Teach@12345')
        res = self.client.post('/auth/login/', {'username': 't1', 'password': 'Teach@12345', 'role': 'TEACHER'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.access = res.data['data']['access_token']
        self.refresh = res.data['data']['refresh_token']

    def test_me_requires_token(self):
        res = self.client.get('/auth/me/')
        self.assertEqual(res.status_code, 401)

    def test_me_returns_current_user_and_profile_id(self):
        self.auth(self.access)
        res = self.client.get('/auth/me/')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['username'], 't1')
        self.assertEqual(res.data['data']['role'], 'TEACHER')
        self.assertEqual(res.data['data']['profile_id'], self.teacher.id)

    def test_invalid_token_is_rejected(self):
        self.auth('garbage')
        res = self.client.get('/auth/me/')
        self.assertEqual(res.status_code, 401)

    def test_refresh_returns_new_access_and_rotates(self):
        res = self.client.post('/auth/token/refresh/', {'refresh_token': self.refresh}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        new_access = res.data['data']['access_token']
        new_refresh = res.data['data']['refresh_token']
        self.assertNotEqual(new_refresh, self.refresh)
        self.assertEqual(AccessToken(new_access)['role'], 'TEACHER')

        # The old refresh token was blacklisted by rotation.
        res = self.client.post('/auth/token/refresh/', {'refresh_token': self.refresh}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_refresh_accepts_simplejwt_style_key(self):
        res = self.client.post('/auth/token/refresh/', {'refresh': self.refresh}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_refresh_missing_token(self):
        res = self.client.post('/auth/token/refresh/', {}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_logout_blacklists_refresh_token(self):
        self.auth(self.access)
        res = self.client.post('/auth/logout/', {'refresh_token': self.refresh}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

        self.unauth()
        res = self.client.post('/auth/token/refresh/', {'refresh_token': self.refresh}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_cannot_logout_someone_elses_refresh_token(self):
        other = make_teacher(self.school, username='t2', password='Teach@12345')
        res = self.client.post('/auth/login/', {'username': 't2', 'password': 'Teach@12345', 'role': 'TEACHER'}, format='json')
        other_refresh = res.data['data']['refresh_token']
        self.auth(self.access)  # logged in as t1
        res = self.client.post('/auth/logout/', {'refresh_token': other_refresh}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIsNotNone(other.pk)

    def test_logout_requires_authentication(self):
        res = self.client.post('/auth/logout/', {'refresh_token': self.refresh}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_change_password(self):
        self.auth(self.access)
        res = self.client.post('/auth/change-password/',
                               {'old_password': 'wrong', 'new_password': 'N3w-Strong-Pass!'}, format='json')
        self.assertEqual(res.status_code, 400)

        res = self.client.post('/auth/change-password/',
                               {'old_password': 'Teach@12345', 'new_password': '123'}, format='json')
        self.assertEqual(res.status_code, 400)  # rejected by AUTH_PASSWORD_VALIDATORS

        res = self.client.post('/auth/change-password/',
                               {'old_password': 'Teach@12345', 'new_password': 'N3w-Strong-Pass!'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

        self.unauth()
        res = self.client.post('/auth/login/', {'username': 't1', 'password': 'N3w-Strong-Pass!', 'role': 'TEACHER'}, format='json')
        self.assertEqual(res.status_code, 200)
        res = self.client.post('/auth/login/', {'username': 't1', 'password': 'Teach@12345', 'role': 'TEACHER'}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_disabled_user_token_stops_working(self):
        user = self.teacher.user
        user.is_active = False
        user.save()
        self.auth(self.access)
        res = self.client.get('/auth/me/')
        self.assertEqual(res.status_code, 401)


class DjangoAdminSiteTests(BaseAPITestCase):
    """The Django admin still works with the custom user model."""

    def test_user_admin_pages_load(self):
        boss = User.objects.create_superuser('boss2', 'boss2@example.com', 'Boss@12345')
        self.client.force_login(boss)
        self.assertEqual(self.client.get('/admin/accounts/user/').status_code, 200)
        self.assertEqual(self.client.get('/admin/accounts/user/add/').status_code, 200)
        self.assertEqual(self.client.get(f'/admin/accounts/user/{boss.pk}/change/').status_code, 200)
