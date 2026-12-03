"""
Batch 8 - academic years, year-wise classrooms, yearly enrollment, promotion workflow,
closed-year locking, migrations' data helpers.
"""
import importlib
from datetime import date

from django.apps import apps as django_apps
from django.test import TestCase

from accounts.models import User
from marksheet.models import AcademicYear, AcademicYearStatusChange, ExamMaster, ExamSubject, MarksEntry
from school_classroom.models import Classroom
from school_homework.models import SubjectMaster
from student_profile.models import StudentEnrollment, StudentProfile, StudentPromotionHistory

from .helpers import (BaseAPITestCase, make_admin, make_classroom, make_school, make_student, make_superadmin,
                      make_teacher)

Y1, Y2, Y3 = '2025-2026', '2026-2027', '2027-2028'


def make_year(school, label, status='OPEN', current=False, dates=True):
    start = int(label[:4])
    return AcademicYear.objects.create(
        school=school, year_range=label, status=status, is_current=current,
        start_date=date(start, 6, 1) if dates else None, end_date=date(start + 1, 5, 31) if dates else None)


class Batch8Base(BaseAPITestCase):
    """Two schools; school A has 2025-2026 (current) and 2026-2027, classes 5A (old) and 6A / 5A (new)."""

    def setUp(self):
        super().setUp()
        self.school = make_school()
        self.other_school = make_school()
        self.admin = make_admin(self.school, username='adm', password='Admin@12345')
        self.other_admin = make_admin(self.other_school, username='adm2', password='Admin@12345')
        self.root = make_superadmin(username='root', password='Root@12345')
        self.teacher = make_teacher(self.school, username='ct', password='Teach@12345')
        self.y1 = make_year(self.school, Y1, current=True)
        self.y2 = make_year(self.school, Y2)
        self.c5_old = make_classroom(self.school, '5', 'A', academic_year=Y1)
        self.c5_old.class_teacher = self.teacher
        self.c5_old.save()
        self.c6_new = make_classroom(self.school, '6', 'A', academic_year=Y2)
        self.c5_new = make_classroom(self.school, '5', 'A', academic_year=Y2)
        self.s1 = self.student('s1', 'Apte', '400000000001')
        self.s2 = self.student('s2', 'Zade', '400000000002')

    def student(self, username, last_name, aadhar, classroom=None, enroll=True):
        room = classroom or self.c5_old
        s = make_student(self.school, username=username, classroom=room, aadhar=aadhar)
        StudentProfile.objects.filter(pk=s.pk).update(last_name=last_name, standard=room.standard,
                                                      division=room.division, academic_year=room.academic_year,
                                                      register_no=f'REG-{username}')
        s.refresh_from_db()
        if enroll:
            StudentEnrollment.objects.create(school=self.school, student=s, academic_year=room.academic_year,
                                             classroom=room, standard=room.standard, division=room.division,
                                             roll_number='', status='ENROLLED')
        return s

    def post(self, url, body, user=('adm', 'Admin@12345')):
        if user:
            self.login_as(*user)
        return self.client.post(url, body, format='json')


# ---------------------------------------------------------------------------
class AcademicYearLifecycleTests(Batch8Base):

    def test_admin_creates_year_for_own_school(self):
        res = self.post('/marksheet/year_create/', {'year_range': '2027-2028', 'start_date': '2027-06-01',
                                                    'end_date': '2028-05-31', 'description': 'AY 2027-2028'})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['status'], 'success')
        self.assertEqual(res.data['data']['school'], self.school.id)
        self.assertEqual(res.data['data']['status'], 'OPEN')
        self.assertEqual(res.data['data']['created_by'], self.admin.pk)
        year = AcademicYear.objects.get(pk=res.data['data']['id'])
        self.assertTrue(AcademicYearStatusChange.objects.filter(academic_year=year, action='CREATE').exists())

    def test_versioned_url_works_too(self):
        res = self.post('/api/v1/marksheet/year_create/', {'year_range': '2027-28'})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['year_range'], '2027-2028')

    def test_duplicate_year_is_refused_in_any_format(self):
        for label in (Y2, '2026-27'):
            res = self.post('/marksheet/year_create/', {'year_range': label})
            self.assertEqual(res.status_code, 409, res.data)
            self.assertIn('year_range', res.data['errors'])
        self.assertEqual(AcademicYear.objects.filter(school=self.school, year_range=Y2).count(), 1)

    def test_same_label_allowed_in_another_school(self):
        res = self.post('/marksheet/year_create/', {'year_range': Y2}, user=('adm2', 'Admin@12345'))
        self.assertEqual(res.status_code, 201, res.data)

    def test_superadmin_must_name_the_school(self):
        res = self.post('/marksheet/year_create/', {'year_range': Y3}, user=('root', 'Root@12345'))
        self.assertEqual(res.status_code, 400)
        self.assertIn('school_id', res.data['errors'])
        res = self.post('/marksheet/year_create/', {'year_range': Y3, 'school_id': self.other_school.id},
                        user=None)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['school'], self.other_school.id)

    def test_admin_cannot_create_for_another_school(self):
        res = self.post('/marksheet/year_create/', {'year_range': Y3, 'school_id': self.other_school.id})
        self.assertEqual(res.status_code, 403)

    def test_format_and_date_validation(self):
        cases = [
            ({'year_range': '2026'}, 'year_range'),
            ({'year_range': '2026-2028'}, 'year_range'),
            ({'year_range': Y3, 'start_date': '2027-06-01'}, 'end_date'),
            ({'year_range': Y3, 'start_date': '2028-05-31', 'end_date': '2027-06-01'}, 'end_date'),
            ({'year_range': Y3, 'start_date': '2030-06-01', 'end_date': '2031-05-31'}, 'start_date'),
            ({'year_range': Y3, 'start_date': '2027-05-01', 'end_date': '2028-04-30'}, 'start_date'),  # overlaps Y2
        ]
        self.login_as('adm', 'Admin@12345')
        for body, field in cases:
            res = self.client.post('/marksheet/year_create/', body, format='json')
            self.assertEqual(res.status_code, 400, (body, res.data))
            self.assertEqual(res.data['msg'], 'Validation failed.')
            self.assertIn(field, res.data['errors'], (body, res.data))

    def test_historical_year_without_dates_is_allowed(self):
        res = self.post('/marksheet/year_create/', {'year_range': '2016-2017', 'description': 'Old records'})
        self.assertEqual(res.status_code, 201, res.data)

    def test_one_current_year_per_school(self):
        res = self.post('/marksheet/year_set_current/', {'id': self.y2.id})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(AcademicYear.objects.filter(school=self.school, is_current=True).count(), 1)
        self.y1.refresh_from_db()
        self.assertFalse(self.y1.is_current)
        res = self.client.post('/marksheet/year_current/', {}, format='json')
        self.assertEqual(res.data['data']['id'], self.y2.id)

    def test_only_open_year_can_be_current(self):
        draft = make_year(self.school, Y3, status='DRAFT')
        res = self.post('/marksheet/year_set_current/', {'id': draft.id})
        self.assertEqual(res.status_code, 409)
        self.assertEqual(self.client.post('/marksheet/year_open/', {'id': draft.id}, format='json').status_code, 200)
        self.assertEqual(self.client.post('/marksheet/year_set_current/', {'id': draft.id},
                                          format='json').status_code, 200)

    def test_invalid_transitions(self):
        self.login_as('adm', 'Admin@12345')
        self.assertEqual(self.client.post('/marksheet/year_archive/', {'id': self.y2.id},
                                          format='json').status_code, 409)   # OPEN -> ARCHIVED
        self.assertEqual(self.client.post('/marksheet/year_open/', {'id': self.y2.id},
                                          format='json').status_code, 409)   # already OPEN

    def test_status_cannot_be_changed_through_update(self):
        res = self.post('/marksheet/year_update/', {'id': self.y2.id, 'status': 'CLOSED'})
        self.assertEqual(res.status_code, 400)
        self.assertIn('status', res.data['errors'])

    def test_close_needs_confirmation_and_decisions(self):
        res = self.post('/marksheet/year_close/', {'id': self.y1.id})
        self.assertEqual(res.status_code, 400)
        self.assertIn('confirm', res.data['errors'])
        self.assertEqual(res.data['data']['summary']['pending_decisions'], 2)
        res = self.client.post('/marksheet/year_close/', {'id': self.y1.id, 'confirm': True}, format='json')
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.data['data']['summary']['total_enrolled'], 2)
        self.y1.refresh_from_db()
        self.assertEqual(self.y1.status, 'OPEN')

    def test_close_archive_and_reopen(self):
        StudentEnrollment.objects.filter(school=self.school).update(status='LEFT')
        res = self.post('/marksheet/year_close/', {'id': self.y1.id, 'confirm': True, 'reason': 'Year end'})
        self.assertEqual(res.status_code, 200, res.data)
        self.y1.refresh_from_db()
        self.assertEqual((self.y1.status, self.y1.is_current, self.y1.closed_by_id), ('CLOSED', False, self.admin.pk))
        self.assertIsNotNone(self.y1.closed_at)
        # admins cannot reopen; the super admin can, with a reason
        self.assertEqual(self.client.post('/marksheet/year_reopen/', {'id': self.y1.id, 'reason': 'Fix a mark entry'},
                                          format='json').status_code, 403)
        self.login_as('root', 'Root@12345')
        self.assertEqual(self.client.post('/marksheet/year_reopen/', {'id': self.y1.id}, format='json').status_code,
                         400)
        res = self.client.post('/marksheet/year_reopen/', {'id': self.y1.id, 'reason': 'Correct a marks entry (ticket 42)'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(AcademicYearStatusChange.objects.filter(academic_year=self.y1, action='REOPEN',
                                                                reason__contains='ticket 42').exists())
        self.login_as('adm', 'Admin@12345')
        self.client.post('/marksheet/year_close/', {'id': self.y1.id, 'confirm': True}, format='json')
        res = self.client.post('/marksheet/year_archive/', {'id': self.y1.id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['status'], 'ARCHIVED')

    def test_pending_marks_must_be_acknowledged(self):
        subject = SubjectMaster.objects.create(school=self.school, name='Maths', code='M')
        exam = ExamMaster.objects.create(school=self.school, name='Final', year=self.y1, start_date='2026-03-01',
                                         end_date='2026-03-10')
        ExamSubject.objects.create(school=self.school, exam=exam, classroom=self.c5_old, name='Maths',
                                   total_marks=100)
        StudentEnrollment.objects.filter(school=self.school).update(status='PROMOTED')
        res = self.post('/marksheet/year_close/', {'id': self.y1.id, 'confirm': True})
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.data['data']['summary']['pending_exam_records'], 2)
        res = self.client.post('/marksheet/year_close/', {'id': self.y1.id, 'confirm': True,
                                                          'acknowledge_pending_exam_records': True}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(subject.name, 'Maths')

    def test_summary(self):
        res = self.post('/marksheet/year_summary/', {'id': self.y1.id})
        self.assertEqual(res.status_code, 200, res.data)
        summary = res.data['data']['summary']
        self.assertEqual((summary['total_enrolled'], summary['total_classrooms'], summary['pending_decisions']),
                         (2, 1, 2))
        self.login_as('ct', 'Teach@12345')   # teachers may view year information
        self.assertEqual(self.client.post('/marksheet/year_summary/', {'id': self.y1.id},
                                          format='json').status_code, 200)

    def test_other_school_year_is_forbidden(self):
        foreign = make_year(self.other_school, Y1)
        for url in ('/marksheet/year_summary/', '/marksheet/year_close/', '/marksheet/year_update/'):
            res = self.post(url, {'id': foreign.id, 'confirm': True})
            self.assertIn(res.status_code, (403, 404), (url, res.data))
        foreign.refresh_from_db()
        self.assertEqual(foreign.status, 'OPEN')

    def test_teacher_student_driver_cannot_change_years(self):
        self.login_as('ct', 'Teach@12345')
        for url in ('/marksheet/year_create/', '/marksheet/year_close/', '/marksheet/year_set_current/'):
            self.assertEqual(self.client.post(url, {'id': self.y2.id, 'year_range': Y3},
                                              format='json').status_code, 403, url)

    def test_current_year_cannot_be_soft_deleted(self):
        res = self.post('/marksheet/year_delete/', {'id': self.y1.id})
        self.assertEqual(res.status_code, 409)
        res = self.client.post('/marksheet/year_delete/', {'id': self.y2.id}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(AcademicYear.objects.filter(pk=self.y2.pk).exists())   # never removed

    def test_year_list_keeps_its_shape(self):
        res = self.post('/marksheet/year_retrieveAll/', {})
        self.assertEqual(res.status_code, 200)
        self.assertIsInstance(res.data['data'], list)
        self.assertEqual({y['year_range'] for y in res.data['data']}, {Y1, Y2})


# ---------------------------------------------------------------------------
class ClosedYearLockTests(Batch8Base):

    def close_y1(self):
        AcademicYear.objects.filter(pk=self.y1.pk).update(status='CLOSED', is_current=False)

    def test_legacy_classroom_update_is_refused_and_rolled_back(self):
        self.close_y1()
        res = self.post('/school_class/update_classroom/', {'id': self.c5_old.id, 'total_students': 99})
        self.assertEqual(res.status_code, 409)
        self.c5_old.refresh_from_db()
        self.assertEqual(self.c5_old.total_students, 40)

    def test_marks_of_a_closed_year_cannot_change(self):
        subject = SubjectMaster.objects.create(school=self.school, name='Maths', code='M')
        exam = ExamMaster.objects.create(school=self.school, name='Final', year=self.y1, start_date='2026-03-01',
                                         end_date='2026-03-10')
        exam_subject = ExamSubject.objects.create(school=self.school, exam=exam, classroom=self.c5_old,
                                                  name='Final Maths', total_marks=100)
        self.close_y1()
        res = self.post('/marksheet/marksheet_update/', {'exam_id': exam.id, 'marks_data': [{
            'student_id': self.s1.id,
            'subjects': [{'exam_subject_id': exam_subject.id, 'subject_id': subject.id, 'marks_obtained': 70}],
        }]})
        self.assertEqual(res.status_code, 409, res.content)
        self.assertFalse(MarksEntry.objects.filter(student=self.s1).exists())

    def test_enrollment_of_a_closed_year_cannot_change(self):
        self.close_y1()
        row = StudentEnrollment.objects.get(student=self.s1, academic_year=Y1)
        res = self.post('/student_prof/enrollment/update/', {'id': row.id, 'roll_number': '9'})
        self.assertEqual(res.status_code, 409)
        res = self.client.post('/school_class/year/create/', {'academic_year_id': self.y1.id, 'standard': '7',
                                                              'division': 'A'}, format='json')
        self.assertEqual(res.status_code, 409)

    def test_closed_year_marks_survive_student_deletion_attempt(self):
        subject = SubjectMaster.objects.create(school=self.school, name='Maths', code='M')
        exam = ExamMaster.objects.create(school=self.school, name='Final', year=self.y1, start_date='2026-03-01',
                                         end_date='2026-03-10')
        exam_subject = ExamSubject.objects.create(school=self.school, exam=exam, classroom=self.c5_old,
                                                  name='Final Maths', total_marks=100)
        MarksEntry.objects.create(school=self.school, student=self.s1, exam_subject=exam_subject,
                                  subject=subject, marks_obtained=80)
        self.close_y1()
        from django.db import transaction

        from school_attendance.closed_year import ClosedAcademicYearError
        with self.assertRaises(ClosedAcademicYearError):
            with transaction.atomic():
                self.s1.delete()
        self.assertTrue(MarksEntry.objects.filter(student=self.s1).exists())

    def test_open_year_still_writable(self):
        res = self.post('/school_class/update_classroom/', {'id': self.c6_new.id, 'total_students': 30})
        self.assertEqual(res.status_code, 200, res.data)


# ---------------------------------------------------------------------------
class YearClassroomTests(Batch8Base):

    def test_year_fk_is_filled_from_the_text(self):
        self.assertEqual(self.c5_old.academic_year_ref_id, self.y1.id)
        self.assertEqual(self.c6_new.academic_year_ref_id, self.y2.id)
        room = Classroom.objects.create(school=self.school, academic_year='2026-27', standard='7', division='A',
                                        total_students=1)
        self.assertEqual((room.academic_year, room.academic_year_ref_id), (Y2, self.y2.id))

    def test_create_year_classroom(self):
        res = self.post('/school_class/year/create/', {'academic_year_id': self.y2.id, 'standard': '7',
                                                       'division': 'B', 'class_teacher_id': self.teacher.id})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data['data']['academic_year'], res.data['data']['academic_year_id']), (Y2, self.y2.id))
        res = self.client.post('/school_class/year/create/', {'academic_year_id': self.y2.id, 'standard': '7',
                                                              'division': 'b'}, format='json')
        self.assertEqual(res.status_code, 409)
        self.assertIn('division', res.data['errors'])

    def test_same_class_in_another_year_is_fine_but_not_twice_in_one_year(self):
        res = self.post('/school_class/create_classroom/', {'school': self.school.id, 'academic_year': '2025-26',
                                                            'standard': '5', 'division': 'A', 'total_students': 1})
        self.assertEqual(res.status_code, 400)   # 5A already exists in 2025-2026
        res = self.client.post('/school_class/update_classroom/', {'id': self.c6_new.id, 'standard': '5'},
                               format='json')
        self.assertEqual(res.status_code, 400)   # would duplicate 5A 2026-2027
        self.assertEqual(Classroom.objects.filter(school=self.school, standard='5', division='A').count(), 2)

    def test_teacher_from_another_school_is_refused(self):
        foreign_teacher = make_teacher(self.other_school, username='ft', password='Teach@12345')
        res = self.post('/school_class/year/create/', {'academic_year_id': self.y2.id, 'standard': '8',
                                                       'division': 'A', 'class_teacher_id': foreign_teacher.id})
        self.assertEqual(res.status_code, 400)
        self.assertIn('class_teacher_id', res.data['errors'])

    def test_copy_previous_year(self):
        make_classroom(self.school, '5', 'B', academic_year=Y1)
        y3 = make_year(self.school, Y3)
        body = {'source_academic_year_id': self.y1.id, 'target_academic_year_id': y3.id, 'copy_class_teacher': True}
        res = self.post('/school_class/year/copy_previous/', body)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(len(res.data['data']['created']), 2)
        copied = Classroom.objects.get(school=self.school, academic_year=Y3, standard='5', division='A')
        self.assertEqual((copied.class_teacher_id, copied.academic_year_ref_id), (self.teacher.id, y3.id))
        res = self.client.post('/school_class/year/copy_previous/', body, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual((len(res.data['data']['created']), len(res.data['data']['skipped'])), (0, 2))

    def test_lists_standards_divisions_counts(self):
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/school_class/year/list/', {'academic_year_id': self.y2.id, 'page_size': 1},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['pagination']['count'], 2)
        self.assertEqual(len(res.data['data']['results']), 1)
        res = self.client.post('/school_class/year/standards/', {'academic_year_id': self.y2.id}, format='json')
        self.assertEqual(res.data['data']['standards'], ['5', '6'])
        res = self.client.post('/school_class/year/divisions/', {'academic_year_id': self.y2.id, 'standard': '6'},
                               format='json')
        self.assertEqual(res.data['data']['divisions'], ['A'])
        res = self.client.post('/school_class/year/student_count/', {'academic_year_id': self.y1.id}, format='json')
        self.assertEqual(res.data['data']['total_enrolled'], 2)

    def test_teacher_sees_only_assigned_classrooms(self):
        res = self.post('/school_class/year/list/', {'academic_year_id': self.y1.id}, user=('ct', 'Teach@12345'))
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([r['id'] for r in res.data['data']['results']], [self.c5_old.id])
        res = self.client.post('/school_class/year/list/', {'academic_year_id': self.y2.id}, format='json')
        self.assertEqual(res.data['data']['results'], [])
        self.assertEqual(self.client.post('/school_class/year/create/', {
            'academic_year_id': self.y2.id, 'standard': '9', 'division': 'A'}, format='json').status_code, 403)


# ---------------------------------------------------------------------------
class EnrollmentTests(Batch8Base):

    def setUp(self):
        super().setUp()
        self.newbie = self.student('newbie', 'More', '400000000003', classroom=self.c6_new, enroll=False)

    def test_create_and_duplicates(self):
        body = {'student_id': self.newbie.id, 'academic_year_id': self.y2.id, 'classroom_id': self.c6_new.id,
                'enrollment_date': '2026-06-01'}
        res = self.post('/student_prof/enrollment/create/', body)
        self.assertEqual(res.status_code, 201, res.data)
        data = res.data['data']
        self.assertEqual((data['enrollment_status'], data['academic_year_id'], data['roll_number']),
                         ('ENROLLED', self.y2.id, '001'))
        self.assertNotIn('aadhar_card_number', data)
        self.assertEqual(self.client.post('/student_prof/enrollment/create/', body, format='json').status_code, 409)

    def test_roll_number_unique_in_classroom(self):
        other = self.student('other', 'Bhat', '400000000004', classroom=self.c6_new, enroll=False)
        self.post('/student_prof/enrollment/create/', {'student_id': self.newbie.id, 'academic_year_id': self.y2.id,
                                                       'classroom_id': self.c6_new.id, 'roll_number': '7'})
        res = self.client.post('/student_prof/enrollment/create/', {
            'student_id': other.id, 'academic_year_id': self.y2.id, 'classroom_id': self.c6_new.id,
            'roll_number': '007'}, format='json')
        self.assertEqual(res.status_code, 409)
        self.assertIn('roll_number', res.data['errors'])

    def test_classroom_must_belong_to_the_year_and_school(self):
        res = self.post('/student_prof/enrollment/create/', {'student_id': self.newbie.id,
                                                             'academic_year_id': self.y2.id,
                                                             'classroom_id': self.c5_old.id})
        self.assertEqual(res.status_code, 400)
        self.assertIn('classroom_id', res.data['errors'])
        foreign_room = make_classroom(self.other_school, '6', 'A', academic_year=Y2)
        res = self.client.post('/student_prof/enrollment/create/', {
            'student_id': self.newbie.id, 'academic_year_id': self.y2.id, 'classroom_id': foreign_room.id},
            format='json')
        self.assertEqual(res.status_code, 403)

    def test_list_filters_and_pagination(self):
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/student_prof/enrollment/list/', {'academic_year_id': self.y1.id, 'page_size': 1},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['pagination']['count'], 2)
        self.assertEqual(len(res.data['data']['results']), 1)
        res = self.client.post('/student_prof/enrollment/list/', {'search': 'zade'}, format='json')
        self.assertEqual([r['student'] for r in res.data['data']['results']], [self.s2.id])
        res = self.client.post('/student_prof/enrollment/list/', {'enrollment_status': 'PROMOTED'}, format='json')
        self.assertEqual(res.data['data']['results'], [])

    def test_other_school_admin_sees_nothing(self):
        res = self.post('/student_prof/enrollment/list/', {}, user=('adm2', 'Admin@12345'))
        self.assertEqual(res.data['data']['results'], [])
        row = StudentEnrollment.objects.filter(student=self.s1).first()
        self.assertEqual(self.client.post('/student_prof/enrollment/retrieve/', {'id': row.id},
                                          format='json').status_code, 403)

    def test_bulk_create_is_all_or_nothing(self):
        other = self.student('other', 'Bhat', '400000000004', classroom=self.c6_new, enroll=False)
        body = {'academic_year_id': self.y2.id, 'classroom_id': self.c6_new.id,
                'student_ids': [self.newbie.id, other.id, 999999]}
        res = self.post('/student_prof/enrollment/bulk-create/', body)
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn('999999', res.data['errors'])
        self.assertFalse(StudentEnrollment.objects.filter(academic_year=Y2).exists())
        body['student_ids'] = [self.newbie.id, other.id]
        res = self.client.post('/student_prof/enrollment/bulk-create/', body, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        rolls = sorted(StudentEnrollment.objects.filter(academic_year=Y2).values_list('roll_number', flat=True))
        self.assertEqual(rolls, ['001', '002'])
        res = self.client.post('/student_prof/enrollment/bulk-create/', body, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data['data']['already_enrolled']), 2)

    def test_transfer_division(self):
        c5b = make_classroom(self.school, '5', 'B', academic_year=Y1)
        row = StudentEnrollment.objects.get(student=self.s1, academic_year=Y1)
        res = self.post('/student_prof/enrollment/transfer-division/', {'enrollment_id': row.id,
                                                                        'to_classroom_id': c5b.id})
        self.assertEqual(res.status_code, 200, res.data)
        row.refresh_from_db()
        self.s1.refresh_from_db()
        self.assertEqual((row.classroom_id, row.division, self.s1.classroom_id), (c5b.id, 'B', c5b.id))
        res = self.client.post('/student_prof/enrollment/transfer-division/', {'enrollment_id': row.id,
                                                                               'to_classroom_id': self.c6_new.id},
                               format='json')
        self.assertEqual(res.status_code, 400)   # another standard and another year

    def test_history_and_current_for_the_student_only(self):
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/student_prof/enrollment/history/', {'student_id': self.s1.id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([r['academic_year'] for r in res.data['data']['enrollments']], [Y1])
        res = self.client.post('/student_prof/enrollment/current/', {'student_id': self.s1.id}, format='json')
        self.assertEqual(res.data['data']['academic_year_id'], self.y1.id)
        res = self.client.post('/student_prof/enrollment/history/', {'student_id': self.s2.id}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_teacher_reads_only_assigned_classes(self):
        res = self.post('/student_prof/enrollment/list/', {}, user=('ct', 'Teach@12345'))
        self.assertEqual(res.data['data']['pagination']['count'], 2)
        res = self.client.post('/student_prof/enrollment/history/', {'student_id': self.newbie.id}, format='json')
        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.client.post('/student_prof/enrollment/create/', {
            'student_id': self.newbie.id, 'academic_year_id': self.y2.id, 'classroom_id': self.c6_new.id},
            format='json').status_code, 403)


# ---------------------------------------------------------------------------
class PromotionTests(Batch8Base):

    def body(self, student, **extra):
        return {'student_id': student.id, 'from_academic_year_id': self.y1.id, 'to_academic_year_id': self.y2.id,
                'from_classroom_id': self.c5_old.id, 'to_classroom_id': self.c6_new.id,
                'promotion_type': 'PROMOTE', **extra}

    def add_results(self, students):
        subject = SubjectMaster.objects.create(school=self.school, name='Maths', code='M')
        exam = ExamMaster.objects.create(school=self.school, name='Final', year=self.y1, start_date='2026-03-01',
                                         end_date='2026-03-10')
        exam_subject = ExamSubject.objects.create(school=self.school, exam=exam, classroom=self.c5_old,
                                                  name='Final Maths', total_marks=100)
        for s in students:
            MarksEntry.objects.create(school=self.school, student=s, exam_subject=exam_subject, subject=subject,
                                      marks_obtained=75)

    def test_no_automatic_pass_without_results_or_decision(self):
        res = self.post('/student_prof/promotion/create/', self.body(self.s1))
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn('decision_basis', res.data['errors'])
        res = self.client.post('/student_prof/promotion/create/',
                               self.body(self.s1, decision_basis='AUTHORIZED_DECISION'), format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('remarks', res.data['errors'])
        self.assertFalse(StudentPromotionHistory.objects.exists())

    def test_promote_with_verified_results(self):
        self.add_results([self.s1])
        res = self.post('/student_prof/promotion/create/', self.body(self.s1))
        self.assertEqual(res.status_code, 201, res.data)
        promotion = res.data['data']['promotion']
        self.assertEqual((promotion['promotion_type'], promotion['decision_basis']), ('PROMOTE', 'RESULTS_VERIFIED'))
        old = StudentEnrollment.objects.get(student=self.s1, academic_year=Y1)
        new = StudentEnrollment.objects.get(student=self.s1, academic_year=Y2)
        self.assertEqual((old.status, new.status, new.previous_enrollment_id, new.classroom_id),
                         ('PROMOTED', 'ENROLLED', old.id, self.c6_new.id))
        self.s1.refresh_from_db()
        self.assertEqual((self.s1.classroom_id, self.s1.standard, self.s1.academic_year), (self.c6_new.id, '6', Y2))
        self.assertTrue(MarksEntry.objects.filter(student=self.s1, exam_subject__classroom=self.c5_old).exists())

    def test_idempotent_and_conflicting_repeats(self):
        body = self.body(self.s1, decision_basis='AUTHORIZED_DECISION', remarks='Result meeting 2026-04-10')
        self.assertEqual(self.post('/student_prof/promotion/create/', body).status_code, 201)
        res = self.client.post('/student_prof/promotion/create/', body, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['data']['already_processed'])
        self.assertEqual(StudentPromotionHistory.objects.filter(student=self.s1).count(), 1)
        self.assertEqual(StudentEnrollment.objects.filter(student=self.s1, academic_year=Y2).count(), 1)
        res = self.client.post('/student_prof/promotion/create/',
                               {**body, 'promotion_type': 'REPEAT', 'to_classroom_id': self.c5_new.id}, format='json')
        self.assertEqual(res.status_code, 409, res.data)

    def test_target_year_must_be_later_and_class_consistent(self):
        old = make_year(self.school, '2024-2025')
        old_room = make_classroom(self.school, '6', 'A', academic_year='2024-2025')
        body = self.body(self.s1, to_academic_year_id=old.id, to_classroom_id=old_room.id,
                         decision_basis='AUTHORIZED_DECISION', remarks='x')
        res = self.post('/student_prof/promotion/create/', body)
        self.assertEqual(res.status_code, 400)
        self.assertIn('to_academic_year_id', res.data['errors'])
        res = self.client.post('/student_prof/promotion/create/', self.body(
            self.s1, to_classroom_id=self.c5_new.id, decision_basis='AUTHORIZED_DECISION', remarks='x'),
            format='json')
        self.assertEqual(res.status_code, 400)   # PROMOTE into the same standard
        res = self.client.post('/student_prof/promotion/create/', self.body(
            self.s1, to_classroom_id=self.c5_old.id, decision_basis='AUTHORIZED_DECISION', remarks='x'),
            format='json')
        self.assertEqual(res.status_code, 400)   # target classroom of the source year

    def test_leave_keeps_history_and_turns_login_off(self):
        res = self.post('/student_prof/promotion/create/', {
            'student_id': self.s2.id, 'from_academic_year_id': self.y1.id, 'promotion_type': 'LEAVE',
            'remarks': 'Family moved to Nagpur'})
        self.assertEqual(res.status_code, 201, res.data)
        self.s2.refresh_from_db()
        self.assertFalse(self.s2.is_active)
        self.assertFalse(User.objects.get(pk=self.s2.user_id).is_active)
        self.assertEqual(StudentEnrollment.objects.get(student=self.s2, academic_year=Y1).status, 'LEFT')
        self.assertTrue(StudentProfile.objects.filter(pk=self.s2.pk).exists())   # never deleted

    def test_preview_writes_nothing(self):
        res = self.post('/student_prof/promotion/preview/', {
            'from_classroom_id': self.c5_old.id, 'to_classroom_id': self.c6_new.id,
            'decision_basis': 'AUTHORIZED_DECISION', 'remarks': 'Result meeting'})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['data']['valid'], res.data['data']['by_type']['PROMOTE']), (2, 2))
        self.assertFalse(StudentPromotionHistory.objects.exists())
        self.assertFalse(StudentEnrollment.objects.filter(academic_year=Y2).exists())

    def test_bulk_is_all_or_nothing(self):
        body = {'from_academic_year_id': self.y1.id, 'to_academic_year_id': self.y2.id,
                'promotion_type': 'PROMOTE', 'to_classroom_id': self.c6_new.id,
                'decision_basis': 'AUTHORIZED_DECISION', 'remarks': 'Result meeting',
                'students': [{'student_id': self.s1.id},
                             {'student_id': self.s2.id, 'promotion_type': 'REPEAT', 'to_classroom_id': self.c6_new.id}]}
        res = self.post('/student_prof/promotion/bulk/', body)
        self.assertEqual(res.status_code, 400, res.data)   # REPEAT into standard 6 is wrong
        self.assertFalse(StudentPromotionHistory.objects.exists())
        body['students'][1]['to_classroom_id'] = self.c5_new.id
        res = self.client.post('/student_prof/promotion/bulk/', body, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['data']['result']['promote'], res.data['data']['result']['repeat']),
                         ([self.s1.id], [self.s2.id]))
        self.assertEqual(StudentEnrollment.objects.get(student=self.s2, academic_year=Y1).status, 'REPEATED')

    def test_whole_classroom_with_legacy_student_and_renumbering(self):
        legacy = self.student('legacy', 'Kale', '400000000005', enroll=False)   # no history row yet
        body = {'from_classroom_id': self.c5_old.id, 'to_classroom_id': self.c6_new.id,
                'leave_student_ids': [legacy.id], 'decision_basis': 'AUTHORIZED_DECISION',
                'remarks': 'Annual result meeting', 'roll_number_type': 'surname'}
        res = self.post('/student_prof/promotion/classroom/', body)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(sorted(res.data['data']['result']['promote']), sorted([self.s1.id, self.s2.id]))
        self.assertEqual(StudentEnrollment.objects.get(student=legacy, academic_year=Y1).status, 'LEFT')
        rolls = dict(StudentEnrollment.objects.filter(academic_year=Y2).values_list('student_id', 'roll_number'))
        self.assertEqual((rolls[self.s1.id], rolls[self.s2.id]), ('001', '002'))   # Apte, Zade
        res = self.client.post('/student_prof/promotion/classroom/', body, format='json')
        self.assertEqual(res.status_code, 200, res.data)   # idempotent
        self.assertEqual(StudentPromotionHistory.objects.count(), 3)
        # the closing summary is now clean
        res = self.client.post('/marksheet/year_close/', {'id': self.y1.id, 'confirm': True}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['summary']['promoted'], 2)

    def test_eligible_history_summary(self):
        self.login_as('adm', 'Admin@12345')
        res = self.client.post('/student_prof/promotion/eligible-students/', {'from_academic_year_id': self.y1.id},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['pagination']['count'], 2)
        self.assertEqual(res.data['data']['results'][0]['results']['status'], 'NO_EXAMS')
        self.client.post('/student_prof/promotion/create/', self.body(
            self.s1, decision_basis='AUTHORIZED_DECISION', remarks='Meeting'), format='json')
        res = self.client.post('/student_prof/promotion/history/', {'from_academic_year_id': self.y1.id},
                               format='json')
        self.assertEqual(res.data['data']['pagination']['count'], 1)
        res = self.client.post('/student_prof/promotion/summary/', {'from_academic_year_id': self.y1.id},
                               format='json')
        self.assertEqual((res.data['data']['pending_decisions'], res.data['data']['decisions']['PROMOTE']), (1, 1))
        # the student sees only their own promotions
        self.login_as('s2', 'Stud@12345')
        res = self.client.post('/student_prof/promotion/history/', {}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['data']['results'], [])

    def test_roles(self):
        body = self.body(self.s1, decision_basis='AUTHORIZED_DECISION', remarks='x')
        for user in (('ct', 'Teach@12345'), ('s1', 'Stud@12345'), ('adm2', 'Admin@12345')):
            self.login_as(*user)
            res = self.client.post('/student_prof/promotion/create/', body, format='json')
            self.assertEqual(res.status_code, 403, user)
        self.assertFalse(StudentPromotionHistory.objects.exists())

    def test_closed_source_year_cannot_be_promoted(self):
        AcademicYear.objects.filter(pk=self.y1.pk).update(status='CLOSED', is_current=False)
        res = self.post('/student_prof/promotion/create/', self.body(self.s1, decision_basis='AUTHORIZED_DECISION',
                                                                     remarks='x'))
        self.assertEqual(res.status_code, 400)
        self.assertIn('from_academic_year_id', res.data['errors'])

    def test_legacy_promote_also_records_history(self):
        res = self.post('/student_prof/promote/', {'from_classroom': self.c5_old.id, 'to_classroom': self.c6_new.id})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(StudentPromotionHistory.objects.filter(promotion_type='PROMOTE').count(), 2)
        new = StudentEnrollment.objects.get(student=self.s1, academic_year=Y2)
        self.assertEqual(new.previous_enrollment.academic_year, Y1)


# ---------------------------------------------------------------------------
class CascadeAndDataSafetyTests(Batch8Base):

    def test_admission_with_student_is_not_deleted(self):
        from student_addmission.models import Admission
        admission = Admission.objects.create(school=self.school, first_name='Asha', last_name='Apte',
                                             aadhar_card_number='600000000001',
                                             date_of_birth='2015-01-01')
        StudentProfile.objects.filter(pk=self.s1.pk).update(admission_form=admission)
        res = self.post('/student_addmission/admission_delete/', {'id': admission.id})
        self.assertEqual(res.status_code, 409, res.data)
        self.assertTrue(StudentProfile.objects.filter(pk=self.s1.pk).exists())
        self.assertTrue(Admission.objects.filter(pk=admission.pk).exists())

    def test_academic_year_with_exams_cannot_be_deleted(self):
        from django.db.models import ProtectedError
        ExamMaster.objects.create(school=self.school, name='Final', year=self.y2, start_date='2027-03-01',
                                  end_date='2027-03-10')
        with self.assertRaises(ProtectedError):
            self.y2.delete()


class MigrationHelperTests(TestCase):
    """The data steps of the hand-written migrations (run against the current models)."""

    def test_link_classrooms_and_enrollments_only_when_unique(self):
        school = make_school()
        year = make_year(school, Y1)
        room = make_classroom(school, '5', 'A', academic_year=Y1)
        unmatched = make_classroom(school, '6', 'A', academic_year='2030-2031')
        Classroom.all_objects.filter(pk=room.pk).update(academic_year_ref=None)
        link = importlib.import_module('school_classroom.migrations.0004_classroom_academic_year_ref')
        link.link_classrooms(django_apps, None)
        room.refresh_from_db()
        unmatched.refresh_from_db()
        self.assertEqual((room.academic_year_ref_id, unmatched.academic_year_ref_id), (year.id, None))

        student = make_student(school, username='m1', classroom=room, aadhar='500000000001')
        row = StudentEnrollment.objects.create(school=school, student=student, academic_year=Y1, classroom=room)
        StudentEnrollment.all_objects.filter(pk=row.pk).update(academic_year_ref=None)
        link = importlib.import_module('student_profile.migrations.0006_batch8_link_enrollment_years')
        link.link_enrollments(django_apps, None)
        row.refresh_from_db()
        self.assertEqual(row.academic_year_ref_id, year.id)

    def test_duplicate_checks_stop_with_ids(self):
        check = importlib.import_module('marksheet.migrations.0006_batch8_academic_year_unique')
        check.check_no_duplicate_years(django_apps, None)   # no duplicates: passes
        check = importlib.import_module('school_classroom.migrations.0005_classroom_unique_per_year')
        check.check_no_duplicate_classrooms(django_apps, None)

    def test_report_command_runs(self):
        from io import StringIO

        from django.core.management import call_command
        school = make_school()
        make_year(school, Y1)
        make_classroom(school, '5', 'A', academic_year='2031-2032')   # no such academic year
        out = StringIO()
        with self.assertRaises(SystemExit):
            call_command('academic_year_report', '--school', str(school.id), stdout=out)
        self.assertIn('not linked', out.getvalue())
