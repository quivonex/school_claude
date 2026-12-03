"""
Batch 8: year-end decisions (promotion workflow).

    eligibility -> preview (dry run) -> confirm -> new enrollment -> previous one kept with its
    final status -> student profile updated -> StudentPromotionHistory row -> report

Types
    PROMOTE   next standard in a LATER academic year         source PROMOTED,    new ENROLLED
    REPEAT    same standard in a LATER academic year         source REPEATED,    new ENROLLED
    TRANSFER  leaves for another school (transfer out)       source TRANSFERRED, student inactive
    COMPLETE  finished the final standard (alumni)           source COMPLETED,   student inactive
    LEAVE     withdrawal / left the school                   source LEFT,        student inactive

Safety
  - no automatic pass: PROMOTE / REPEAT / COMPLETE need complete marks for the source class
    (RESULTS_VERIFIED) or an admin's AUTHORIZED_DECISION with remarks (documented decision)
  - TRANSFER / LEAVE need remarks (the reason)
  - every relationship is checked on the server (school, year, classroom, standard, dates)
  - target year must start after the source year and must not be closed
  - one decision per student and source year: repeating the same request is idempotent
    (reported as already processed); a different decision is refused with 409; two concurrent
    requests are serialized by a row lock on the student and the unique constraint
  - students, enrollments and marks are never deleted; marks stay on the old class
"""
from dataclasses import dataclass, field
from typing import Optional

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status as http

from marksheet.services import belongs_to_year, ensure_writable, is_later_year, year_q
from school_attendance.api import ServiceError, int_or_none

from .enrollment_service import actor, enrollment_for_year, next_roll_number
from .models import StudentEnrollment, StudentProfile, StudentPromotionHistory

PromotionType = StudentPromotionHistory.PromotionType
Basis = StudentPromotionHistory.DecisionBasis

FINAL_STATUS = {
    'PROMOTE': StudentEnrollment.Status.PROMOTED,
    'REPEAT': StudentEnrollment.Status.REPEATED,
    'TRANSFER': StudentEnrollment.Status.TRANSFERRED,
    'COMPLETE': StudentEnrollment.Status.COMPLETED,
    'LEAVE': StudentEnrollment.Status.LEFT,
}
NEEDS_TARGET = ('PROMOTE', 'REPEAT')
NEEDS_RESULTS = ('PROMOTE', 'REPEAT', 'COMPLETE')
EXITS = ('TRANSFER', 'COMPLETE', 'LEAVE')
ROLL_SORT = {'surname': ('last_name', 'first_name'), 'first_name': ('first_name', 'last_name'),
             'student_first_name': ('first_name', 'last_name'),
             'mother_first_name': ('mother_full_name', 'last_name')}


@dataclass
class Plan:
    student_id: int
    promotion_type: str
    student: Optional[StudentProfile] = None
    source: Optional[StudentEnrollment] = None
    create_source: bool = False
    from_classroom: object = None
    to_classroom: object = None
    to_year: object = None
    decision_basis: str = ''
    remarks: str = ''
    results: dict = field(default_factory=dict)
    existing: Optional[StudentPromotionHistory] = None
    errors: dict = field(default_factory=dict)

    def error(self, key, message):
        self.errors.setdefault(key, []).append(message)

    def as_dict(self):
        student = self.student
        return {
            'student_id': self.student_id,
            'student_name': _name(student) if student else None,
            'promotion_type': self.promotion_type,
            'from_classroom_id': self.from_classroom.id if self.from_classroom else None,
            'from_class': _class_label(self.from_classroom),
            'to_classroom_id': self.to_classroom.id if self.to_classroom else None,
            'to_class': _class_label(self.to_classroom),
            'to_academic_year_id': self.to_year.id if self.to_year else None,
            'source_enrollment_id': self.source.id if self.source else None,
            'decision_basis': self.decision_basis or None,
            'results': self.results,
            'already_processed': self.existing is not None,
            'valid': not self.errors,
            'errors': self.errors,
        }


def _name(student):
    return ' '.join(p for p in (student.first_name, student.last_name) if p).strip()


def _class_label(room):
    return f'{room.standard} {room.division}'.strip() if room is not None else None


# ---------------------------------------------------------------------------
# Results (no automatic pass)
# ---------------------------------------------------------------------------
def results_for(student_ids, classroom, year):
    """
    {student_id: {"status": COMPLETE | INCOMPLETE | NO_EXAMS, "expected": n, "recorded": m}}
    expected = active exam subjects of the classroom in that year; recorded = those with marks.
    """
    from marksheet.models import ExamSubject, MarksEntry
    if classroom is None:
        return {sid: {'status': 'NO_EXAMS', 'expected': 0, 'recorded': 0} for sid in student_ids}
    subject_ids = list(ExamSubject.all_objects.filter(classroom_id=classroom.pk, exam__year=year, is_active=True,
                                                      exam__is_active=True).values_list('id', flat=True))
    recorded = dict(MarksEntry.all_objects.filter(student_id__in=student_ids, exam_subject_id__in=subject_ids)
                    .order_by().values('student_id').annotate(n=Count('exam_subject_id', distinct=True))
                    .values_list('student_id', 'n')) if subject_ids else {}
    result = {}
    for sid in student_ids:
        got = recorded.get(sid, 0)
        state = 'NO_EXAMS' if not subject_ids else ('COMPLETE' if got >= len(subject_ids) else 'INCOMPLETE')
        result[sid] = {'status': state, 'expected': len(subject_ids), 'recorded': got}
    return result


# ---------------------------------------------------------------------------
# Planning (shared by preview and execution)
# ---------------------------------------------------------------------------
def _standard_number(value):
    text = str(value or '').strip()
    return int(text) if text.isdigit() else None


def plan_one(from_year, item, results_cache=None):
    """
    Check one decision. item: student_id, promotion_type, to_academic_year (AcademicYear or None),
    to_classroom (Classroom or None), from_classroom_id, decision_basis, remarks.
    Never writes. Errors are collected in plan.errors.
    """
    ptype = str(item.get('promotion_type') or '').upper()
    plan = Plan(student_id=item['student_id'], promotion_type=ptype,
                remarks=str(item.get('remarks') or '').strip())
    if ptype not in PromotionType.values:
        plan.error('promotion_type', f'Use one of: {", ".join(PromotionType.values)}.')
        return plan

    student = StudentProfile.all_objects.filter(pk=plan.student_id).first()
    if student is None or student.school_id != from_year.school_id:
        plan.error('student_id', 'Student not found in this school.')
        return plan
    plan.student = student

    # ---- source enrollment (the year being decided)
    source = enrollment_for_year(student, from_year)
    if source is None:
        if student.classroom_id and belongs_to_year(student.classroom, from_year) and student.is_active:
            plan.create_source = True  # pre-batch-4 student: history row made from the current class
            plan.from_classroom = student.classroom
        else:
            plan.error('student_id', f'The student is not enrolled in {from_year.year_range}.')
            return plan
    else:
        plan.source = source
        plan.from_classroom = source.classroom
    from_classroom_id = int_or_none(item.get('from_classroom_id'))
    if item.get('from_classroom_id') not in (None, '') and (
            plan.from_classroom is None or from_classroom_id != plan.from_classroom.id):
        plan.error('from_classroom_id', 'The student is not in this classroom in the source academic year.')

    # ---- already decided? (idempotency)
    existing = StudentPromotionHistory.all_objects.filter(student_id=student.pk, from_academic_year=from_year).first()
    to_classroom = item.get('to_classroom')
    if existing is not None:
        same = (existing.promotion_type == ptype
                and (existing.to_classroom_id == (to_classroom.id if to_classroom else None)
                     or ptype in EXITS))
        if same:
            plan.existing = existing
            plan.to_classroom = existing.to_classroom
            plan.to_year = existing.to_academic_year
            plan.decision_basis = existing.decision_basis
            return plan
        plan.error('student_id', f'A different year-end decision ({existing.promotion_type}) is already recorded '
                                 f'for {from_year.year_range}.')
        return plan
    if source is not None and source.status not in StudentEnrollment.ACTIVE_STATUSES:
        plan.error('student_id', f'The student already has the final status {source.status} for '
                                 f'{from_year.year_range}.')
        return plan
    if not student.is_active:
        plan.error('student_id', 'The student is inactive (left the school).')
        return plan
    if from_year.is_locked:
        plan.error('from_academic_year_id', f'Academic year {from_year.year_range} is {from_year.status}.')
        return plan

    # ---- target (PROMOTE / REPEAT)
    if ptype in NEEDS_TARGET:
        to_year = item.get('to_academic_year')
        if to_year is None:
            plan.error('to_academic_year_id', 'to_academic_year_id is required for PROMOTE and REPEAT.')
        elif to_year.school_id != from_year.school_id:
            plan.error('to_academic_year_id', 'The target academic year belongs to another school.')
        elif not is_later_year(to_year, from_year):
            plan.error('to_academic_year_id', 'The target academic year must start after the source year.')
        elif to_year.is_locked:
            plan.error('to_academic_year_id', f'Academic year {to_year.year_range} is {to_year.status}.')
        if to_classroom is None:
            plan.error('to_classroom_id', 'to_classroom_id is required for PROMOTE and REPEAT.')
        if plan.errors:
            return plan
        plan.to_year, plan.to_classroom = to_year, to_classroom
        if to_classroom.school_id != from_year.school_id:
            plan.error('to_classroom_id', 'The target classroom belongs to another school.')
        elif not belongs_to_year(to_classroom, to_year):
            plan.error('to_classroom_id', f'The target classroom is not part of {to_year.year_range}.')
        elif not to_classroom.is_active:
            plan.error('to_classroom_id', 'The target classroom is inactive.')
        else:
            src_std = (plan.from_classroom.standard if plan.from_classroom else student.standard) or ''
            same_std = src_std.strip().lower() == to_classroom.standard.strip().lower()
            if ptype == 'REPEAT' and not same_std:
                plan.error('to_classroom_id', 'REPEAT keeps the same standard.')
            if ptype == 'PROMOTE':
                a, b = _standard_number(src_std), _standard_number(to_classroom.standard)
                if same_std or (a is not None and b is not None and b <= a):
                    plan.error('to_classroom_id', 'PROMOTE needs a higher standard than the current one.')
        if enrollment_for_year(student, to_year) is not None:
            plan.error('student_id', f'The student is already enrolled in {to_year.year_range}.')
    # TRANSFER / COMPLETE / LEAVE: no target class; any target sent is ignored

    # ---- decision basis
    basis = str(item.get('decision_basis') or '').upper()
    if basis and basis not in Basis.values:
        plan.error('decision_basis', f'Use one of: {", ".join(Basis.values)}.')
        return plan
    if ptype in NEEDS_RESULTS:
        cache = results_cache if results_cache is not None else {}
        key = plan.from_classroom.id if plan.from_classroom else None
        if key not in cache:
            cache[key] = {}
        if student.pk not in cache[key]:
            cache[key].update(results_for([student.pk], plan.from_classroom, from_year))
        plan.results = cache[key][student.pk]
        if basis == Basis.RESULTS_VERIFIED or (not basis and plan.results['status'] == 'COMPLETE'):
            if plan.results['status'] != 'COMPLETE':
                plan.error('decision_basis', 'The results are not complete for this student '
                                             f"({plan.results['recorded']} of {plan.results['expected']} exam subjects "
                                             'have marks). Enter the marks, or record an AUTHORIZED_DECISION with '
                                             'remarks.')
            basis = Basis.RESULTS_VERIFIED
        elif basis == Basis.AUTHORIZED_DECISION:
            if not plan.remarks:
                plan.error('remarks', 'Remarks are required for an AUTHORIZED_DECISION (document the decision).')
        else:
            plan.error('decision_basis', 'No verified results for this student. Enter the marks, or send '
                                         'decision_basis AUTHORIZED_DECISION with remarks.')
    else:
        basis = Basis.AUTHORIZED_DECISION
        if not plan.remarks:
            plan.error('remarks', f'Remarks (the reason) are required for {ptype}.')
    plan.decision_basis = basis
    return plan


def preload_results(from_year, student_ids):
    """Results for many students at once (grouped by their classroom in the source year)."""
    cache = {}
    by_room = {}
    for row in StudentEnrollment.all_objects.filter(year_q(from_year), student_id__in=student_ids).select_related(
            'classroom'):
        by_room.setdefault(row.classroom_id, (row.classroom, []))[1].append(row.student_id)
    for room_id, (room, ids) in by_room.items():
        cache[room_id] = results_for(ids, room, from_year)
    return cache


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------
def execute(plan, from_year, user, promotion_date=None):
    """Apply one valid plan. Returns (history, created: bool)."""
    if plan.existing is not None:
        return plan.existing, False
    if plan.errors:
        raise ServiceError('Validation failed.', errors=plan.errors)
    today = promotion_date or timezone.localdate()
    with transaction.atomic():
        # Row lock: two requests deciding the same student wait for each other
        student = StudentProfile.all_objects.select_related(None).select_for_update().get(pk=plan.student_id)
        existing = StudentPromotionHistory.all_objects.filter(student_id=student.pk,
                                                              from_academic_year=from_year).first()
        if existing is not None:
            if existing.promotion_type == plan.promotion_type:
                return existing, False
            raise ServiceError(f'A different year-end decision ({existing.promotion_type}) is already recorded.',
                               status_code=http.HTTP_409_CONFLICT)
        ensure_writable(from_year, 'enrollments')

        source = plan.source
        if plan.create_source:
            room = plan.from_classroom
            source = StudentEnrollment.objects.create(
                school_id=from_year.school_id, student=student, academic_year=from_year.year_range,
                academic_year_ref=from_year, classroom=room, standard=room.standard, division=room.division,
                roll_number=student.roll_number or '', status=StudentEnrollment.Status.ENROLLED,
                remarks='Created at promotion from the current class (no earlier history row).',
                changed_by=actor(user), created_by=actor(user), updated_by=actor(user))
        else:
            source = StudentEnrollment.all_objects.select_for_update().get(pk=source.pk)
            if source.status not in StudentEnrollment.ACTIVE_STATUSES:
                raise ServiceError(f'The student already has the final status {source.status}.',
                                   status_code=http.HTTP_409_CONFLICT)
        source.status = FINAL_STATUS[plan.promotion_type]
        source.remarks = '; '.join(p for p in (source.remarks, plan.remarks) if p)
        source.updated_by = source.changed_by = actor(user)
        source.save()

        target = None
        if plan.promotion_type in NEEDS_TARGET:
            ensure_writable(plan.to_year, 'enrollments')
            room = plan.to_classroom
            try:
                with transaction.atomic():
                    target = StudentEnrollment.objects.create(
                        school_id=from_year.school_id, student=student, academic_year=plan.to_year.year_range,
                        academic_year_ref=plan.to_year, classroom=room, standard=room.standard,
                        division=room.division, roll_number=next_roll_number(room, plan.to_year),
                        status=StudentEnrollment.Status.ENROLLED,
                        enrollment_date=max(filter(None, (plan.to_year.start_date, today))),
                        previous_enrollment=source, remarks=plan.remarks, changed_by=actor(user),
                        created_by=actor(user), updated_by=actor(user))
            except IntegrityError:
                raise ServiceError(f'The student is already enrolled in {plan.to_year.year_range}.',
                                   status_code=http.HTTP_409_CONFLICT)
            # The profile follows the new class (same behaviour as the existing promote API)
            student.classroom = room
            student.standard, student.division = room.standard, room.division
            student.academic_year = plan.to_year.year_range
            student.roll_number = target.roll_number
            student.save(update_fields=['classroom', 'standard', 'division', 'academic_year', 'roll_number'])
        else:
            # Exit: never deleted; inactive profile also turns the login off (accounts signal)
            student.is_active = False
            student.school_left_date = student.school_left_date or today
            student.reason_left_school = student.reason_left_school or plan.remarks
            student.save()

        try:
            with transaction.atomic():
                history = StudentPromotionHistory.objects.create(
                    school_id=from_year.school_id, student=student, source_enrollment=source,
                    target_enrollment=target, from_academic_year=from_year,
                    to_academic_year=plan.to_year if target else None, from_classroom=source.classroom,
                    to_classroom=plan.to_classroom if target else None, promotion_type=plan.promotion_type,
                    decision_basis=plan.decision_basis, promotion_date=today, remarks=plan.remarks,
                    promoted_by=actor(user))
        except IntegrityError:
            raise ServiceError('A year-end decision for this student was recorded by another request.',
                               status_code=http.HTTP_409_CONFLICT)
    return history, True


def execute_all(plans, from_year, user, roll_number_type=None):
    """All-or-nothing: any invalid plan -> 400 with every student's errors, nothing written."""
    invalid = [p for p in plans if p.errors]
    if invalid:
        raise ServiceError('Validation failed.', errors={'students': [p.as_dict() for p in invalid]},
                           data={'valid': len(plans) - len(invalid), 'invalid': len(invalid)})
    report = {key.lower(): [] for key in PromotionType.values}
    report['already_processed'] = []
    histories = []
    with transaction.atomic():
        for plan in plans:
            history, created = execute(plan, from_year, user)
            histories.append(history)
            (report[plan.promotion_type.lower()] if created else report['already_processed']).append(plan.student_id)
        if roll_number_type:
            for room, year in {(p.to_classroom, p.to_year) for p in plans
                               if p.to_classroom is not None and p.existing is None}:
                renumber(room, year, roll_number_type)
    return report, histories


def renumber(classroom, year, roll_number_type='surname'):
    """Roll numbers 001, 002, ... for the classroom's studying students, sorted by name."""
    keys = ROLL_SORT.get(roll_number_type or 'surname', ROLL_SORT['surname'])
    rows = (StudentEnrollment.all_objects.filter(year_q(year), classroom_id=classroom.pk, is_active=True,
                                                 status__in=StudentEnrollment.ACTIVE_STATUSES)
            .select_related('student').order_by(*[f'student__{k}' for k in keys], 'student_id'))
    for index, row in enumerate(rows, start=1):
        number = f'{index:03d}'
        if row.roll_number != number:
            row.roll_number = number
            row.save(update_fields=['roll_number', 'updated_at'])
        if row.student.classroom_id == classroom.pk and row.student.roll_number != number:
            row.student.roll_number = number
            row.student.save(update_fields=['roll_number'])


# ---------------------------------------------------------------------------
# Lists
# ---------------------------------------------------------------------------
def eligible_students(from_year, classroom_id=None, standard=None, division=None, search=None):
    """
    Students still waiting for a year-end decision in `from_year`:
      - enrollments with status ENROLLED / STUDYING, and
      - active students placed in a classroom of that year with no enrollment row yet
    Returns a list of dicts (sorted by class, roll number, name) without personal details.
    """
    from school_classroom.models import Classroom
    enrollments = (StudentEnrollment.all_objects.filter(year_q(from_year), is_active=True,
                                                        status__in=StudentEnrollment.ACTIVE_STATUSES)
                   .select_related('student', 'classroom'))
    rooms = Classroom.all_objects.filter(year_q(from_year))
    if classroom_id:
        enrollments = enrollments.filter(classroom_id=classroom_id)
        rooms = rooms.filter(pk=classroom_id)
    if standard:
        enrollments = enrollments.filter(standard__iexact=str(standard).strip())
        rooms = rooms.filter(standard__iexact=str(standard).strip())
    if division:
        enrollments = enrollments.filter(division__iexact=str(division).strip())
        rooms = rooms.filter(division__iexact=str(division).strip())
    enrolled_ids = set(StudentEnrollment.all_objects.filter(year_q(from_year)).values_list('student_id', flat=True))
    legacy = (StudentProfile.all_objects.filter(classroom__in=rooms, is_active=True)
              .exclude(pk__in=enrolled_ids).select_related('classroom'))
    if search:
        name = Q(first_name__icontains=search) | Q(last_name__icontains=search) | Q(register_no__iexact=search)
        enrollments = enrollments.filter(Q(student__first_name__icontains=search)
                                         | Q(student__last_name__icontains=search)
                                         | Q(student__register_no__iexact=search))
        legacy = legacy.filter(name)
    rows = []
    for e in enrollments:
        rows.append({'student_id': e.student_id, 'student_name': _name(e.student), 'register_no': e.student.register_no,
                     'enrollment_id': e.id, 'classroom_id': e.classroom_id, 'standard': e.standard,
                     'division': e.division, 'roll_number': e.roll_number, 'enrollment_status': e.status,
                     'student_active': e.student.is_active})
    for s in legacy:
        rows.append({'student_id': s.id, 'student_name': _name(s), 'register_no': s.register_no,
                     'enrollment_id': None, 'classroom_id': s.classroom_id, 'standard': s.classroom.standard,
                     'division': s.classroom.division, 'roll_number': s.roll_number,
                     'enrollment_status': None, 'student_active': True})
    rows.sort(key=lambda r: (r['standard'] or '', r['division'] or '', (r['roll_number'] or '').zfill(10),
                             r['student_name']))
    return rows


def history_queryset(params, school_id):
    from school_attendance.api import int_or_none as as_int
    queryset = StudentPromotionHistory.all_objects.select_related(
        'student', 'from_academic_year', 'to_academic_year', 'from_classroom', 'to_classroom')
    if school_id is not None:
        queryset = queryset.filter(school_id=school_id)
    for key, field_name in (('student_id', 'student_id'), ('from_academic_year_id', 'from_academic_year_id'),
                            ('to_academic_year_id', 'to_academic_year_id'),
                            ('from_classroom_id', 'from_classroom_id'), ('to_classroom_id', 'to_classroom_id')):
        if params.get(key) not in (None, ''):
            value = as_int(params.get(key))
            if value is None:
                from school_attendance.api import field_error
                raise field_error(key, 'A valid id is required.')
            queryset = queryset.filter(**{field_name: value})
    if params.get('promotion_type'):
        queryset = queryset.filter(promotion_type=str(params['promotion_type']).upper())
    return queryset.order_by('-created_at', '-id')


def record_legacy_decision(student, source, target, from_class, to_class, ptype, user, remarks=''):
    """
    The batch 4 promote/ API also leaves a StudentPromotionHistory row, when both classrooms'
    academic years exist as AcademicYear rows (otherwise only the enrollment rows, as before).
    """
    from school_attendance.closed_year import resolve_year
    from_year = from_class.academic_year_ref if from_class.academic_year_ref_id else \
        resolve_year(from_class.school_id, from_class.academic_year)
    if from_year is None:
        return None
    to_year = None
    if to_class is not None:
        to_year = to_class.academic_year_ref if to_class.academic_year_ref_id else \
            resolve_year(to_class.school_id, to_class.academic_year)
    history, _ = StudentPromotionHistory.objects.get_or_create(
        student=student, from_academic_year=from_year,
        defaults={'school_id': student.school_id, 'source_enrollment': source, 'target_enrollment': target,
                  'to_academic_year': to_year, 'from_classroom': from_class, 'to_classroom': to_class,
                  'promotion_type': ptype, 'decision_basis': Basis.AUTHORIZED_DECISION,
                  'promotion_date': timezone.localdate(),
                  'remarks': remarks or 'Recorded by student_prof/promote/', 'promoted_by': actor(user)})
    return history
