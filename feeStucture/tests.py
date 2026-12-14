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
