"""
Batch 2 - public endpoints work without login, and the acting user is taken
from the token (not from the request body).
"""
from types import SimpleNamespace

from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase

from accounts.utils import audit_kwargs, own_profile_id
from school_class_teacher.models import teacherProfile
from school_classroom.models import Classroom
from school_contact_us.models import ContactUs
from school_profile.models import AdminProfile
from state.models import State
from superuser.models import TeacherReportingRequest
from teachar_student_leave_app.models import teacher_leave_appDetails
from update_app.models import FCMDevice

from .helpers import BaseAPITestCase, make_admin, make_school, make_superadmin, make_teacher


# ---------------------------------------------------------------------------
# Public endpoints
# ---------------------------------------------------------------------------
class PublicEndpointTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()

    def test_state_list_without_token(self):
        State.objects.create(state_code='MH', state_name='Maharashtra')
        res = self.client.post('/state/state_retrieveAll/', {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data'][0]['state_name'], 'Maharashtra')

    def test_public_endpoint_ignores_a_bad_or_expired_token(self):
        self.auth('expired-or-garbage-token')
        res = self.client.post('/state/state_retrieveAll/', {}, format='json')
        self.assertEqual(res.status_code, 200)

    def test_school_list_without_token(self):
        res = self.client.post('/school/school_retriveAll/', {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data['data']), 1)

    def test_state_write_endpoints_still_need_login(self):
        res = self.client.post('/state/state_create/', {'state_code': 'GJ', 'state_name': 'Gujarat'}, format='json')
        self.assertEqual(res.status_code, 401)

    def test_app_update_check_without_token(self):
        res = self.client.post('/update_app/get_force_update/',
                               {'teacher_id': 1, 'school_id': self.school.id}, format='json')
        self.assertNotIn(res.status_code, (401, 403))

    def test_admission_form_without_token(self):
        res = self.client.post('/student_addmission/admission_create/', {}, format='json')
        self.assertNotIn(res.status_code, (401, 403))

    def test_contact_details_read_public_update_needs_login(self):
        contact = ContactUs.objects.create(school=self.school, school_name='S', phone_no='9999999999')
        res = self.client.post('/school_contact_us/contact_us_retrieve/', {'school_id': self.school.id},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)

        res = self.client.post('/school_contact_us/contact_us_retrieve/',
                               {'school_id': self.school.id, 'id': contact.id, 'phone_no': '1111111111'},
                               format='json')
        self.assertEqual(res.status_code, 401)

        make_admin(self.school, username='adm', password='Admin@12345')
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/school_contact_us/contact_us_retrieve/',
                               {'school_id': self.school.id, 'id': contact.id, 'phone_no': '1111111111'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        contact.refresh_from_db()
        self.assertEqual(contact.updated_by_id, AdminProfile.objects.get(username='adm').id)


# ---------------------------------------------------------------------------
# Super admin / admin management
# ---------------------------------------------------------------------------
class AdminManagementTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.root = make_superadmin(username='root', password='Root@12345')
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')

    def test_only_superadmin_creates_superadmins(self):
        payload = {'username': 's2', 'email': 's2@example.com', 'password': 'Super@12345', 'full_name': 'S'}
        self.assertEqual(self.client.post('/superuser/superadmin/create/', payload, format='json').status_code, 401)
        self.login_as('adm', 'Admin@12345')
        self.assertEqual(self.client.post('/superuser/superadmin/create/', payload, format='json').status_code, 403)
        self.login_as('root', 'Root@12345')
        self.assertEqual(self.client.post('/superuser/superadmin/create/', payload, format='json').status_code, 201)

    def test_only_superadmin_creates_school_admins(self):
        payload = {'school': self.school.id, 'first_name': 'A', 'last_name': 'B', 'username': 'adm2',
                   'email': 'adm2@example.com', 'password': 'Admin@12345'}
        self.login_as('adm', 'Admin@12345')
        self.assertEqual(self.client.post('/school/adm_profile/', payload, format='json').status_code, 403)
        self.login_as('root', 'Root@12345')
        self.assertEqual(self.client.post('/school/adm_profile/', payload, format='json').status_code, 201)

    def test_admin_can_update_only_own_profile(self):
        other = make_admin(self.school, username='other', password='Admin@12345')
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/school/adm_update/', {'id': other.id, 'first_name': 'X'}, format='json')
        self.assertEqual(res.status_code, 403)
        res = self.client.post('/school/adm_update/', {'id': self.admin.id, 'first_name': 'Me'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_reporting_review_uses_logged_in_superadmin(self):
        teacher = make_teacher(self.school)
        req = TeacherReportingRequest.objects.create(teacher=teacher, school=self.school, status='Pending')
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/superuser/Treporting-request/update/', {'id': req.id, 'status': 'Approved'},
                               format='json')
        self.assertEqual(res.status_code, 403)

        self.login_as('root', 'Root@12345')
        res = self.client.post('/superuser/Treporting-request/update/',
                               {'id': req.id, 'status': 'Approved', 'reviewed_by': 99999}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        req.refresh_from_db()
        teacher.refresh_from_db()
        self.assertEqual(req.reviewed_by_id, self.root.id)      # body value ignored
        self.assertEqual(teacher.reported_by_id, self.root.id)


# ---------------------------------------------------------------------------
# Acting user from the token
# ---------------------------------------------------------------------------
class ActingUserTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.teacher = make_teacher(self.school, username='t1', password='Teach@12345', no_casual_leave=5)
        self.other_teacher = make_teacher(self.school, username='t2', password='Teach@12345', no_casual_leave=5)

    def test_leave_approval_uses_logged_in_admin(self):
        leave = teacher_leave_appDetails.objects.create(user=self.teacher, leave_type='Casual',
                                                        start_date='2026-01-05', end_date='2026-01-06',
                                                        reason='x', school=self.school)
        body = {'leave_id': leave.id, 'action': 'approve', 'username': 'adm'}
        self.login_as('t1', 'Teach@12345')  # a teacher sending the admin's username is not enough any more
        self.assertEqual(self.client.post('/leave_app/leave_approval/', body, format='json').status_code, 403)

        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/leave_app/leave_approval/', {'leave_id': leave.id, 'action': 'approve'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        leave.refresh_from_db()
        self.assertEqual(leave.status, 'Approved')

    def test_teacher_applies_leave_for_themselves(self):
        self.login_as('t1', 'Teach@12345')
        res = self.client.post('/leave_app/create/', {
            'user': self.other_teacher.id, 'leave_type': 'Casual', 'start_date': '2026-02-02',
            'end_date': '2026-02-03', 'reason': 'family', 'school': self.school.id,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        leave = teacher_leave_appDetails.objects.get()
        self.assertEqual(leave.user_id, self.teacher.id)
        self.teacher.refresh_from_db()
        self.other_teacher.refresh_from_db()
        self.assertEqual(self.teacher.no_casual_leave, 3)
        self.assertEqual(self.other_teacher.no_casual_leave, 5)

    def test_admin_can_still_apply_leave_for_a_teacher(self):
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/leave_app/create/', {
            'user': self.other_teacher.id, 'leave_type': 'Casual', 'start_date': '2026-02-02',
            'end_date': '2026-02-02', 'reason': 'x', 'school': self.school.id,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(teacher_leave_appDetails.objects.get().user_id, self.other_teacher.id)

    def test_created_by_comes_from_token(self):
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/school_class/create_classroom/', {
            'school': self.school.id, 'academic_year': '2026-2027', 'standard': '6', 'division': 'B',
            'total_students': 30,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(Classroom.objects.get(standard='6').created_by_id, self.admin.id)

    def test_teacher_created_by_admin(self):
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/teacher_profile/teacher_create/', {
            'school': self.school.id, 'role': 'Teacher', 'first_name': 'N', 'last_name': 'T',
            'date_of_birth': '1990-01-01', 'username': 'newt', 'password': 'Teach@12345',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(teacherProfile.objects.get(user__username='newt').created_by_id, self.admin.id)

    def test_fcm_token_saved_for_logged_in_teacher(self):
        self.login_as('t1', 'Teach@12345')
        res = self.client.post('/update_app/save-fcm-token/',
                               {'token': 'fcm-abc', 'teacher_user': self.other_teacher.id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(FCMDevice.objects.get(token='fcm-abc').teacher_user_id, self.teacher.id)

    def test_fcm_token_needs_login(self):
        res = self.client.post('/update_app/save-fcm-token/', {'token': 'x', 'teacher_user': self.teacher.id},
                               format='json')
        self.assertEqual(res.status_code, 401)


class HelperTests(SimpleTestCase):

    def test_helpers_with_anonymous_user(self):
        request = SimpleNamespace(user=AnonymousUser())
        self.assertIsNone(own_profile_id(request, 'TEACHER'))
        self.assertEqual(audit_kwargs(request, 'created_by'), {})
