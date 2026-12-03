"""
Batch 8: academic-year lifecycle (create, update, open, close, archive, reopen, set current)
and the year summary used before closing.

Rules
  - one year label per school ("2026-2027"); "2026-27" is stored as "2026-2027"
  - start_date < end_date; the dates must fall in the label's years; no overlap with another
    year of the same school (checked when both years have dates; old rows may have none)
  - transitions: DRAFT -> OPEN -> CLOSED -> ARCHIVED; CLOSED -> OPEN only by a super admin
    with a reason (exceptional correction); every change is logged in AcademicYearStatusChange
  - exactly one CURRENT year per school, switched under a row lock on the school
  - only an OPEN year can be current; closing a year removes its current flag
  - CLOSED / ARCHIVED years are read-only (school_attendance/closed_year.py)
Views call these functions inside the request transaction (SchoolScopeMiddleware) and add
their own transaction.atomic() so the functions are safe outside requests too.
"""
import re
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status as http

from school_attendance.academic_year import year_variants
from school_attendance.api import ServiceError, field_error, int_or_none, not_found

from .models import AcademicYear, AcademicYearStatusChange

Status = AcademicYear.Status
Action = AcademicYearStatusChange.Action

TRANSITIONS = {  # action -> (allowed from statuses, new status)
    Action.OPEN: ((Status.DRAFT,), Status.OPEN),
    Action.CLOSE: ((Status.OPEN,), Status.CLOSED),
    Action.ARCHIVE: ((Status.CLOSED,), Status.ARCHIVED),
    Action.REOPEN: ((Status.CLOSED,), Status.OPEN),
}
DONE = {Action.OPEN: 'opened', Action.CLOSE: 'closed', Action.ARCHIVE: 'archived', Action.REOPEN: 'reopened'}


# ---------------------------------------------------------------------------
# Lookups shared by the batch 8 services
# ---------------------------------------------------------------------------
def user_role(request):
    user = getattr(request, 'user', None)
    return getattr(user, 'role', None) if user is not None and user.is_authenticated else None


def resolve_school_id(request, params, required=True):
    """
    The school the request works on.
      SUPERADMIN: school_id (or school) from the body; required when `required`
      others:     their own school (RolePolicyPermission already refused another school id)
    """
    if user_role(request) == 'SUPERADMIN':
        raw = params.get('school_id', params.get('school'))
        school_id = int_or_none(raw)
        if raw not in (None, '') and school_id is None:
            raise field_error('school_id', 'A valid school id is required.')
        if school_id is None and required:
            raise field_error('school_id', 'school_id is required for a super admin.')
        if school_id is not None:
            from school_profile.models import schoolDetails
            if not schoolDetails.objects.filter(pk=school_id).exists():
                raise field_error('school_id', 'School not found.', status_code=http.HTTP_404_NOT_FOUND,
                                  msg='School not found.')
        return school_id
    return getattr(request.user, 'school_id', None)


def check_school_access(request, school_id, what='record'):
    """403 when a non super admin touches another school's row."""
    if user_role(request) != 'SUPERADMIN' and school_id != getattr(request.user, 'school_id', None):
        raise ServiceError(f"You do not have access to another school's {what}.",
                           status_code=http.HTTP_403_FORBIDDEN)


def get_year(request, year_id, field='academic_year_id', lock=False):
    """The academic year with this id (404 if missing, 403 if another school's)."""
    pk = int_or_none(year_id)
    if pk is None:
        raise field_error(field, 'A valid academic year id is required.')
    queryset = AcademicYear.all_objects.all()  # unscoped: another school's year gets a clear 403
    if lock:
        queryset = queryset.select_for_update()
    year = queryset.filter(pk=pk).first()
    if year is None:
        raise not_found('Academic year')
    check_school_access(request, year.school_id, 'academic year')
    return year


def year_q(year, prefix=''):
    """
    Q matching rows (Classroom / StudentEnrollment) of this academic year: linked by the
    academic_year_ref FK, or (old rows not linked yet) same school + same year text.
    """
    return (Q(**{f'{prefix}academic_year_ref': year})
            | Q(**{f'{prefix}academic_year_ref__isnull': True, f'{prefix}school_id': year.school_id,
                   f'{prefix}academic_year__in': year_variants(year.year_range)}))


def belongs_to_year(obj, year):
    """True if a Classroom / StudentEnrollment belongs to this academic year."""
    if obj.academic_year_ref_id:
        return obj.academic_year_ref_id == year.id
    return obj.school_id == year.school_id and (obj.academic_year or '') in year_variants(year.year_range)


def year_of_classroom(room, field='classroom_id'):
    """The AcademicYear a classroom belongs to (field error if the school has no such year row)."""
    if room.academic_year_ref_id:
        return room.academic_year_ref
    from school_attendance.closed_year import resolve_year
    year = resolve_year(room.school_id, room.academic_year)
    if year is None:
        raise field_error(field, f"The classroom's academic year {room.academic_year!r} has no academic year "
                                 f'record in this school. Create it first (marksheet/year_create/).')
    return year


def ensure_writable(year, what='records'):
    """409 when the year is CLOSED / ARCHIVED."""
    if year.is_locked:
        raise ServiceError(f'Academic year {year.year_range} is {year.status.lower()}; its {what} can no longer '
                           f'be changed.', status_code=http.HTTP_409_CONFLICT)


def current_year_of(school_id):
    return AcademicYear.all_objects.filter(school_id=school_id, is_current=True, is_active=True).first()


def label_start(label):
    match = re.match(r'\s*(\d{4})', str(label or ''))
    return int(match.group(1)) if match else None


def is_later_year(target, source):
    """True if `target` starts after `source` (dates when both have them, else the labels)."""
    if target.start_date and source.start_date:
        return target.start_date > source.start_date
    a, b = label_start(target.year_range), label_start(source.year_range)
    return a is not None and b is not None and a > b


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
YEAR_RE = re.compile(r'\s*(\d{4})\s*[-/]\s*(\d{2}|\d{4})\s*')


def normalize_year_range(value):
    """'2026-2027' / '2026-27' -> '2026-2027'. Anything else -> field error."""
    match = YEAR_RE.fullmatch(str(value or ''))
    if not match:
        raise field_error('year_range', 'Use the format YYYY-YYYY, e.g. 2026-2027.')
    start, end = int(match.group(1)), match.group(2)
    expected_end = str(start + 1)
    if end != expected_end and end != expected_end[-2:]:
        raise field_error('year_range', 'The second year must follow the first, e.g. 2026-2027.')
    if not 1950 <= start <= 2200:
        raise field_error('year_range', 'The year is out of range.')
    return f'{start}-{start + 1}'


def validate_dates(school_id, year_range, start_date, end_date, exclude_id=None):
    """Field errors for the dates (both optional, but both are needed for the overlap check)."""
    errors = {}
    if bool(start_date) != bool(end_date):
        errors['start_date' if not start_date else 'end_date'] = ['Give both start_date and end_date, or neither.']
    if start_date and end_date:
        if start_date >= end_date:
            errors['end_date'] = ['end_date must be after start_date.']
        first = label_start(year_range)
        if first is not None:
            if start_date.year != first:
                errors.setdefault('start_date', []).append(f'start_date must be in {first} for {year_range}.')
            if end_date.year not in (first, first + 1):
                errors.setdefault('end_date', []).append(f'end_date must be in {first} or {first + 1} for {year_range}.')
        if not errors:
            overlap = (AcademicYear.all_objects.filter(school_id=school_id, start_date__isnull=False,
                                                       end_date__isnull=False, start_date__lte=end_date,
                                                       end_date__gte=start_date)
                       .exclude(pk=exclude_id).order_by('start_date').first())
            if overlap is not None:
                errors['start_date'] = [f'The dates overlap academic year {overlap.year_range} '
                                        f'({overlap.start_date} to {overlap.end_date}).']
    if errors:
        raise ServiceError('Validation failed.', errors=errors)


def duplicate_year(school_id, year_range, exclude_id=None):
    return (AcademicYear.all_objects.filter(school_id=school_id, year_range__in=year_variants(year_range))
            .exclude(pk=exclude_id).first())


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------
def log_change(year, action, user, from_status='', to_status='', reason='', summary=None):
    return AcademicYearStatusChange.objects.create(
        school_id=year.school_id, academic_year=year, action=action, from_status=from_status or '',
        to_status=to_status or '', reason=reason or '', summary=summary,
        changed_by=user if (user is not None and user.is_authenticated) else None)


def _lock_school(school_id):
    """Row lock on the school: serializes 'current year' switches of one school."""
    from school_profile.models import schoolDetails
    if school_id:
        list(schoolDetails.objects.select_for_update().filter(pk=school_id).values_list('pk', flat=True))


def create_year(school_id, data, user):
    """data: validated YearCreateSerializer data."""
    year_range = normalize_year_range(data['year_range'])
    if duplicate_year(school_id, year_range):
        raise ServiceError('This academic year already exists for the school.', status_code=http.HTTP_409_CONFLICT,
                           errors={'year_range': [f'{year_range} already exists for this school.']})
    validate_dates(school_id, year_range, data.get('start_date'), data.get('end_date'))
    initial = data.get('status') or Status.OPEN
    make_current = bool(data.get('is_current'))
    if make_current and initial != Status.OPEN:
        raise field_error('is_current', 'Only an OPEN academic year can be the current year.')
    actor = user if (user is not None and user.is_authenticated) else None
    try:
        with transaction.atomic():
            year = AcademicYear.objects.create(
                school_id=school_id, year_range=year_range, start_date=data.get('start_date'),
                end_date=data.get('end_date'), status=initial, description=data.get('description') or '',
                created_by=actor, updated_by=actor, is_active=True, is_current=False)
            log_change(year, Action.CREATE, user, '', initial)
            if make_current:
                year = set_current(year, user)
    except IntegrityError:  # a concurrent request created the same year first
        raise ServiceError('This academic year already exists for the school.', status_code=http.HTTP_409_CONFLICT,
                           errors={'year_range': [f'{year_range} already exists for this school.']})
    return year


def update_year(year, data, user):
    """Description, dates and (when nothing uses it yet) the label. Status has its own endpoints."""
    ensure_writable(year, 'details')
    year_range = year.year_range
    if data.get('year_range') is not None:
        year_range = normalize_year_range(data['year_range'])
        if year_range != year.year_range:
            if duplicate_year(year.school_id, year_range, exclude_id=year.pk):
                raise ServiceError('This academic year already exists for the school.',
                                   status_code=http.HTTP_409_CONFLICT,
                                   errors={'year_range': [f'{year_range} already exists for this school.']})
            if _year_in_use(year):
                raise ServiceError('The label of a year that already has classrooms, enrollments or exams cannot '
                                   'be changed.', status_code=http.HTTP_409_CONFLICT,
                                   errors={'year_range': ['This year is already in use.']})
    start = data['start_date'] if 'start_date' in data else year.start_date
    end = data['end_date'] if 'end_date' in data else year.end_date
    validate_dates(year.school_id, year_range, start, end, exclude_id=year.pk)
    year.year_range, year.start_date, year.end_date = year_range, start, end
    if 'description' in data:
        year.description = data.get('description') or ''
    if 'is_active' in data:
        if not data['is_active'] and year.is_current:
            raise field_error('is_active', 'The current academic year cannot be deactivated.')
        year.is_active = data['is_active']
    year.updated_by = user if (user is not None and user.is_authenticated) else None
    try:
        with transaction.atomic():
            year.save()
    except IntegrityError:
        raise ServiceError('This academic year already exists for the school.', status_code=http.HTTP_409_CONFLICT,
                           errors={'year_range': [f'{year_range} already exists for this school.']})
    return year


def _year_in_use(year):
    from school_classroom.models import Classroom
    from student_profile.models import StudentEnrollment
    from .models import ExamMaster
    return (Classroom.all_objects.filter(year_q(year)).exists()
            or StudentEnrollment.all_objects.filter(year_q(year)).exists()
            or ExamMaster.all_objects.filter(year=year).exists())


def set_current(year, user):
    """Make `year` the school's only current year (row lock on the school first)."""
    with transaction.atomic():
        _lock_school(year.school_id)
        year = AcademicYear.all_objects.select_for_update().get(pk=year.pk)
        if year.status != Status.OPEN:
            raise ServiceError(f'Only an OPEN academic year can be the current year ({year.year_range} is '
                               f'{year.status}).', status_code=http.HTTP_409_CONFLICT)
        if not year.is_active:
            raise ServiceError('A deactivated academic year cannot be the current year.',
                               status_code=http.HTTP_409_CONFLICT)
        if year.is_current:
            return year
        AcademicYear.all_objects.filter(school_id=year.school_id, is_current=True).exclude(pk=year.pk) \
            .update(is_current=False)
        year.is_current = True
        year.updated_by = user if (user is not None and user.is_authenticated) else None
        year.save(update_fields=['is_current', 'updated_by', 'updated_at'])
        log_change(year, Action.SET_CURRENT, user, year.status, year.status)
    return year


def transition(year, action, user, reason='', summary=None):
    allowed, new_status = TRANSITIONS[action]
    with transaction.atomic():
        year = AcademicYear.all_objects.select_for_update().get(pk=year.pk)
        if year.status not in allowed:
            raise ServiceError(
                f'Academic year {year.year_range} is {year.status}; it cannot be {DONE[action]} '
                f'(allowed from: {", ".join(allowed)}).',
                status_code=http.HTTP_409_CONFLICT)
        old = year.status
        year.status = new_status
        actor = user if (user is not None and user.is_authenticated) else None
        year.updated_by = actor
        fields = ['status', 'updated_by', 'updated_at']
        if action == Action.CLOSE:
            year.closed_by, year.closed_at, year.is_current = actor, timezone.now(), False
            fields += ['closed_by', 'closed_at', 'is_current']
        if action == Action.REOPEN:
            year.closed_by, year.closed_at = None, None
            fields += ['closed_by', 'closed_at']
        year.save(update_fields=fields)
        log_change(year, action, user, old, new_status, reason, summary)
    return year


def close_year(year, user, confirm=False, acknowledge_pending_exam_records=False, reason=''):
    """
    Close only after an explicit confirmation and when nothing is pending:
      - every enrolled student needs a year-end decision (promote / repeat / transfer / complete / leave)
      - missing marks must be acknowledged explicitly
    Returns (year, summary). Raises 409 with the summary when something is pending.
    """
    if year.status != Status.OPEN:
        raise ServiceError(f'Academic year {year.year_range} is {year.status}; only an OPEN year can be closed.',
                           status_code=http.HTTP_409_CONFLICT)
    summary = year_summary(year)
    if not confirm:
        raise ServiceError('Validation failed.', errors={'confirm': ['Send "confirm": true to close the year.']},
                           data={'summary': summary})
    if summary['pending_decisions']:
        raise ServiceError(f"{summary['pending_decisions']} student(s) have no year-end decision yet "
                           f"(promote, repeat, transfer, complete or leave).",
                           status_code=http.HTTP_409_CONFLICT, data={'summary': summary})
    if summary['pending_exam_records'] and not acknowledge_pending_exam_records:
        raise ServiceError(f"{summary['pending_exam_records']} exam mark record(s) are missing. Enter them, or send "
                           f'"acknowledge_pending_exam_records": true to close anyway.',
                           status_code=http.HTTP_409_CONFLICT, data={'summary': summary})
    year = transition(year, Action.CLOSE, user, reason, summary)
    return year, summary


def year_summary(year):
    """Counts only (no personal data) for the closing screen."""
    from school_classroom.models import Classroom
    from student_profile.models import StudentEnrollment, StudentPromotionHistory
    from .models import ExamMaster, ExamSubject

    enrollments = StudentEnrollment.all_objects.filter(year_q(year), is_active=True)
    by_status = dict(enrollments.order_by().values('status').annotate(n=Count('id')).values_list('status', 'n'))
    enrolled_total = sum(by_status.values())
    pending = sum(by_status.get(s, 0) for s in StudentEnrollment.ACTIVE_STATUSES)

    classrooms = Classroom.all_objects.filter(year_q(year))
    per_classroom = dict(enrollments.exclude(classroom_id=None).order_by().values('classroom_id')
                         .annotate(n=Count('id')).values_list('classroom_id', 'n'))

    today = timezone.localdate()
    exams = ExamMaster.all_objects.filter(year=year, is_active=True)
    exam_subjects = (ExamSubject.all_objects.filter(exam__year=year, exam__is_active=True, is_active=True)
                     .annotate(recorded=Count('marksentry__student', distinct=True))
                     .values('id', 'classroom_id', 'recorded'))
    pending_marks = 0
    for row in exam_subjects:
        expected = per_classroom.get(row['classroom_id'], 0)
        pending_marks += max(expected - row['recorded'], 0)

    promotions = dict(StudentPromotionHistory.all_objects.filter(from_academic_year=year).order_by()
                      .values('promotion_type').annotate(n=Count('id')).values_list('promotion_type', 'n'))
    return {
        'academic_year_id': year.id,
        'year_range': year.year_range,
        'status': year.status,
        'is_current': year.is_current,
        'total_enrolled': enrolled_total,
        'total_classrooms': classrooms.count(),
        'total_exams': exams.count(),
        'completed_exams': exams.filter(end_date__lt=today).count(),
        'pending_exam_records': pending_marks,
        'promoted': by_status.get('PROMOTED', 0),
        'repeated': by_status.get('REPEATED', 0) + by_status.get('DETAINED', 0),
        'transferred': by_status.get('TRANSFERRED', 0),
        'completed': by_status.get('COMPLETED', 0),
        'left': by_status.get('LEFT', 0),
        'pending_decisions': pending,
        'promotion_history': {key: promotions.get(key, 0) for key in ('PROMOTE', 'REPEAT', 'TRANSFER',
                                                                      'COMPLETE', 'LEAVE')},
        'generated_on': date.isoformat(today),
    }


# ---------------------------------------------------------------------------
# Batch 9: helpers shared by the competitive exam, sports and history services
# ---------------------------------------------------------------------------
def get_owned(request, model, pk, field='id', what=None, select=()):
    """Row of `model` by id: field error if the id is invalid, 404 if missing, 403 if another school's."""
    what = what or model._meta.verbose_name.capitalize()
    value = int_or_none(pk)
    if value is None:
        raise field_error(field, f'A valid {field.replace("_", " ")} is required.')
    queryset = getattr(model, 'all_objects', model._base_manager).all()
    if select:
        queryset = queryset.select_related(*select)
    obj = queryset.filter(pk=value).first()
    if obj is None:
        raise not_found(what)
    check_school_access(request, obj.school_id, what.lower())
    return obj


def is_admin_role(request):
    return user_role(request) in ('ADMIN', 'SUPERADMIN')


def own_teacher_id(request):
    if user_role(request) == 'TEACHER':
        return getattr(getattr(request.user, 'profile', None), 'pk', None)
    return None


def actor_of(request):
    user = getattr(request, 'user', None)
    return user if (user is not None and user.is_authenticated) else None


def year_for_request(request, params, field='academic_year_id', required=False):
    """The academic year named in the body, else the school's current year (None if neither)."""
    if params.get(field) not in (None, ''):
        return get_year(request, params.get(field), field=field)
    if required:
        raise field_error(field, f'{field} is required.')
    school_id = resolve_school_id(request, params, required=False)
    return current_year_of(school_id) if school_id else None


def ensure_same_school(field, obj, school_id, what):
    if obj is not None and obj.school_id != school_id:
        raise field_error(field, f'The {what} belongs to another school.')
