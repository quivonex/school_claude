from django.test import TestCase
from scripts.helpers import make_school, make_classroom, make_student
from school_attendance.academic_year import students_for_class, current_class_values


class ClassroomMappingTests(TestCase):
    def test_blank_legacy_fields_use_classroom_and_school(self):
        school, other = make_school(), make_school()
        room = make_classroom(school, standard='5th', division='A', academic_year='2026-2027')
        other_room = make_classroom(other, standard='5th', division='A', academic_year='2026-2027')
        student = make_student(school, username='mapping1', classroom=room, standard='', division='')
        make_student(other, username='mapping2', classroom=other_room, aadhar='222233334444')
        self.assertEqual(list(students_for_class(school.pk, '5th', 'A', '2026-2027').values_list('pk', flat=True)), [student.pk])
        self.assertEqual(current_class_values(student), ('5th', 'A'))
        self.assertFalse(students_for_class(school.pk, '5th', 'A', '2025-2026').exists())
