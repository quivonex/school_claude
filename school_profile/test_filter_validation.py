from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError
from school_homework.models import SubjectMaster
from .filters import apply_filters


class FilterValidationTests(SimpleTestCase):
    def test_valid_filter(self):
        self.assertEqual(apply_filters(SubjectMaster, {"name__icontains": "math"}).model, SubjectMaster)

    def test_unknown_field(self):
        with self.assertRaises(ValidationError):
            apply_filters(SubjectMaster, {"unknown_field": "x"})

    def test_unknown_lookup(self):
        with self.assertRaises(ValidationError):
            apply_filters(SubjectMaster, {"name__unknown_lookup": "x"})

    def test_invalid_value(self):
        with self.assertRaises(ValidationError):
            apply_filters(SubjectMaster, {"id": "not-a-number"})

    def test_empty_filters(self):
        self.assertEqual(apply_filters(SubjectMaster, {}).model, SubjectMaster)
