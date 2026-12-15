"""Reusable field validators. Required/optional rules remain on each field."""
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone


def _pattern(value, regex, message):
    if value is None or value == '':
        return
    if not re.fullmatch(regex, str(value)):
        raise ValidationError(message)


def validate_name(value):
    if value is None or value == '':
        return
    if not any(c.isalpha() for c in value) or not all(
        c.isalpha() or unicodedata.category(c).startswith('M') or c in " .'-’"
        for c in value
    ):
        raise ValidationError('Enter a valid name using letters.')


def validate_mobile(value):
    _pattern(value, r'[0-9]{10}', 'Mobile number must be exactly 10 digits.')


def validate_aadhaar(value):
    _pattern(value, r'[0-9]{12}', 'Aadhaar number must be exactly 12 digits.')


def validate_pan(value):
    _pattern(value, r'[A-Z]{5}[0-9]{4}[A-Z]', 'Enter a valid PAN format.')


def validate_pincode(value):
    _pattern(value, r'[1-9][0-9]{5}', 'Enter a valid 6-digit PIN code.')


def validate_alphanumeric(value):
    _pattern(value, r'[A-Za-z0-9]+', 'Use letters and numbers only.')


def validate_digits(value):
    _pattern(value, r'[0-9]+', 'Use digits only.')


def validate_ifsc(value):
    _pattern(value, r'[A-Z]{4}0[A-Z0-9]{6}', 'Enter a valid IFSC format.')


def validate_nonnegative_amount(value):
    if value is None or value == '':
        return
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and amount >= 0:
            return
    except (InvalidOperation, ValueError):
        pass
    raise ValidationError('Enter a non-negative amount.')


def validate_birth_date(value):
    if value is not None and value > timezone.localdate():
        raise ValidationError('Date of birth cannot be in the future.')
