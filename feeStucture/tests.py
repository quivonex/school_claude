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
