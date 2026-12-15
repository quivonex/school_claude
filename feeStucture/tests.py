from decimal import Decimal
from django.test import SimpleTestCase
from django.template.loader import get_template
from .serializers import fee_total, FeeInstallmentSerializer


class FeeValidationTests(SimpleTestCase):
    def test_total_includes_bus(self):
        self.assertEqual(fee_total({'Tution': Decimal('1000'), 'bus': Decimal('500')}), Decimal('1500'))

    def test_empty_heads(self):
        self.assertEqual(fee_total({'books': None}), Decimal('0.00'))

    def test_nonpositive_payment_rejected(self):
        from rest_framework.exceptions import ValidationError
        for value in (Decimal('0'), Decimal('-1')):
            with self.assertRaises(ValidationError):
                FeeInstallmentSerializer().validate_amount_paid(value)

    def test_pdf_template_exists(self):
        self.assertIsNotNone(get_template('fee.html'))


from .bulk_assignment import BulkFeeAssignmentSerializer


class BulkFeeAssignmentValidationTests(SimpleTestCase):
    def payload(self, **kwargs):
        return dict(school=1, classroom_id=2, Year=3, fee_structure=4, **kwargs)

    def test_requires_selection(self):
        self.assertFalse(BulkFeeAssignmentSerializer(data=self.payload()).is_valid())

    def test_all_and_selection_are_exclusive(self):
        self.assertFalse(BulkFeeAssignmentSerializer(data=self.payload(assign_all=True, student_ids=[1])).is_valid())

    def test_selected_ids_deduplicated(self):
        serializer = BulkFeeAssignmentSerializer(data=self.payload(student_ids=[1, 1, 2]))
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data['student_ids'], [1, 2])

    def test_all(self):
        self.assertTrue(BulkFeeAssignmentSerializer(data=self.payload(assign_all=True)).is_valid())


from django.test import TestCase
from scripts.helpers import make_school, make_classroom, make_student
from marksheet.models import AcademicYear
from .models import FeeStructure, FeeRecordDetail
from .automatic import sync_structure


class AutomaticFeeTests(TestCase):
    def test_existing_and_new_students_get_fee_once(self):
        school = make_school()
        year = AcademicYear.objects.create(school=school, year_range='2026-2027')
        room = make_classroom(school, standard='5th', academic_year=year.year_range)
        first = make_student(school, classroom=room)
        structure = FeeStructure.objects.create(school=school, year=year, standard='5th', Total_amount=Decimal('1500'))
        second = make_student(school, classroom=room, username='secondfee', aadhar='222233334444')
        sync_structure(structure.pk)
        records = FeeRecordDetail.objects.filter(fee_structure=structure)
        self.assertEqual(set(records.values_list('student_id', flat=True)), {first.pk, second.pk})
        self.assertEqual(records.count(), 2)
        self.assertTrue(all(r.pending_fee == Decimal('1500') and r.paying_amount == 0 for r in records))

    def test_other_school_and_closed_year_are_not_assigned(self):
        school, other = make_school(), make_school()
        year = AcademicYear.objects.create(school=school, year_range='2026-2027', status='CLOSED')
        room = make_classroom(other, standard='5th', academic_year='2026-2027')
        make_student(other, classroom=room)
        structure = FeeStructure.objects.create(school=school, year=year, standard='5th', Total_amount=Decimal('1500'))
        self.assertEqual(sync_structure(structure.pk), 0)
        self.assertFalse(FeeRecordDetail.objects.filter(fee_structure=structure).exists())
