"""
Batch 1 - existing role-specific endpoints.

Every legacy create/login URL keeps its request and response format, now
stores credentials on accounts.User (hashed), and login returns JWTs that work
against the API.
"""
from django.contrib.auth.hashers import identify_hasher
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from bus.models import Driver
from school_class_teacher.models import teacherProfile
from school_profile.models import AdminProfile
from staff.models import SchoolStaffProfile
from student_profile.models import StudentProfile
from superuser.models import SuperAdmin, TeacherReportingRequest

from .helpers import (
    BaseAPITestCase, make_admin, make_classroom, make_school, make_superadmin,
    make_teacher, student_payload,
)


def is_hashed(value):
    try:
        identify_hasher(value)
        return True
    except ValueError:
        return False


class SuperAdminEndpointTests(BaseAPITestCase):
    # Batch 2: superadmin create/update/retrieve need a super admin token.

    def setUp(self):
        super().setUp()
        make_superadmin(username='root', password='Root@12345')
        self.login_as('root', 'Root@12345')

    def test_create_and_login(self):
        res = self.client.post('/superuser/superadmin/create/', {
            'username': 'super1', 'full_name': 'Super One', 'email': 'super1@example.com',
            'password': 'Super@12345', 'contact_number': '9999999999',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNoPassword(res.data)

        sa = SuperAdmin.objects.get(username='super1')
        self.assertEqual(sa.role, User.Role.SUPERADMIN)
        self.assertTrue(is_hashed(sa.password))

        res = self.client.post('/superuser/superadmin/login/',
                               {'username': 'super1', 'password': 'Super@12345'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        data = res.data['data']
        self.assertEqual(data['superadmin']['role'], 'superuser')
        self.assertEqual(data['superadmin']['email'], 'super1@example.com')
        self.assertEqual(AccessToken(data['access_token'])['role'], 'SUPERADMIN')
        self.assertIn('refresh_token', data)

    def test_login_errors_keep_old_status_codes(self):
        make_superadmin(username='super2', password='Super@12345')
        url = '/superuser/superadmin/login/'
        self.assertEqual(self.client.post(url, {'username': 'super2'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'username': 'ghost', 'password': 'x'}, format='json').status_code, 404)
        self.assertEqual(self.client.post(url, {'username': 'super2', 'password': 'bad'}, format='json').status_code, 401)

    def test_update_changes_password(self):
        make_superadmin(username='super3', password='Old@12345', email='s3@example.com')
        res = self.client.post('/superuser/superadmin/update/',
                               {'email': 's3@example.com', 'password': 'New@12345'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertNoPassword(res.data)
        res = self.client.post('/superuser/superadmin/login/',
                               {'username': 'super3', 'password': 'New@12345'}, format='json')
        self.assertEqual(res.status_code, 200)

    def test_admin_cannot_use_superadmin_login(self):
        make_admin(make_school(), username='adminx', password='Admin@12345')
        res = self.client.post('/superuser/superadmin/login/',
                               {'username': 'adminx', 'password': 'Admin@12345'}, format='json')
        self.assertEqual(res.status_code, 404)


class AdminEndpointTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        # Batch 2: creating/updating school admins needs a super admin token.
        make_superadmin(username='root', password='Root@12345')
        self.login_as('root', 'Root@12345')

    def test_create_and_login(self):
        res = self.client.post('/school/adm_profile/', {
            'school': self.school.id, 'first_name': 'Anil', 'last_name': 'Shah',
            'username': 'anil', 'email': 'anil@example.com', 'password': 'Admin@12345',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNoPassword(res.data)

        admin = AdminProfile.objects.get(username='anil')
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(is_hashed(admin.password))

        res = self.client.post('/school/adm_login/', {'username': 'anil', 'password': 'Admin@12345'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        row = res.data['data'][0]
        self.assertEqual(row['school_id'], self.school.id)
        self.assertEqual(row['school_name'], self.school.school_name)
        self.assertEqual(row['role'], 'Admin')
        self.assertEqual(AccessToken(row['access_token'])['school_id'], self.school.id)

    def test_duplicate_username_rejected_across_roles(self):
        make_teacher(self.school, username='shared')
        res = self.client.post('/school/adm_profile/', {
            'school': self.school.id, 'first_name': 'A', 'last_name': 'B',
            'username': 'shared', 'email': 'shared@example.com', 'password': 'Admin@12345',
        }, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('username', res.data['errors'])

    def test_username_uniqueness_is_case_insensitive(self):
        make_admin(self.school, username='CaseUser')
        res = self.client.post('/school/adm_profile/', {
            'school': self.school.id, 'first_name': 'A', 'last_name': 'B',
            'username': 'caseuser', 'email': 'case2@example.com', 'password': 'Admin@12345',
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_login_errors_keep_old_status_codes(self):
        make_admin(self.school, username='adm2', password='Admin@12345')
        url = '/school/adm_login/'
        self.assertEqual(self.client.post(url, {'password': 'x'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'username': 'adm2'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'username': 'nobody', 'password': 'x'}, format='json').status_code, 404)
        self.assertEqual(self.client.post(url, {'username': 'adm2', 'password': 'bad'}, format='json').status_code, 401)

    def test_update_and_retrieve(self):
        admin = make_admin(self.school, username='adm3', password='Admin@12345')
        res = self.client.post('/school/adm_update/', {'id': admin.id, 'first_name': 'Changed',
                                                       'password': 'Next@12345'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertNoPassword(res.data)
        admin.refresh_from_db()
        self.assertEqual(admin.first_name, 'Changed')
        self.assertTrue(admin.check_password('Next@12345'))

        res = self.client.post('/school/adm_profile_retrive/', {'id': admin.id, 'school_id': self.school.id},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertNoPassword(res.data)

    def test_update_echoing_hash_does_not_change_password(self):
        admin = make_admin(self.school, username='adm4', password='Admin@12345')
        res = self.client.post('/school/adm_update/', {'id': admin.id, 'password': admin.password}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        admin.refresh_from_db()
        self.assertTrue(admin.check_password('Admin@12345'))


class TeacherEndpointTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        # Batch 2: profile create/update APIs need a token (school admin here).
        make_admin(self.school, username='schooladmin', password='Admin@12345')
        self.login_as('schooladmin', 'Admin@12345')

    def create_teacher(self, **overrides):
        payload = {
            'school': self.school.id, 'role': 'Teacher', 'first_name': 'Meena', 'last_name': 'Joshi',
            'date_of_birth': '1988-04-12', 'username': 'meena', 'password': 'Teach@12345',
        }
        payload.update(overrides)
        return self.client.post('/teacher_profile/teacher_create/', payload, format='json')

    def test_create_teacher_creates_login_account(self):
        res = self.create_teacher()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNoPassword(res.data)
        self.assertEqual(res.data['data']['username'], 'meena')

        teacher = teacherProfile.objects.get(id=res.data['data']['id'])
        self.assertEqual(teacher.user.role, User.Role.TEACHER)
        self.assertEqual(teacher.user.school_id, self.school.id)
        self.assertTrue(is_hashed(teacher.user.password))
        self.assertTrue(TeacherReportingRequest.objects.filter(teacher=teacher, status='Pending').exists())

    def test_create_requires_username_and_password(self):
        res = self.create_teacher(username='', password='')
        self.assertEqual(res.status_code, 400)
        self.assertIn('username', res.data['error'])
        self.assertIn('password', res.data['error'])
        self.assertEqual(teacherProfile.objects.count(), 0)
        self.assertEqual(User.objects.count(), 1)  # only the logged-in school admin

    def test_duplicate_username(self):
        self.assertEqual(self.create_teacher().status_code, 201)
        res = self.create_teacher(first_name='Other')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(teacherProfile.objects.count(), 1)

    def test_only_one_principal_per_school(self):
        self.assertEqual(self.create_teacher(role='Principal').status_code, 201)
        res = self.create_teacher(role='Principal', username='second')
        self.assertEqual(res.status_code, 400)

    def test_login_returns_old_payload_plus_tokens(self):
        self.create_teacher()
        res = self.client.post('/teacher_profile/teacher_login/',
                               {'username': 'meena', 'password': 'Teach@12345'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        for key in ('message', 'user_id', 'teacher_name', 'username', 'classroom', 'role', 'school',
                    'school_latitude', 'school_longitude', 'school_allowed_area', 'teachers_flag',
                    'is_active', 'access_token', 'refresh_token'):
            self.assertIn(key, res.data)
        self.assertEqual(res.data['teacher_name'], 'Meena Joshi')

        self.auth(res.data['access_token'])
        me = self.client.get('/auth/me/')
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data['data']['profile_id'], res.data['user_id'])

    def test_login_errors_keep_old_status_codes(self):
        self.create_teacher()
        url = '/teacher_profile/teacher_login/'
        self.assertEqual(self.client.post(url, {'username': 'meena'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'username': 'ghost', 'password': 'x'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {'username': 'meena', 'password': 'bad'}, format='json').status_code, 401)

    def test_student_cannot_login_through_teacher_endpoint(self):
        from accounts.utils import create_account
        create_account(role=User.Role.STUDENT, username='kid', password='Kid@12345')
        res = self.client.post('/teacher_profile/teacher_login/',
                               {'username': 'kid', 'password': 'Kid@12345'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_update_changes_password_and_name(self):
        teacher_id = self.create_teacher().data['data']['id']
        res = self.client.post('/teacher_profile/teacher_update/',
                               {'id': teacher_id, 'last_name': 'Deshmukh', 'password': 'Brand@New123'},
                               format='multipart')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertNoPassword(res.data)
        teacher = teacherProfile.objects.get(id=teacher_id)
        self.assertEqual(teacher.last_name, 'Deshmukh')
        self.assertEqual(teacher.user.last_name, 'Deshmukh')
        res = self.client.post('/teacher_profile/teacher_login/',
                               {'username': 'meena', 'password': 'Brand@New123'}, format='json')
        self.assertEqual(res.status_code, 200)

    def test_retrieve_shows_username_never_password(self):
        teacher_id = self.create_teacher().data['data']['id']
        res = self.client.post('/teacher_profile/teacher_retrieve/', {'id': teacher_id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['username'], 'meena')
        self.assertNoPassword(res.data)

    def test_delete_teacher_removes_login(self):
        teacher_id = self.create_teacher().data['data']['id']
        user_id = teacherProfile.objects.get(id=teacher_id).user_id
        res = self.client.post('/teacher_profile/teacher_delete/', {'id': teacher_id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(User.objects.filter(pk=user_id).exists())


class StudentEndpointTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.classroom = make_classroom(self.school, standard='5', division='A')
        # Batch 2: profile create/update APIs need a token (school admin here).
        make_admin(self.school, username='schooladmin', password='Admin@12345')
        self.login_as('schooladmin', 'Admin@12345')

    def test_create_and_login(self):
        res = self.client.post('/student_prof/student_profile_create/', student_payload(self.school),
                               format='multipart')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNoPassword(res.data)

        student = StudentProfile.objects.get(id=res.data['data']['id'])
        self.assertEqual(student.username, 'student1')
        self.assertEqual(student.user.role, User.Role.STUDENT)
        self.assertTrue(is_hashed(student.user.password))  # was plain text before

        res = self.client.post('/teacher_profile/Student_login/',
                               {'username': 'student1', 'password': 'Stud@12345'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        for key in ('message', 'bus', 'user_id', 'student_name', 'role', 'standard', 'division',
                    'roll_number', 'username', 'student_flag', 'is_active', 'access_token', 'refresh_token'):
            self.assertIn(key, res.data)
        self.assertEqual(res.data['user_id'], student.id)
        self.assertEqual(AccessToken(res.data['access_token'])['role'], 'STUDENT')

    def test_wrong_password(self):
        self.client.post('/student_prof/student_profile_create/', student_payload(self.school), format='multipart')
        res = self.client.post('/teacher_profile/Student_login/',
                               {'username': 'student1', 'password': 'bad'}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_update_username(self):
        res = self.client.post('/student_prof/student_profile_create/', student_payload(self.school),
                               format='multipart')
        student_id = res.data['data']['id']
        res = self.client.post('/student_prof/student_update/',
                               {'id': student_id, 'school': self.school.id, 'standard': '5', 'division': 'A',
                                'username': 'asha2015'}, format='multipart')
        self.assertEqual(res.status_code, 200, res.data)
        res = self.client.post('/teacher_profile/Student_login/',
                               {'username': 'asha2015', 'password': 'Stud@12345'}, format='json')
        self.assertEqual(res.status_code, 200)


class StaffEndpointTests(BaseAPITestCase):

    def test_create_and_login(self):
        school = make_school()
        make_admin(school, username='schooladmin', password='Admin@12345')
        self.login_as('schooladmin', 'Admin@12345')
        res = self.client.post('/staff/staff/create/', {
            'school': school.id, 'first_name': 'Sunil', 'last_name': 'More', 'role': 'Clerk',
            'designation': 'Clerk', 'date_of_birth': '1985-01-01', 'highest_qualification': 'BCom',
            'username': 'sunil', 'password': 'Staff@12345',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNoPassword(res.data)
        staff = SchoolStaffProfile.objects.get(id=res.data['data']['id'])
        self.assertEqual(staff.user.role, User.Role.STAFF)
        self.assertTrue(is_hashed(staff.user.password))

        res = self.client.post('/staff/staff/login/', {'username': 'sunil', 'password': 'Staff@12345'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['status'])
        self.assertEqual(res.data['data']['username'], 'sunil')
        self.assertIn('access_token', res.data)
        self.assertNoPassword(res.data)

        self.assertEqual(self.client.post('/staff/staff/login/', {'username': 'sunil', 'password': 'no'},
                                          format='json').status_code, 401)
        self.assertEqual(self.client.post('/staff/staff/login/', {'username': 'nobody', 'password': 'no'},
                                          format='json').status_code, 404)


class DriverEndpointTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        # Batch 2: profile create/update APIs need a token (school admin here).
        make_admin(self.school, username='schooladmin', password='Admin@12345')
        self.login_as('schooladmin', 'Admin@12345')

    def create_driver(self, **overrides):
        payload = {'name': 'Raju', 'phone': '9000000000', 'license_number': 'MH12-0001',
                   'school': self.school.id, 'username': 'raju', 'password': 'Drive@12345'}
        payload.update(overrides)
        return self.client.post('/school_bus/driver_create/', payload, format='json')

    def test_create_and_login(self):
        res = self.create_driver()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertNoPassword(res.data)
        driver = Driver.objects.get(id=res.data['data']['id'])
        self.assertEqual(driver.user.role, User.Role.DRIVER)
        self.assertTrue(is_hashed(driver.user.password))

        res = self.client.post('/school_bus/driver_login/', {'username': 'raju', 'password': 'Drive@12345'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['id'], driver.id)
        self.assertEqual(AccessToken(res.data['access_token'])['role'], 'DRIVER')
        self.assertNoPassword(res.data)

    def test_driver_without_login_is_still_allowed(self):
        res = self.create_driver(username='', password='')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertIsNone(Driver.objects.get(id=res.data['data']['id']).user)

    def test_username_without_password_rejected(self):
        res = self.create_driver(password='')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Driver.objects.count(), 0)

    def test_update_sets_new_password(self):
        driver_id = self.create_driver().data['data']['id']
        res = self.client.post('/school_bus/driver_update/',
                               {'id': driver_id, 'school': self.school.id, 'password': 'Road@54321'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        res = self.client.post('/school_bus/driver_login/', {'username': 'raju', 'password': 'Road@54321'},
                               format='json')
        self.assertEqual(res.status_code, 200)

    def test_inactive_driver_cannot_login(self):
        driver_id = self.create_driver().data['data']['id']
        Driver.objects.filter(id=driver_id).update(is_active=False)
        res = self.client.post('/school_bus/driver_login/', {'username': 'raju', 'password': 'Drive@12345'},
                               format='json')
        self.assertEqual(res.status_code, 404)

    def test_wrong_password(self):
        self.create_driver()
        res = self.client.post('/school_bus/driver_login/', {'username': 'raju', 'password': 'bad'}, format='json')
        self.assertEqual(res.status_code, 401)
