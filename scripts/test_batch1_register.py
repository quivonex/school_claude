"""
Batch 1 - POST /auth/register/

  empty database -> first SUPERADMIN can register without a token
  SUPERADMIN     -> any role
  ADMIN          -> teacher/student/staff/driver of own school (by profile_id)
  everyone else  -> 403
"""
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from school_class_teacher.models import teacherProfile

from .helpers import BaseAPITestCase, make_admin, make_school, make_superadmin, make_teacher

URL = '/auth/register/'


def login(client, username, password):
    res = client.post('/auth/login/', {'username': username, 'password': password}, format='json')
    assert res.status_code == 200, res.data
    return res.data['data']['access_token']


def bare_teacher(school, **extra):
    """A teacher profile that has no login yet."""
    return teacherProfile.objects.create(school=school, first_name='No', last_name='Login',
                                         date_of_birth='1990-01-01', **extra)


class BootstrapTests(BaseAPITestCase):

    def test_first_superadmin_without_token(self):
        res = self.client.post(URL, {'username': 'owner', 'password': 'Owner@12345', 'role': 'SUPERADMIN',
                                     'email': 'owner@example.com', 'full_name': 'Owner'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['user']['role'], 'SUPERADMIN')
        self.assertEqual(AccessToken(res.data['data']['access_token'])['role'], 'SUPERADMIN')
        self.assertNoPassword(res.data)
        user = User.objects.get(username='owner')
        self.assertTrue(user.check_password('Owner@12345'))
        self.assertTrue(user.is_staff)

        # Once a user exists, registering needs a token.
        res = self.client.post(URL, {'username': 'second', 'password': 'Second@12345', 'role': 'SUPERADMIN'},
                               format='json')
        self.assertEqual(res.status_code, 401)

    def test_first_account_must_be_superadmin(self):
        res = self.client.post(URL, {'username': 'a', 'password': 'Admin@12345', 'role': 'ADMIN'}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertFalse(User.objects.exists())


class SuperAdminRegisterTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        make_superadmin(username='root', password='Root@12345')
        self.auth(login(self.client, 'root', 'Root@12345'))

    def test_register_school_admin_then_login(self):
        res = self.client.post(URL, {'username': 'admin7', 'password': 'Admin@12345', 'role': 'ADMIN',
                                     'school': self.school.id, 'first_name': 'A', 'last_name': 'B',
                                     'email': 'admin7@example.com'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNotIn('access_token', res.data['data'])  # tokens only for the bootstrap account

        self.unauth()
        res = self.client.post('/school/adm_login/', {'username': 'admin7', 'password': 'Admin@12345'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data'][0]['school_id'], self.school.id)

    def test_admin_requires_school(self):
        res = self.client.post(URL, {'username': 'admin8', 'password': 'Admin@12345', 'role': 'ADMIN'},
                               format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('school', res.data['error'])

    def test_duplicate_username_case_insensitive(self):
        res = self.client.post(URL, {'username': 'ROOT', 'password': 'Root@12345', 'role': 'SUPERADMIN'},
                               format='json')
        self.assertEqual(res.status_code, 400)

    def test_profile_role_requires_profile_id(self):
        res = self.client.post(URL, {'username': 't9', 'password': 'Teach@12345', 'role': 'TEACHER'},
                               format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('profile_id', res.data['error'])

    def test_unknown_role(self):
        res = self.client.post(URL, {'username': 'x', 'password': 'Xx@123456', 'role': 'PARENT'}, format='json')
        self.assertEqual(res.status_code, 400)


class SchoolAdminRegisterTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.other_school = make_school()
        make_admin(self.school, username='adm', password='Admin@12345')
        self.auth(login(self.client, 'adm', 'Admin@12345'))

    def test_register_login_for_existing_teacher_profile(self):
        teacher = bare_teacher(self.school)
        res = self.client.post(URL, {'username': 'nologin', 'password': 'Teach@12345', 'role': 'TEACHER',
                                     'profile_id': teacher.id}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['user']['profile_id'], teacher.id)
        teacher.refresh_from_db()
        self.assertEqual(teacher.user.school_id, self.school.id)

        self.unauth()
        res = self.client.post('/teacher_profile/teacher_login/',
                               {'username': 'nologin', 'password': 'Teach@12345'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_cannot_register_for_another_school(self):
        teacher = bare_teacher(self.other_school)
        res = self.client.post(URL, {'username': 'x1', 'password': 'Teach@12345', 'role': 'TEACHER',
                                     'profile_id': teacher.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_cannot_register_admins(self):
        res = self.client.post(URL, {'username': 'x2', 'password': 'Admin@12345', 'role': 'ADMIN',
                                     'school': self.school.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_profile_that_already_has_login(self):
        teacher = make_teacher(self.school, username='hasone')
        res = self.client.post(URL, {'username': 'x3', 'password': 'Teach@12345', 'role': 'TEACHER',
                                     'profile_id': teacher.id}, format='json')
        self.assertEqual(res.status_code, 400)


class OtherRolesCannotRegisterTests(BaseAPITestCase):

    def test_teacher_gets_403(self):
        school = make_school()
        make_teacher(school, username='tch', password='Teach@12345')
        self.auth(login(self.client, 'tch', 'Teach@12345'))
        res = self.client.post(URL, {'username': 'x4', 'password': 'Xx@123456', 'role': 'STUDENT',
                                     'profile_id': 1}, format='json')
        self.assertEqual(res.status_code, 403)
