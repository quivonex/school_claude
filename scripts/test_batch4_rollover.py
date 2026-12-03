"""
Batch 4 - academic-year rollover.

Students: promote / detain / left, roll numbers, class history, old data kept.
Teachers: class teacher + subject copy, yearly leave reset, salary per year,
inactive profile = login off. Current academic year + year-aware lookups.
"""
from django.test import TestCase

from accounts.models import User
from marksheet.models import AcademicYear
from school_attendance.academic_year import find_classroom, year_variants
from school_class_teacher.models import TeacherLeaveBalance, teacherProfile, teacher_paymentDetails
from school_homework.models import SubjectMaster, TeacherSubjectDetails
from school_profile.models import LeavePolicy
from student_attendance.models import StudentAttendance
from student_profile.models import StudentEnrollment, StudentProfile

from .helpers import BaseAPITestCase, make_admin, make_classroom, make_school, make_student, make_teacher

OLD, NEW = '2025-2026', '2026-2027'


def classroom(school, standard, division, year, teacher=None):
    # Batch 8: created directly in its year (one standard + division per school and year)
    room = make_classroom(school, standard=standard, division=division, academic_year=year)
    room.class_teacher = teacher
    room.save()
    return room


class AcademicYearTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.y_old = AcademicYear.objects.create(school=self.school, year_range=OLD, is_current=True)
        self.y_new = AcademicYear.objects.create(school=self.school, year_range=NEW)

    def test_year_formats(self):
        self.assertEqual(year_variants('2025-2026'), {'2025-2026', '2025-26'})
        self.assertEqual(year_variants('2025-26'), {'2025-2026', '2025-26'})

    def test_set_and_get_current_year(self):
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/marksheet/year_set_current/', {'id': self.y_new.id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.y_old.refresh_from_db()
        self.assertFalse(self.y_old.is_current)
        res = self.client.post('/marksheet/year_current/', {}, format='json')
        self.assertEqual(res.data['data']['year_range'], NEW)

    def test_cannot_set_another_schools_year(self):
        other = make_school()
        other_year = AcademicYear.objects.create(school=other, year_range=OLD)
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/marksheet/year_set_current/', {'id': other_year.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_classroom_lookup_prefers_current_year(self):
        old = classroom(self.school, '5', 'A', OLD)
        new = classroom(self.school, '5', 'A', NEW)
        self.assertEqual(find_classroom(self.school.id, '5', 'A'), old)          # current = OLD
        AcademicYear.objects.filter(pk=self.y_old.pk).update(is_current=False)
        AcademicYear.objects.filter(pk=self.y_new.pk).update(is_current=True)
        self.assertEqual(find_classroom(self.school.id, '5', 'A'), new)
        self.assertEqual(find_classroom(self.school.id, '5', 'A', '2025-26'), old)  # explicit year
        self.assertIsNone(find_classroom(self.school.id, '5', 'A', '2030-2031'))
        self.assertIsNone(find_classroom(make_school().id, '5', 'A'))            # other school


class PromotionTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.class_teacher = make_teacher(self.school, username='ct', password='Teach@12345')
        self.other_teacher = make_teacher(self.school, username='ot', password='Teach@12345')
        self.c5_old = classroom(self.school, '5', 'A', OLD, teacher=self.class_teacher)
        self.c6_new = classroom(self.school, '6', 'A', NEW)
        self.c5_new = classroom(self.school, '5', 'A', NEW)

        def student(username, last_name, aadhar, roll):
            s = make_student(self.school, username=username, classroom=self.c5_old, aadhar=aadhar)
            StudentProfile.objects.filter(pk=s.pk).update(last_name=last_name, standard='5', division='A',
                                                          academic_year=OLD, roll_number=roll,
                                                          register_no=f'REG-{username}')
            s.refresh_from_db()
            return s

        self.zade = student('zade', 'Zade', '100000000001', '1')
        self.apte = student('apte', 'Apte', '100000000002', '2')
        self.kale = student('kale', 'Kale', '100000000003', '3')
        self.more = student('more', 'More', '100000000004', '4')
        self.attendance = StudentAttendance.objects.create(student=self.zade, school=self.school, date='2026-03-01')
        self.body = {'from_classroom': self.c5_old.id, 'to_classroom': self.c6_new.id,
                     'detained': [self.kale.id], 'left': [self.more.id], 'roll_number_type': 'surname'}

    def promote(self, username='adm', password='Admin@12345', body=None):
        self.login_as(username, password)
        return self.client.post('/student_prof/promote/', body or self.body, format='json')

    def test_admin_promotes_class(self):
        res = self.promote()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(sorted(res.data['data']['promoted']), sorted([self.zade.id, self.apte.id]))
        for s in (self.zade, self.apte, self.kale, self.more):
            s.refresh_from_db()

        # promoted: new class, same identity
        self.assertEqual((self.zade.classroom_id, self.zade.standard, self.zade.academic_year),
                         (self.c6_new.id, '6', NEW))
        self.assertEqual(self.zade.register_no, 'REG-zade')
        self.assertEqual(self.zade.username, 'zade')
        # roll numbers renumbered by surname: Apte 001, Zade 002
        self.assertEqual((self.apte.roll_number, self.zade.roll_number), ('001', '002'))
        # detained: same standard in the new year
        self.assertEqual((self.kale.classroom_id, self.kale.standard), (self.c5_new.id, '5'))
        self.assertEqual(self.kale.roll_number, '001')
        # left: inactive + login off
        self.assertFalse(self.more.is_active)
        self.assertFalse(User.objects.get(pk=self.more.user_id).is_active)
        self.assertIsNotNone(self.more.school_left_date)

        # class history
        rows = {e.academic_year: e for e in StudentEnrollment.objects.filter(student=self.zade)}
        self.assertEqual(rows[OLD].status, 'PROMOTED')
        self.assertEqual(rows[OLD].roll_number, '1')            # old roll number kept in history
        self.assertEqual(rows[OLD].classroom_id, self.c5_old.id)
        self.assertEqual(rows[NEW].status, 'STUDYING')
        self.assertEqual(rows[NEW].roll_number, '002')
        self.assertEqual(StudentEnrollment.objects.get(student=self.kale, academic_year=OLD).status, 'DETAINED')
        self.assertEqual(StudentEnrollment.objects.get(student=self.more, academic_year=OLD).status, 'LEFT')

        # old data still linked to the same student
        self.assertEqual(StudentAttendance.objects.get(pk=self.attendance.pk).student_id, self.zade.id)

    def test_left_student_cannot_log_in(self):
        self.promote()
        self.unauth()
        res = self.client.post('/teacher_profile/Student_login/', {'username': 'more', 'password': 'Stud@12345'},
                               format='json')
        self.assertEqual(res.status_code, 403)
        res = self.client.post('/teacher_profile/Student_login/', {'username': 'zade', 'password': 'Stud@12345'},
                               format='json')
        self.assertEqual(res.status_code, 200)

    def test_teachers_cannot_promote(self):
        # Batch 8: promotion is an admin decision (batch 4 allowed the class teacher)
        self.assertEqual(self.promote('ot', 'Teach@12345').status_code, 403)
        self.assertEqual(self.promote('ct', 'Teach@12345').status_code, 403)
        self.assertEqual(self.promote().status_code, 200)

    def test_admin_of_other_school_cannot_promote(self):
        make_admin(make_school(), username='adm2', password='Admin@12345')
        self.assertEqual(self.promote('adm2', 'Admin@12345').status_code, 403)

    def test_target_must_be_next_year(self):
        same_year = classroom(self.school, '6', 'B', OLD)
        res = self.promote(body={**self.body, 'to_classroom': same_year.id})
        self.assertEqual(res.status_code, 400)

    def test_detained_needs_a_next_year_classroom(self):
        self.c5_new.delete()
        res = self.promote()
        self.assertEqual(res.status_code, 400)
        self.zade.refresh_from_db()
        self.assertEqual(self.zade.classroom_id, self.c5_old.id)  # nothing changed

    def test_unknown_student_is_refused(self):
        res = self.promote(body={**self.body, 'detained': [99999]})
        self.assertEqual(res.status_code, 400)

    def test_class_history_endpoint(self):
        self.promote()
        self.login_as('zade', 'Stud@12345')
        res = self.client.post('/student_prof/enrollment_history/', {'student_id': self.zade.id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([r['academic_year'] for r in res.data['data']], [NEW, OLD])
        res = self.client.post('/student_prof/enrollment_history/', {'student_id': self.apte.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_old_class_teacher_can_still_correct_last_years_marks(self):
        from marksheet.models import ExamMaster, ExamSubject
        subject = SubjectMaster.objects.create(school=self.school, name='Maths', code='M')
        exam = ExamMaster.objects.create(school=self.school, name='Final', start_date='2026-03-01',
                                         end_date='2026-03-10')
        exam_subject = ExamSubject.objects.create(school=self.school, exam=exam, classroom=self.c5_old,
                                                  name='Final Maths', total_marks=100)
        self.promote()
        self.login_as('ct', 'Teach@12345')
        res = self.client.post('/marksheet/marksheet_update/', {'exam_id': exam.id, 'marks_data': [{
            'student_id': self.zade.id,
            'subjects': [{'exam_subject_id': exam_subject.id, 'subject_id': subject.id, 'marks_obtained': 70}],
        }]}, format='json')
        self.assertEqual(res.status_code, 200, res.data)


class TeacherRolloverTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.t1 = make_teacher(self.school, username='t1', password='Teach@12345', no_sick_leave=2,
                               no_casual_leave=1, no_paid_leave=6)
        self.t2 = make_teacher(self.school, username='t2', password='Teach@12345')
        self.c5_old = classroom(self.school, '5', 'A', OLD, teacher=self.t1)
        self.c5_new = classroom(self.school, '5', 'A', NEW)
        self.subject = SubjectMaster.objects.create(school=self.school, name='Science', code='S')
        TeacherSubjectDetails.objects.create(school=self.school, teacher=self.t2, subject=self.subject,
                                             classroom=self.c5_old)
        LeavePolicy.objects.create(school=self.school, role='Teacher', sick_leave=10, casual_leave=8,
                                   personal_leave=5, carry_forward_paid_leave=True, max_carry_forward=3)
        teacher_paymentDetails.objects.create(teacher=self.t1, year=2025, basic_salary=30000, hra=2000)
        self.body = {'from_year': OLD, 'to_year': NEW}

    def rollover(self):
        self.login_as('adm', 'Admin@12345')
        return self.client.post('/teacher_profile/year_rollover/', self.body, format='json')

    def test_rollover(self):
        res = self.rollover()
        self.assertEqual(res.status_code, 200, res.data)
        data = res.data['data']
        self.assertEqual(data['class_teachers_copied'], 1)
        self.assertEqual(data['subject_assignments_copied'], 1)
        self.assertEqual(data['salary_copied'], 1)

        self.c5_new.refresh_from_db()
        self.assertEqual(self.c5_new.class_teacher_id, self.t1.id)
        copied = TeacherSubjectDetails.objects.get(classroom=self.c5_new)
        self.assertEqual((copied.teacher_id, copied.academic_year), (self.t2.id, NEW))

        self.t1.refresh_from_db()
        self.assertEqual((self.t1.no_sick_leave, self.t1.no_casual_leave, self.t1.no_paid_leave), (10, 8, 8))  # 5 + min(6, 3)
        closing = TeacherLeaveBalance.objects.get(teacher=self.t1, academic_year=OLD)
        opening = TeacherLeaveBalance.objects.get(teacher=self.t1, academic_year=NEW)
        self.assertEqual((closing.closing_paid_leave, opening.opening_paid_leave), (6, 8))

        self.assertEqual(teacher_paymentDetails.objects.get(teacher=self.t1, year=2026).basic_salary, 30000)
        self.assertTrue(teacher_paymentDetails.objects.filter(teacher=self.t1, year=2025).exists())

    def test_running_twice_changes_nothing_more(self):
        self.rollover()
        teacherProfile.objects.filter(pk=self.t1.pk).update(no_paid_leave=1)   # some leave used in the new year
        res = self.rollover()
        self.assertEqual(res.status_code, 200)
        self.assertIn(self.t1.id, res.data['data']['teachers_already_rolled_over'])
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.no_paid_leave, 1)
        self.assertEqual(TeacherSubjectDetails.objects.filter(classroom=self.c5_new).count(), 1)
        self.assertEqual(teacher_paymentDetails.objects.filter(teacher=self.t1, year=2026).count(), 1)

    def test_needs_next_year_classrooms(self):
        self.c5_new.delete()
        self.assertEqual(self.rollover().status_code, 400)

    def test_only_admins(self):
        self.login_as('t1', 'Teach@12345')
        res = self.client.post('/teacher_profile/year_rollover/', self.body, format='json')
        self.assertEqual(res.status_code, 403)

    def test_leave_history_endpoint(self):
        self.rollover()
        res = self.client.post('/teacher_profile/leave_history/', {'teacher_id': self.t1.id}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual([r['academic_year'] for r in res.data['data']], [NEW, OLD])

    def test_salary_one_record_per_year(self):
        self.login_as('adm', 'Admin@12345')
        url = '/teacher_profile/teacher_payment/create/'
        res = self.client.post(url, {'teacher': self.t1.id, 'year': 2025, 'basic_salary': 1}, format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post(url, {'teacher': self.t1.id, 'year': 2027, 'basic_salary': 1}, format='json')
        self.assertEqual(res.status_code, 201, res.data)


class ProfileActiveControlsLoginTests(TestCase):

    def test_inactive_teacher_cannot_log_in(self):
        school = make_school()
        teacher = make_teacher(school, username='gone', password='Teach@12345')
        teacher.is_active = False
        teacher.save()
        res = self.client.post('/teacher_profile/teacher_login/', {'username': 'gone', 'password': 'Teach@12345'},
                               content_type='application/json')
        self.assertEqual(res.status_code, 403)
        teacher.is_active = True
        teacher.save()
        res = self.client.post('/teacher_profile/teacher_login/', {'username': 'gone', 'password': 'Teach@12345'},
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
