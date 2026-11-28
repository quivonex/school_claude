"""
Small project-wide helpers (batch 5).

    debug_log(...)      replaces print(): goes to the log (level DEBUG), passwords /
                        OTPs / tokens / Aadhaar numbers are masked
    safe_error(e)       text for an error reply: the real message only for simple
                        validation errors (or when DEBUG=True); otherwise a generic
                        message + a reference id, with the full traceback in the log
    now_ist(), today_ist()   current time / date in India (Asia/Kolkata), whatever
                        the server clock's time zone is
    api_exception_handler    DRF handler: unexpected crashes -> JSON 500 + reference id
"""
import logging
import uuid

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone

logger = logging.getLogger('school')

SENSITIVE_KEYS = ('password', 'otp', 'token', 'secret', 'aadhar', 'aadhaar', 'pan_number', 'refresh')


def _is_sensitive(key):
    key = str(key).lower()
    return any(word in key for word in SENSITIVE_KEYS)


def mask(value):
    """Copy of dicts / QueryDicts / lists with sensitive values replaced by '***'."""
    if hasattr(value, 'lists'):  # QueryDict
        return {k: ('***' if _is_sensitive(k) else (v[0] if len(v) == 1 else v)) for k, v in value.lists()}
    if isinstance(value, dict):
        return {k: ('***' if _is_sensitive(k) else mask(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask(v) for v in value]
    return value


def debug_log(*args, **kwargs):
    """Drop-in for print(): logs at DEBUG level with sensitive values masked."""
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(' '.join(str(mask(a)) for a in args))


SAFE_EXCEPTIONS = (DjangoValidationError, ObjectDoesNotExist, ValueError, KeyError)


def safe_error(exc):
    """Message for an error reply. Internal details stay in the log."""
    try:
        from rest_framework.exceptions import ValidationError as DRFValidationError
        safe = SAFE_EXCEPTIONS + (DRFValidationError,)
    except ImportError:  # pragma: no cover
        safe = SAFE_EXCEPTIONS
    if settings.DEBUG or isinstance(exc, safe):
        if isinstance(exc, KeyError):
            return f'Missing field: {exc}'
        return str(exc)
    reference = uuid.uuid4().hex[:10]
    logger.error('Unhandled error (reference %s)', reference, exc_info=exc)
    return f'Something went wrong. Reference: {reference}'


def now_ist():
    """Current date-time in India, naive (drop-in for datetime.now())."""
    return timezone.localtime().replace(tzinfo=None)


def today_ist():
    """Today's date in India (drop-in for date.today())."""
    return timezone.localdate()


def api_exception_handler(exc, context):
    """DRF exception handler: known API errors as usual; crashes -> JSON 500 with a reference."""
    from rest_framework.response import Response
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    if response is not None or settings.DEBUG:
        return response
    reference = uuid.uuid4().hex[:10]
    logger.error('Unhandled API error (reference %s)', reference, exc_info=exc)
    return Response({'detail': 'Internal server error.', 'reference': reference}, status=500)
