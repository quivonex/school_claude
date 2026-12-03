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
import contextvars
import logging
import uuid

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import Q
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


# ---------------------------------------------------------------------------
# Batch 6: automatic school scoping
# ---------------------------------------------------------------------------
_current_school = contextvars.ContextVar('current_school_id', default=None)


def set_current_school(school_id):
    """Called by RolePolicyPermission for each request (None = no scoping)."""
    _current_school.set(school_id)


def current_school_id():
    return _current_school.get()


class SchoolScopedManager(models.Manager):
    """
    `Model.objects` for school data. Scoped to the current request's school
    (rows of that school + rows with no school). Outside requests (shell,
    commands, tests' direct ORM use) and for super admins: no filter.
    """

    def get_queryset(self):
        queryset = super().get_queryset()
        school_id = _current_school.get()
        if school_id is None:
            return queryset
        return queryset.filter(Q(school_id=school_id) | Q(school__isnull=True))


# ---------------------------------------------------------------------------
# Batch 6: opt-in pagination
# ---------------------------------------------------------------------------
MAX_PAGE_SIZE = 500
DEFAULT_PAGE_SIZE = 50


def _int_param(value, default=None):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


class OptInPaginationMiddleware:
    """
    If the request sends `page` and/or `page_size` (query string or body), the list in a
    successful reply is cut to that page:
      - reply {"...": ..., "data": [...]}  -> "data" holds the page + "pagination": {...}
      - reply [...]                       -> {"count", "page", "page_size", "total_pages", "results"}
    Requests without these parameters get exactly the same reply as before.
    """

    LIST_KEYS = ('data', 'results', 'records', 'students', 'teachers')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        data = getattr(response, 'data', None)
        if data is None or not 200 <= getattr(response, 'status_code', 500) < 300:
            return response
        drf_request = (getattr(response, 'renderer_context', None) or {}).get('request')
        params = {}
        try:
            body = drf_request.data if drf_request is not None else {}
            params = {k: body.get(k) for k in ('page', 'page_size')} if hasattr(body, 'get') else {}
        except Exception:  # noqa: BLE001 - unreadable body: no pagination
            params = {}
        page = _int_param(request.GET.get('page') or params.get('page'))
        page_size = _int_param(request.GET.get('page_size') or params.get('page_size'))
        if page is None and page_size is None:
            return response

        page = max(page or 1, 1)
        page_size = min(max(page_size or DEFAULT_PAGE_SIZE, 1), MAX_PAGE_SIZE)

        def cut(items):
            total = len(items)
            start = (page - 1) * page_size
            meta = {'count': total, 'page': page, 'page_size': page_size,
                    'total_pages': (total + page_size - 1) // page_size}
            return items[start:start + page_size], meta

        if isinstance(data, list):
            items, meta = cut(list(data))
            new_data = {**meta, 'results': items}
        elif isinstance(data, dict):
            # Batch 8: replies that paginate in the database already carry "pagination"
            inner = data.get('data')
            if 'pagination' in data or (isinstance(inner, dict) and 'pagination' in inner):
                return response
            key = next((k for k in self.LIST_KEYS if isinstance(data.get(k), list)), None)
            if key is None:
                return response
            items, meta = cut(list(data[key]))
            new_data = {**data, key: items, 'pagination': meta}
        else:
            return response
        response.data = new_data
        response._is_rendered = False
        response.render()
        return response

