"""
Batch 6 - data correctness, automatic school scoping, opt-in pagination, indexes.
"""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from school_attendance.academic_year import normalize_year
from school_attendance.utils import current_school_id, set_current_school
from school_classroom.models import Classroom
from student_profile.models import StudentProfile
from student_profile.serializers import StudentProfileSerializerU

from .helpers import (BaseAPITestCase, make_admin, make_classroom, make_school, make_student,
                      make_superadmin)


class SchoolScopedManagerTests(TestCase):

    def setUp(self):
        self.a, self.b = make_school(), make_school()
        self.sa = make_student(self.a, username='sa', aadhar='100000000001')
        self.sb = make_student(self.b, username='sb', aadhar='100000000002')

    def tearDown(self):
        set_current_school(None)

    def test_outside_a_request_everything_is_visible(self):
        self.assertIsNone(current_school_id())
        self.assertEqual(StudentProfile.objects.filter(id__in=[self.sa.id, self.sb.id]).count(), 2)

    def test_scope_hides_other_school_but_all_objects_does_not(self):
        set_current_school(self.a.id)
        self.assertEqual(list(StudentProfile.objects.values_list('id', flat=True)), [self.sa.id])
        self.assertEqual(StudentProfile.all_objects.filter(id__in=[self.sa.id, self.sb.id]).count(), 2)

    def test_rows_without_school_stay_visible(self):
        set_current_school(self.a.id)
        orphan = Classroom.all_objects.create(school=None, academic_year='2025-2026', standard='1',
                                              division='A', total_students=1)
        self.assertTrue(Classroom.objects.filter(id=orphan.id).exists())


class ScopedApiTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.a, self.b = make_school(), make_school()
        make_admin(self.a, username='adm_a', password='Admin@12345')
        make_superadmin(username='root6', password='Root@12345')
        self.sb = make_student(self.b, username='sb', aadhar='200000000002')
        for i in range(3):
            make_student(self.a, username=f'sa{i}', aadhar=f'20000000001{i}')

    def test_admin_cannot_open_other_school_student(self):
        self.login_as('adm_a', 'Admin@12345')
        res = self.client.post('/student_prof/student_retrieve/',
                               {'student_id': self.sb.id, 'school_id': self.b.id}, format='json')
        self.assertIn(res.status_code, (403, 404))

    def test_superadmin_is_not_scoped(self):
        self.login_as('root6', 'Root@12345')
        res = self.client.post('/student_prof/student_retrieve/',
                               {'student_id': self.sb.id, 'school_id': self.b.id}, format='json')
        self.assertEqual(res.status_code, 200, getattr(res, 'data', res.content))

    def test_scope_is_reset_after_request(self):
        self.login_as('adm_a', 'Admin@12345')
        self.client.post('/student_prof/student_retrieveall/', {'school_id': self.a.id}, format='json')
        self.assertIsNone(current_school_id())

    def test_pagination_only_when_asked(self):
        self.login_as('adm_a', 'Admin@12345')
        plain = self.client.post('/student_prof/student_retrieveall/', {'school_id': self.a.id}, format='json')
        self.assertEqual(plain.status_code, 200)
        self.assertEqual(len(plain.data['data']), 3)
        self.assertNotIn('pagination', plain.data)

        paged = self.client.post('/student_prof/student_retrieveall/?page=2&page_size=2',
                                 {'school_id': self.a.id}, format='json')
        self.assertEqual(paged.status_code, 200)
        body = paged.json()
        self.assertEqual(len(body['data']), 1)
        self.assertEqual(body['pagination']['count'], 3)
        self.assertEqual(body['pagination']['total_pages'], 2)


class UniquenessTests(TestCase):

    def setUp(self):
        self.a, self.b = make_school(), make_school()
        self.room = make_classroom(self.a)
        self.s1 = make_student(self.a, username='u1', aadhar='300000000001', classroom=self.room,
                               roll_number='1', PEN_no='PEN1')
        self.s2 = make_student(self.a, username='u2', aadhar='300000000002', classroom=self.room, roll_number='2')
        self.other = make_student(self.b, username='u3', aadhar='300000000003')

    def errors_for(self, student, **data):
        ser = StudentProfileSerializerU(student, data=data, partial=True)
        ser.is_valid()
        return ser.errors

    def test_aadhaar_unique_within_school_only(self):
        self.assertIn('aadhar_card_number', self.errors_for(self.s2, aadhar_card_number='300000000001'))
        self.assertNotIn('aadhar_card_number', self.errors_for(self.other, aadhar_card_number='300000000001'))

    def test_roll_number_unique_in_class(self):
        self.assertIn('roll_number', self.errors_for(self.s2, roll_number='1'))
        self.assertNotIn('roll_number', self.errors_for(self.s2, roll_number='9'))

    def test_left_student_frees_roll_number(self):
        StudentProfile.all_objects.filter(id=self.s1.id).update(is_active=False)
        self.assertNotIn('roll_number', self.errors_for(self.s2, roll_number='1'))

    def test_pen_unique_across_schools(self):
        self.assertIn('PEN_no', self.errors_for(self.other, PEN_no='PEN1'))

    def test_same_value_on_own_record_is_fine(self):
        errors = self.errors_for(self.s1, aadhar_card_number='300000000001', roll_number='1', PEN_no='PEN1')
        for field in ('aadhar_card_number', 'roll_number', 'PEN_no'):
            self.assertNotIn(field, errors)


class AcademicYearFormatTests(TestCase):

    def test_normalize_year(self):
        for raw in ('2025-2026', '2025-26', '2025/26', '2025 - 2026', '2025/2026'):
            self.assertEqual(normalize_year(raw), '2025-2026', raw)
        self.assertEqual(normalize_year(''), '')

    def test_year_saved_in_one_format(self):
        school = make_school()
        room = Classroom.objects.create(school=school, academic_year='2025-26', standard='3', division='B',
                                        total_students=1)
        room.refresh_from_db()
        self.assertEqual(room.academic_year, '2025-2026')


class ModelFixTests(TestCase):

    def test_creator_is_optional(self):
        room = make_classroom(make_school())
        self.assertIsNone(room.created_by_id)

    def test_payment_tables_have_their_own_meta(self):
        from school_class_teacher.models import teacher_Payment_report, teacher_paymentDetails
        self.assertEqual(teacher_paymentDetails._meta.db_table, 'teacher_payment_details')
        self.assertEqual(teacher_Payment_report._meta.db_table, 'teacher_payment_report')

    def test_former_student_table_name(self):
        from student_profile.models import FormerStudentBonafide
        self.assertEqual(FormerStudentBonafide._meta.db_table, 'former_details')

    def test_aadhaar_no_longer_globally_unique(self):
        field = StudentProfile._meta.get_field('aadhar_card_number')
        self.assertFalse(field.unique)

    def test_indexes_declared(self):
        names = {tuple(i.fields) for i in StudentProfile._meta.indexes}
        self.assertIn(('school', 'standard', 'division'), names)
        self.assertIn(('classroom', 'roll_number'), names)


class CheckSchoolDataCommandTests(TestCase):

    def test_clean_data_passes(self):
        make_student(make_school(), username='c1', aadhar='400000000001')
        out = StringIO()
        call_command('check_school_data', stdout=out)
        self.assertIn('No duplicates found', out.getvalue())

    def test_duplicates_are_listed_and_fail(self):
        school = make_school()
        make_student(school, username='c2', aadhar='400000000009')
        make_student(school, username='c3', aadhar='400000000009')
        out = StringIO()
        with self.assertRaises(SystemExit):
            call_command('check_school_data', stdout=out)
        self.assertIn('400000000009', out.getvalue())

    def test_fix_years(self):
        school = make_school()
        room = make_classroom(school)
        Classroom.all_objects.filter(id=room.id).update(academic_year='2025-26')  # bypasses the save hook
        call_command('check_school_data', '--fix-years', stdout=StringIO())
        room.refresh_from_db()
        self.assertEqual(room.academic_year, '2025-2026')
