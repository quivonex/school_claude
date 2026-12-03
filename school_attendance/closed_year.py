"""
Batch 8: closed academic years are read-only.

A CLOSED or ARCHIVED marksheet.AcademicYear locks the rows that belong to it:

    school_classroom.Classroom          (its academic year)
    student_profile.StudentEnrollment   (its academic year)
    marksheet.ExamMaster                (year)
    marksheet.ExamSubject               (exam -> year)
    marksheet.MarksEntry                (exam_subject -> exam -> year)
    marksheet.Timetable                 (exam -> year)

The check runs as a pre_save / pre_delete signal (connected in accounts/apps.py), so it also
protects the existing (legacy) write APIs and cascading deletes, not only the batch 8 APIs.
QuerySet.update() / bulk_create() do not send signals; the batch 8 code never uses them on
these models for closed-year data, and the existing APIs that do are listed in BATCH_8.md.

A blocked write raises ClosedAcademicYearError. SchoolScopeMiddleware turns any request that
hit it into a 409 reply and rolls the whole request back, even when a legacy view caught the
exception and answered 500/400 itself.

Exceptional corrections: a SUPERADMIN reopens the year (marksheet/year_reopen/, reason
required and logged), makes the correction, and closes it again.
"""
import contextvars
from contextlib import contextmanager

from rest_framework import status
from rest_framework.exceptions import APIException

LOCKED_STATUSES = ('CLOSED', 'ARCHIVED')

_blocked = contextvars.ContextVar('closed_year_blocked', default=None)
_override = contextvars.ContextVar('closed_year_override', default=None)


@contextmanager
def closed_year_override(reason):
    """
    Batch 9: an audited exception to the lock (super admin historical import / correction).
    The caller stores `reason` in its own audit row (import job, result revision); this only
    lets the writes inside the block through. A year is never reopened silently by it.
    """
    if not str(reason or '').strip():
        raise ValueError('A reason is required to change data of a closed academic year.')
    token = _override.set(str(reason))
    try:
        yield
    finally:
        _override.reset(token)


def override_active():
    return _override.get() is not None


class ClosedAcademicYearError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'This academic year is closed. Its records can no longer be changed.'
    default_code = 'academic_year_closed'

    def __init__(self, year_label=None):
        msg = (f'Academic year {year_label} is closed. Its records can no longer be changed.'
               if year_label else self.default_detail)
        self.msg = msg
        super().__init__(msg)


def reset_blocked():
    _blocked.set(None)


def blocked_message():
    """Message of the closed-year write refused during this request (None if none)."""
    return _blocked.get()


def _refuse(label):
    error = ClosedAcademicYearError(label)
    _blocked.set(error.msg)
    raise error


# ---------------------------------------------------------------------------
# Status lookups (unscoped managers: the guard must also work for super admins
# and outside requests)
# ---------------------------------------------------------------------------
def _year_status_by_id(year_id):
    if not year_id:
        return None
    from marksheet.models import AcademicYear
    return AcademicYear.all_objects.filter(pk=year_id).values_list('status', 'year_range').first()


def _year_status_by_label(school_id, label):
    """Status of the school's year with this label ('2025-26' and '2025-2026' both match)."""
    if not label:
        return None
    from marksheet.models import AcademicYear
    from school_attendance.academic_year import year_variants
    rows = list(AcademicYear.all_objects.filter(school_id=school_id, year_range__in=year_variants(label))
                .values_list('status', 'year_range')[:2])
    locked = [row for row in rows if row[0] in LOCKED_STATUSES]
    return locked[0] if locked else (rows[0] if rows else None)


def _check(row):
    if row and row[0] in LOCKED_STATUSES and _override.get() is None:
        _refuse(row[1])


def _year_of_row(model, pk, year_path):
    """(status, year_range) of the academic year an existing row belongs to."""
    if not pk:
        return None
    return model.all_objects.filter(pk=pk).values_list(f'{year_path}__status', f'{year_path}__year_range').first()


# ---------------------------------------------------------------------------
# Signal receivers
# ---------------------------------------------------------------------------
def _classroom_rows(instance, include_old):
    rows = []
    if instance.academic_year_ref_id:
        rows.append(_year_status_by_id(instance.academic_year_ref_id))
    else:
        rows.append(_year_status_by_label(instance.school_id, instance.academic_year))
    if include_old and instance.pk:
        old = type(instance).all_objects.filter(pk=instance.pk).values(
            'school_id', 'academic_year', 'academic_year_ref_id').first()
        if old:
            rows.append(_year_status_by_id(old['academic_year_ref_id']) if old['academic_year_ref_id']
                        else _year_status_by_label(old['school_id'], old['academic_year']))
    return rows


def guard_classroom(sender, instance, **kwargs):
    for row in _classroom_rows(instance, include_old=not kwargs.get('raw')):
        _check(row)


def guard_enrollment(sender, instance, **kwargs):
    rows = [_year_status_by_id(instance.academic_year_ref_id) if instance.academic_year_ref_id
            else _year_status_by_label(instance.school_id, instance.academic_year)]
    if instance.pk:
        old = type(instance).all_objects.filter(pk=instance.pk).values(
            'school_id', 'academic_year', 'academic_year_ref_id').first()
        if old:
            rows.append(_year_status_by_id(old['academic_year_ref_id']) if old['academic_year_ref_id']
                        else _year_status_by_label(old['school_id'], old['academic_year']))
    for row in rows:
        _check(row)


def guard_exam(sender, instance, **kwargs):
    _check(_year_status_by_id(instance.year_id))
    _check(_year_of_row(sender, instance.pk, 'year'))


def guard_exam_subject(sender, instance, **kwargs):
    from marksheet.models import ExamMaster
    if instance.exam_id:
        _check(ExamMaster.all_objects.filter(pk=instance.exam_id)
               .values_list('year__status', 'year__year_range').first())
    _check(_year_of_row(sender, instance.pk, 'exam__year'))


def guard_marks(sender, instance, **kwargs):
    from marksheet.models import ExamSubject
    if instance.exam_subject_id:
        _check(ExamSubject.all_objects.filter(pk=instance.exam_subject_id)
               .values_list('exam__year__status', 'exam__year__year_range').first())
    _check(_year_of_row(sender, instance.pk, 'exam_subject__exam__year'))


def guard_timetable(sender, instance, **kwargs):
    from marksheet.models import ExamMaster
    if instance.exam_id:
        _check(ExamMaster.all_objects.filter(pk=instance.exam_id)
               .values_list('year__status', 'year__year_range').first())
    _check(_year_of_row(sender, instance.pk, 'exam__year'))


GUARDS = (
    ('school_classroom.Classroom', guard_classroom),
    ('student_profile.StudentEnrollment', guard_enrollment),
    ('marksheet.ExamMaster', guard_exam),
    ('marksheet.ExamSubject', guard_exam_subject),
    ('marksheet.MarksEntry', guard_marks),
    ('marksheet.Timetable', guard_timetable),
)


# ---------------------------------------------------------------------------
# Keep Classroom / StudentEnrollment year text and year FK in step
# ---------------------------------------------------------------------------
def resolve_year(school_id, label):
    """The school's AcademicYear for this label when exactly one matches, else None."""
    if not school_id or not label:
        return None
    from marksheet.models import AcademicYear
    from school_attendance.academic_year import year_variants
    rows = list(AcademicYear.all_objects.filter(school_id=school_id, year_range__in=year_variants(label))[:2])
    return rows[0] if len(rows) == 1 else None


def sync_year_reference(sender, instance, **kwargs):
    """
    pre_save for Classroom and StudentEnrollment:
      - FK set, text empty            -> text = the year's label
      - text set, FK missing or stale -> FK = the school's year with that label (if exactly one)
    The text field stays the source of truth for the existing APIs that only send text.
    """
    if kwargs.get('raw'):
        return
    from school_attendance.academic_year import normalize_year, year_variants
    ref = instance.academic_year_ref if instance.academic_year_ref_id else None
    label = normalize_year(instance.academic_year or '')
    if ref is not None and not label:
        instance.academic_year = ref.year_range
        return
    if ref is not None and ref.school_id == instance.school_id and ref.year_range in year_variants(label):
        return
    instance.academic_year_ref = resolve_year(instance.school_id, label)


# ---------------------------------------------------------------------------
# Batch 9: generic guard for models that declare `_year_path`
#   _year_path = 'academic_year'                      (own FK to AcademicYear)
#   _year_path = 'competitive_exam__academic_year'    (through a parent FK)
# ---------------------------------------------------------------------------
def _status_through(model, first, rest, related_id):
    """(status, year_range) reached from a related row id along `rest`."""
    if not related_id:
        return None
    field = model._meta.get_field(first)
    related = field.related_model
    manager = getattr(related, 'all_objects', related._base_manager)
    path = rest if rest else None
    if path is None:  # `first` is the AcademicYear FK itself
        return _year_status_by_id(related_id)
    return manager.filter(pk=related_id).values_list(f'{path}__status', f'{path}__year_range').first()


def guard_year_path(sender, instance, **kwargs):
    if kwargs.get('raw'):
        return
    path = sender._year_path
    first, _, rest = path.partition('__')
    _check(_status_through(sender, first, rest, getattr(instance, f'{first}_id', None)))
    if instance.pk:
        manager = getattr(sender, 'all_objects', sender._base_manager)
        _check(manager.filter(pk=instance.pk).values_list(f'{path}__status', f'{path}__year_range').first())


def year_path_models(apps):
    """Every installed model that declares `_year_path` (batch 9 apps and marksheet history)."""
    return [model for model in apps.get_models() if getattr(model, '_year_path', None)]
