"""
Batch 7: encrypted database fields (DPDP - Aadhaar at rest).

EncryptedCharField stores "enc1:<token>" in the database and gives plain text
back in Python. The encryption is AES-SIV (deterministic): the same number
always gives the same token, so the existing lookups keep working
(filter(aadhar_card_number=...), unique=True, duplicate checks).

    FIELD_ENCRYPTION_KEY   urlsafe-base64 of 64 random bytes. Generate once with
        python -c "import base64,secrets;print(base64.urlsafe_b64encode(secrets.token_bytes(64)).decode())"
    Keep it with your other secrets. LOSING IT MEANS THE AADHAAR NUMBERS CANNOT BE READ.

Without a key, values are stored as plain text (same as before batch 7) and
old encrypted values cannot be read. Existing rows are encrypted with:
    python manage.py encrypt_personal_data
"""
import base64
import binascii
from functools import lru_cache

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.validators import BaseValidator
from django.db import models
from django.utils.deconstruct import deconstructible

PREFIX = 'enc1:'
_AAD = [b'school-backend-field']


@lru_cache(maxsize=4)
def _cipher(key_text):
    from cryptography.hazmat.primitives.ciphers.aead import AESSIV

    try:
        key = base64.urlsafe_b64decode(key_text.encode())
    except (binascii.Error, ValueError) as exc:
        raise ImproperlyConfigured('FIELD_ENCRYPTION_KEY is not valid base64.') from exc
    if len(key) not in (32, 48, 64):
        raise ImproperlyConfigured('FIELD_ENCRYPTION_KEY must decode to 32, 48 or 64 bytes (64 recommended).')
    return AESSIV(key)


def encryption_key():
    return (getattr(settings, 'FIELD_ENCRYPTION_KEY', '') or '').strip()


def encryption_enabled():
    return bool(encryption_key())


def encrypt_value(value):
    if value in (None, '') or not isinstance(value, str) or value.startswith(PREFIX) or not encryption_enabled():
        return value
    token = _cipher(encryption_key()).encrypt(value.encode(), _AAD)
    return PREFIX + base64.urlsafe_b64encode(token).decode()


def decrypt_value(value):
    if not isinstance(value, str) or not value.startswith(PREFIX):
        return value  # plain text (stored before batch 7 or without a key)
    if not encryption_enabled():
        raise ImproperlyConfigured('Encrypted data found but FIELD_ENCRYPTION_KEY is not set.')
    from cryptography.exceptions import InvalidTag

    try:
        raw = base64.urlsafe_b64decode(value[len(PREFIX):].encode())
        return _cipher(encryption_key()).decrypt(raw, _AAD).decode()
    except (InvalidTag, binascii.Error, ValueError) as exc:
        raise ImproperlyConfigured('Encrypted data cannot be read with this FIELD_ENCRYPTION_KEY.') from exc


@deconstructible
class PlainMaxLengthValidator(BaseValidator):
    """Max length of the value users send. Not a MaxLengthValidator on purpose: DRF drops those
    from ModelSerializer fields and keeps only the (bigger) column length."""

    message = 'Ensure this value has at most %(limit_value)d characters (it has %(show_value)d).'
    code = 'max_length'

    def compare(self, a, b):
        return a > b

    def clean(self, x):
        return len(x)


class EncryptedCharField(models.CharField):
    """
    CharField whose value is encrypted in the database.
    max_length is the database column (>= 64); plain_max_length limits what users may send.
    """

    def __init__(self, *args, plain_max_length=None, **kwargs):
        self.plain_max_length = plain_max_length
        super().__init__(*args, **kwargs)
        if plain_max_length:
            self.validators.append(PlainMaxLengthValidator(plain_max_length))

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.plain_max_length:
            kwargs['plain_max_length'] = self.plain_max_length
        return name, path, args, kwargs

    def from_db_value(self, value, expression, connection):
        return decrypt_value(value)

    def to_python(self, value):
        return decrypt_value(super().to_python(value))

    def get_prep_value(self, value):
        return encrypt_value(super().get_prep_value(value))
