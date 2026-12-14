"""
Batch 3 - role table (accounts/access_policy.py), school / self scoping,
marks entry by class or subject teacher, payment "Completed" by admins only.
"""
from django.test import TestCase

from accounts import access_policy as ap
from accounts.utils import RolePolicyPermission
from school_brochure.models import Payment
from school_classroom.models import Classroom
from superuser.models import school_Notice

from .helpers import (BaseAPITestCase, make_admin, make_classroom, make_driver, make_school,
                      make_student, make_superadmin, make_teacher)
from .test_batch2_auth_required import project_routes, view_class


class AccessPolicyTableTests(TestCase):

    def test_every_protected_endpoint_is_in_the_table(self):
        routes = {path: view_class(cb) for path, cb in project_routes()}
        policed = {p for p, cls in routes.items() if RolePolicyPermission in getattr(cls, 'permission_classes', ())}
        self.assertEqual(sorted(policed - set(ap.POLICY)), [], 'Add these URLs to accounts/access_policy.py')
        explicit = {'school_homework/homework_retrieve_classroom_id/', 'state/location/create/'}
        self.assertEqual(sorted(set(ap.POLICY) - policed - explicit), [], 'Table rows that are not policed URLs')

    def test_fee_records_readable_by_teachers_and_staff_but_written_by_admins_only(self):
        for url, roles in ap.POLICY.items():
            if not url.startswith('feeStucture/'):
                continue
            if any(w in url for w in ('create', 'update')):
                self.assertEqual(roles, ap.ADMINS, url)
            else:
                self.assertIn('TEACHER', roles, url)
                self.assertIn('STAFF', roles, url)

    def test_marks_entry_is_teacher_write(self):
        self.assertIs(ap.POLICY['marksheet/marksheet_update/'], ap.TEACHER_WRITE)


class RoleTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.teacher = make_teacher(self.school, username='t1', password='Teach@12345')
        self.other_teacher = make_teacher(self.school, username='t2', password='Teach@12345')
        self.student = make_student(self.school, username='s1', password='Stud@12345', aadhar='111111111111')
        self.other_student = make_student(self.school, username='s2', password='Stud@12345', aadhar='222222222222')
        self.driver = make_driver(self.school, username='d1', password='Drive@12345')

    def test_teacher_cannot_create_classroom_admin_can(self):
        body = {'school': self.school.id, 'academic_year': '2026-2027', 'standard': '7', 'division': 'A',
                'total_students': 10}
        self.login_as('t1', 'Teach@12345')
        self.assertEqual(self.client.post('/school_class/create_classroom/', body, format='json').status_code, 403)
        self.login_as('adm', 'Admin@12345')
        self.assertEqual(self.client.post('/school_class/create_classroom/', body, format='json').status_code, 201)

    def test_student_and_driver_cannot_list_all_students(self):
        for username, password in (('s1', 'Stud@12345'), ('d1', 'Drive@12345')):
            self.login_as(username, password)
            res = self.client.post('/student_prof/student_retrieveall/', {'school': self.school.id}, format='json')
            self.assertEqual(res.status_code, 403, username)

    def test_teacher_cannot_create_fee_structure(self):
        self.login_as('t1', 'Teach@12345')
        res = self.client.post('/feeStucture/fee-structure-create/', {'school': self.school.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_student_cannot_ask_for_another_students_data(self):
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/feeStucture/fee-history/', {'student_id': self.other_student.id}, format='json')
        self.assertEqual(res.status_code, 403)
        res = self.client.post('/leave_app/leave_retrieve_student/', {'student': self.other_student.id},
                               format='json')
        self.assertEqual(res.status_code, 403)

    def test_teacher_cannot_write_for_another_teacher(self):
        self.login_as('t1', 'Teach@12345')
        res = self.client.post('/school_homework/homework_create/',
                               {'teacher': self.other_teacher.id, 'school': self.school.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_student_cannot_manage_library(self):
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/library/book/create/', {'school': self.school.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_driver_cannot_create_bus(self):
        self.login_as('d1', 'Drive@12345')
        res = self.client.post('/school_bus/bus_create/', {'school': self.school.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_superadmin_can_call_anything(self):
        make_superadmin(username='root', password='Root@12345')
        self.login_as('root', 'Root@12345')
        body = {'school': self.school.id, 'academic_year': '2026-2027', 'standard': '8', 'division': 'A',
                'total_students': 10}
        self.assertEqual(self.client.post('/school_class/create_classroom/', body, format='json').status_code, 201)


class SchoolScopeTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school_a = make_school()
        self.school_b = make_school()
        self.admin_a = make_admin(self.school_a, username='adm_a', password='Admin@12345')
        self.class_b = make_classroom(self.school_b, standard='9', division='C')
        self.login_as('adm_a', 'Admin@12345')

    def test_body_naming_another_school_is_refused(self):
        res = self.client.post('/school_class/create_classroom/', {
            'school': self.school_b.id, 'academic_year': '2026-2027', 'standard': '1', 'division': 'A',
            'total_students': 10}, format='json')
        self.assertEqual(res.status_code, 403)
        self.assertFalse(Classroom.objects.filter(standard='1').exists())

    def test_reading_another_schools_record_by_id_returns_nothing(self):
        res = self.client.post('/school_class/retrieve_classroom/', {'id': self.class_b.id}, format='json')
        # batch 6: the scoped manager hides it (404); before batch 6 the reply was filtered to []
        self.assertIn(res.status_code, (200, 404), res.data)
        if res.status_code == 200:
            self.assertEqual(res.data['data'], [])

    def test_updating_another_schools_record_by_id_is_refused_and_rolled_back(self):
        res = self.client.post('/school_class/update_classroom/', {'id': self.class_b.id, 'division': 'HACK'},
                               format='json')
        self.assertIn(res.status_code, (403, 404))  # batch 6: 404 (not found in your school)
        self.class_b.refresh_from_db()
        self.assertEqual(self.class_b.division, 'C')

    def test_lists_keep_only_own_school_rows(self):
        mine = school_Notice.objects.create(title='A', message='for A')
        mine.school.set([self.school_a])
        other = school_Notice.objects.create(title='B', message='for B')
        other.school.set([self.school_b])
        both = school_Notice.objects.create(title='AB', message='for both')
        both.school.set([self.school_a, self.school_b])

        res = self.client.post('/superuser/school_notice/retrieveAll/', {}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(sorted(n['title'] for n in res.json()['data']), ['A', 'AB'])

    def test_admin_can_still_update_own_school_record(self):
        mine = make_classroom(self.school_a, standard='2', division='A')
        res = self.client.post('/school_class/update_classroom/', {'id': mine.id, 'division': 'B'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        mine.refresh_from_db()
        self.assertEqual(mine.division, 'B')


class MarksEntryTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        from marksheet.models import ExamMaster, ExamSubject
        from school_homework.models import SubjectMaster

        self.school = make_school()
        self.class_teacher = make_teacher(self.school, username='ct', password='Teach@12345')
        self.subject_teacher = make_teacher(self.school, username='st', password='Teach@12345')
        self.other_teacher = make_teacher(self.school, username='ot', password='Teach@12345')
        self.classroom = make_classroom(self.school, standard='5', division='A')
        self.classroom.class_teacher = self.class_teacher
        self.classroom.save()
        self.student = make_student(self.school, username='kid', classroom=self.classroom)
        self.subject = SubjectMaster.objects.create(school=self.school, name='Maths', code='M')
        exam = ExamMaster.objects.create(school=self.school, name='Unit 1', start_date='2026-01-01',
                                         end_date='2026-01-10')
        self.exam_subject = ExamSubject.objects.create(school=self.school, exam=exam, classroom=self.classroom,
                                                       name='Unit 1 Maths', total_marks=50)
        self.body = {'exam_id': exam.id, 'marks_data': [{
            'student_id': self.student.id,
            'subjects': [{'exam_subject_id': self.exam_subject.id, 'subject_id': self.subject.id,
                          'marks_obtained': 42}],
        }]}

    def post_marks(self, username):
        self.login_as(username, 'Teach@12345')
        return self.client.post('/marksheet/marksheet_update/', self.body, format='json')

    def test_other_teacher_cannot_enter_marks(self):
        self.assertEqual(self.post_marks('ot').status_code, 403)
        from marksheet.models import MarksEntry
        self.assertFalse(MarksEntry.objects.exists())

    def test_class_teacher_can_enter_marks(self):
        self.assertEqual(self.post_marks('ct').status_code, 200)

    def test_subject_teacher_can_enter_marks(self):
        from school_homework.models import TeacherSubjectDetails
        TeacherSubjectDetails.objects.create(school=self.school, teacher=self.subject_teacher,
                                             subject=self.subject, classroom=self.classroom)
        self.assertEqual(self.post_marks('st').status_code, 200)

    def test_admin_can_enter_marks(self):
        make_admin(self.school, username='adm', password='Admin@12345')
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/marksheet/marksheet_update/', self.body, format='json')
        self.assertEqual(res.status_code, 200)


class PaymentCompletedTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.payment = Payment.objects.create(school=self.school, payment_date='2026-01-01',
                                              payment_method='UPI', transaction_id='TX1')

    def test_parent_cannot_mark_completed(self):
        res = self.client.post('/school_brochure/payment_update',
                               {'school': self.school.id, 'id': self.payment.id, 'payment_status': 'Completed'},
                               format='json')
        self.assertEqual(res.status_code, 403)
        res = self.client.post('/school_brochure/payment_create/',
                               {'school': self.school.id, 'payment_status': 'Completed'}, format='json')
        self.assertEqual(res.status_code, 403)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.payment_status, 'Pending')

    def test_parent_can_still_submit_pending_payment_details(self):
        res = self.client.post('/school_brochure/payment_update',
                               {'school': self.school.id, 'id': self.payment.id, 'payment_method': 'Card'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_admin_marks_completed(self):
        make_admin(self.school, username='adm', password='Admin@12345')
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/school_brochure/payment_update',
                               {'school': self.school.id, 'id': self.payment.id, 'payment_status': 'Completed'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.payment_status, 'Completed')


class ProfileQueryTests(TestCase):

    def test_profile_lists_join_the_login_table(self):
        from bus.models import Driver
        from school_class_teacher.models import teacherProfile
        from staff.models import SchoolStaffProfile
        from student_profile.models import StudentProfile
        for model in (teacherProfile, StudentProfile, SchoolStaffProfile, Driver):
            self.assertIn('accounts_user', str(model.objects.all().query), model.__name__)
