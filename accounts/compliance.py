"""
Batch 7: audit log, Aadhaar masking and DPDP services (export / erasure).

    AuditLogMiddleware          one AuditLog row per API call (no request bodies stored)
    PersonalDataMaskMiddleware  Aadhaar numbers in replies -> XXXXXXXX1234 unless the caller
                                is a school admin or super admin
    export_user_data(user)      everything stored about a user (right to access)
    anonymize_user(user)        erases personal data, keeps academic / fee records (right to erasure)
"""
import logging
import time

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import models, transaction
from django.db.models import F
from django.db.models.fields.files import FieldFile

logger = logging.getLogger('school')

FULL_VIEW_ROLES = ('SUPERADMIN', 'ADMIN')
LOGIN_PATHS = ('auth/login/', 'superadmin/login/', 'school/adm_login/', 'teacher_profile/teacher_login/',
               'teacher_profile/Student_login/', 'staff/staff/login/', 'school_bus/driver_login/')


def client_ip(request):
    if getattr(settings, 'TRUST_PROXY_HEADERS', False):
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if forwarded:
            return forwarded.split(',')[0].strip() or None
    return request.META.get('REMOTE_ADDR') or None


def _drf_request(response):
    return (getattr(response, 'renderer_context', None) or {}).get('request')


def _rerender(response, data):
    response.data = data
    response._is_rendered = False
    response.render()


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------
class AuditLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.monotonic()
        response = self.get_response(request)
        if getattr(settings, 'AUDIT_LOG_ENABLED', True) and request.method in settings.AUDIT_LOG_METHODS \
                and not request.path.startswith(tuple(settings.AUDIT_LOG_SKIP_PATHS)):
            try:
                self.record(request, response, started)
            except Exception:  # noqa: BLE001 - logging must never break the API
                logger.exception('Audit log write failed for %s', request.path)
        return response

    def record(self, request, response, started):
        from school_attendance.tasks import run_task, write_audit_log_task

        drf_request = _drf_request(response)
        user = getattr(drf_request, 'user', None) or getattr(request, 'user', None)
        if not (user and user.is_authenticated):
            user = None
        username = user.username if user else ''
        if drf_request is not None and request.path.endswith(LOGIN_PATHS):
            # A login row belongs to the account logging in (not to a token the client
            # still sends). Failed login: only the username tried. The password is never read.
            try:
                username = str(drf_request.data.get('username') or '')
            except Exception:  # noqa: BLE001
                username = ''
            user = None
            if username and response.status_code < 400:
                from .models import User

                user = User.objects.filter(username=username).first()
        run_task(write_audit_log_task, {
            'user_id': user.pk if user else None,
            'username': username[:150],
            'role': (getattr(user, 'role', '') or '') if user else '',
            'school_id': getattr(user, 'school_id', None) if user else None,
            'method': request.method,
            'path': request.path[:255],
            'status_code': response.status_code,
            'ip_address': client_ip(request),
            'user_agent': request.META.get('HTTP_USER_AGENT', '')[:255],
            'duration_ms': int((time.monotonic() - started) * 1000),
        })


# ---------------------------------------------------------------------------
# Aadhaar masking in replies
# ---------------------------------------------------------------------------
def mask_value(value):
    text = '' if value is None else str(value)
    if len(text) < 4 or text.startswith('X'):
        return value
    return 'X' * (len(text) - 4) + text[-4:]


def mask_data(data, keys):
    """Returns (masked copy, changed?)."""
    if isinstance(data, dict):
        out, changed = {}, False
        for key, value in data.items():
            if key in keys and isinstance(value, (str, int)) and value != '':
                masked = mask_value(value)
                out[key], changed = masked, changed or masked != value
            else:
                out[key], sub = mask_data(value, keys)
                changed = changed or sub
        return out, changed
    if isinstance(data, (list, tuple)):
        items = [mask_data(item, keys) for item in data]
        return [i for i, _ in items], any(c for _, c in items)
    return data, False


class PersonalDataMaskMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        data = getattr(response, 'data', None)
        if data is None or getattr(response, 'skip_masking', False):  # e.g. the user's own data export
            return response
        user = getattr(_drf_request(response), 'user', None)
        if user is not None and user.is_authenticated and getattr(user, 'role', None) in FULL_VIEW_ROLES:
            return response
        masked, changed = mask_data(data, set(settings.MASKED_RESPONSE_FIELDS))
        if changed:
            _rerender(response, masked)
        return response


# ---------------------------------------------------------------------------
# DPDP: export
# ---------------------------------------------------------------------------
EXPORT_LIMIT = 1000  # rows per related table
_SECRET_WORDS = ('password', 'code_hash', 'otp', 'token', 'jti')
_SKIP_MODELS = ('token_blacklist.', 'accounts.passwordresetotp')


def _is_secret(name):
    name = name.lower()
    return any(word in name for word in _SECRET_WORDS)


def _plain(value):
    if isinstance(value, FieldFile):
        return value.name or None
    if isinstance(value, (bytes, memoryview)):
        return None
    return value


def model_row(obj):
    return {f.attname: _plain(f.value_from_object(obj)) for f in obj._meta.concrete_fields if not _is_secret(f.name)}


def _related_rows(obj, skip_model=None):
    sections = {}
    for rel in obj._meta.related_objects:
        if rel.many_to_many or not (rel.one_to_many or rel.one_to_one):
            continue
        model = rel.related_model
        label = model._meta.label_lower
        if model is skip_model or label.startswith(_SKIP_MODELS):
            continue
        manager = getattr(model, 'all_objects', None) or model._base_manager
        rows = [model_row(r) for r in manager.filter(**{rel.field.name: obj})[:EXPORT_LIMIT]]
        if rows:
            sections.setdefault(model._meta.label, []).extend(rows)
    return sections


def export_user_data(user):
    profile = user.profile
    data = {'account': model_row(user), 'profile': None, 'records': {}}
    if profile is not None and profile is not user:
        data['profile'] = model_row(profile)
        data['records'].update(_related_rows(profile))
    for label, rows in _related_rows(user, skip_model=type(profile) if profile is not user else None).items():
        data['records'].setdefault(label, []).extend(rows)
    return data


# ---------------------------------------------------------------------------
# DPDP: erasure (anonymisation)
# ---------------------------------------------------------------------------
_PERSONAL_PARTS = ('name', 'mobile', 'phone', 'contact', 'email', 'address', 'aadh', 'adhar', 'occupation',
                   'income', 'caste', 'religion', 'birth_place', 'blood', 'bank', 'ifsc', 'photo', 'signature',
                   'guardian', 'mother', 'father', 'parent', 'document', 'certificate', 'disability', 'tongue',
                   'nationality', 'image')
_PERSONAL_WORDS = {'pan', 'pin', 'rte', 'saral', 'account', 'card', 'city', 'appar', 'pen'}


def is_personal_field(field):
    if field.is_relation or field.primary_key:
        return False
    name = field.name.lower()
    return any(part in name for part in _PERSONAL_PARTS) or bool(_PERSONAL_WORDS & set(name.split('_')))


def _erased_values(obj):
    updates = {}
    for field in obj._meta.concrete_fields:
        if not is_personal_field(field):
            continue
        if isinstance(field, models.FileField):
            current = getattr(obj, field.attname)
            if current:
                try:
                    current.delete(save=False)
                except Exception:  # noqa: BLE001 - a missing file must not stop the erasure
                    logger.warning('Could not delete %s of %s', field.name, obj._meta.label)
            updates[field.attname] = None if field.null else ''
        elif isinstance(field, (models.CharField, models.TextField)):
            if field.unique:
                updates[field.attname] = None if field.null else f'deleted-{obj.pk}'[:field.max_length or 50]
            else:
                updates[field.attname] = None if field.null else ''
        elif field.null:
            updates[field.attname] = None
    return updates


@transaction.atomic
def anonymize_user(user):
    """Personal fields are blanked, files deleted, login disabled. Marks, attendance and fees stay (school records)."""
    from .models import User

    profile = user.profile
    if profile is not None and profile is not user:
        updates = _erased_values(profile)
        if any(f.name == 'is_active' for f in profile._meta.concrete_fields):
            updates['is_active'] = False
        type(profile)._base_manager.filter(pk=profile.pk).update(**updates)
        if user.role == 'STUDENT':
            # Batch 8: class history and year-end decisions stay (school records), but their free-text
            # remarks may hold personal reasons, so they are blanked. (.update(): also for closed years.)
            from student_profile.models import StudentEnrollment, StudentPromotionHistory
            StudentEnrollment.all_objects.filter(student_id=profile.pk).update(remarks='')
            StudentPromotionHistory.all_objects.filter(student_id=profile.pk).update(remarks='')
    for field in ('profile_image',):
        image = getattr(user, field, None)
        if image:
            try:
                image.delete(save=False)
            except Exception:  # noqa: BLE001
                pass
    User._base_manager.filter(pk=user.pk).update(
        username=f'deleted_{user.pk}', email=None, first_name='', last_name='', full_name='',
        contact_number=None, address=None, profile_image=None, is_active=False,
        password=make_password(None), token_version=F('token_version') + 1)


def drop_masked_echo(instance, data):
    """
    Removes masked values (XXXXXXXX1234) that equal the masked stored value, so an update
    that echoes a masked Aadhaar keeps the real number. Anything else is returned unchanged.
    """
    if instance is None or isinstance(instance, (list, tuple, models.QuerySet)) or not hasattr(data, 'keys'):
        return data
    drop = []
    for key in getattr(settings, 'MASKED_RESPONSE_FIELDS', ()):
        value = data.get(key) if key in data else None
        if isinstance(value, str) and value[:1] == 'X' and len(value) > 4:
            stored = getattr(instance, key, None)
            if stored and mask_value(stored) == value:
                drop.append(key)
    if not drop:
        return data
    if hasattr(data, 'getlist'):  # QueryDict (form / multipart): rebuild without copying uploaded files
        from django.http import QueryDict

        cleaned = QueryDict(mutable=True)
        for key in data.keys():
            if key not in drop:
                cleaned.setlist(key, data.getlist(key))
        return cleaned
    return {key: value for key, value in data.items() if key not in drop}
