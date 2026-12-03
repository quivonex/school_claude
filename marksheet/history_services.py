"""
Batch 9: finalized academic results (historical results), publication, corrections, search,
alumni and the unified student history.

Lifecycle of a FinalAcademicResult
    DRAFT (calculated from MarksEntry / imported)  -> VERIFIED (admin)  -> PUBLISHED (admin)
    -> CORRECTED (admin, reason, previous version in FinalAcademicResultRevision)
    WITHHELD (admin, reason) hides a result from the student.

Rules
  - finalization only recalculates DRAFT results; verified / published ones are never overwritten
  - class, roll number, name, admission number and subject names are stored as snapshots, so
    promotion, leaving or renaming never changes an old result
  - pass / fail and grades come from a GradingScheme (configurable per school); nothing is
    assumed: without a scheme the finalization is refused
  - missing marks are never invented: such results stay PENDING and cannot be verified
  - students see only their own PUBLISHED / CORRECTED results
  - closed academic years: no changes, except a super admin correction (reason stored)
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import status as http

from school_attendance.api import ServiceError, field_error

from .history_models import (FinalAcademicResult, FinalAcademicResultRevision, FinalAcademicResultSubject,
                             GradingScheme, HistoricalMarksheetDocument)
from .services import actor_of, ensure_writable, is_admin_role, own_teacher_id, user_role, year_q

TWO = Decimal('0.01')
VISIBLE = ('PUBLISHED', 'CORRECTED')
VERIFIED_OR_LATER = ('VERIFIED', 'PUBLISHED', 'CORRECTED')
EXIT_STATUSES = ('LEFT', 'TRANSFERRED', 'COMPLETED')


def q2(value):
    return None if value is None else Decimal(value).quantize(TWO, rounding=ROUND_HALF_UP)


def full_name(student):
    return ' '.join(p for p in (student.first_name, student.middle_name, student.last_name) if p).strip()


# ---------------------------------------------------------------------------
# Grading schemes
# ---------------------------------------------------------------------------
def validate_rules(rules):
    errors = []
    seen = set()
    for i, rule in enumerate(rules or []):
        if not isinstance(rule, dict) or 'grade' not in rule or 'min_percentage' not in rule:
            errors.append(f'Rule {i + 1} needs "min_percentage" and "grade".')
            continue
        try:
            value = Decimal(str(rule['min_percentage']))
        except Exception:  # noqa: BLE001
            errors.append(f'Rule {i + 1}: min_percentage must be a number.')
            continue
        if not 0 <= value <= 100:
            errors.append(f'Rule {i + 1}: min_percentage must be between 0 and 100.')
        if value in seen:
            errors.append(f'Rule {i + 1}: min_percentage {value} is used twice.')
        seen.add(value)
    if errors:
        raise ServiceError('Validation failed.', errors={'rules': errors})


def save_scheme(school_id, data, user, scheme=None):
    if 'rules' in data:
        validate_rules(data['rules'])
    name = (data.get('name') if 'name' in data else scheme.name).strip()
    if GradingScheme.all_objects.filter(school_id=school_id, name__iexact=name).exclude(
            pk=getattr(scheme, 'pk', None)).exists():
        raise ServiceError('A grading scheme with this name exists.', status_code=http.HTTP_409_CONFLICT,
                           errors={'name': ['Already used.']})
    scheme = scheme or GradingScheme(school_id=school_id, created_by=user)
    for key in ('passing_percentage', 'rules', 'is_default', 'is_active'):
        if key in data:
            setattr(scheme, key, data[key])
    scheme.name = name
    with transaction.atomic():
        if scheme.is_default:
            GradingScheme.all_objects.filter(school_id=school_id, is_default=True).exclude(pk=scheme.pk) \
                .update(is_default=False)
        scheme.save()
    return scheme


def grade_for(scheme, percentage):
    if scheme is None or percentage is None:
        return ''
    for rule in sorted(scheme.rules or [], key=lambda r: -Decimal(str(r['min_percentage']))):
        if percentage >= Decimal(str(rule['min_percentage'])):
            return str(rule['grade'])[:10]
    return ''


def scheme_for(school_id, scheme_id=None):
    if scheme_id:
        scheme = GradingScheme.all_objects.filter(pk=scheme_id, school_id=school_id, is_active=True).first()
        if scheme is None:
            raise field_error('grading_scheme_id', 'Grading scheme not found in this school.')
        return scheme
    scheme = GradingScheme.all_objects.filter(school_id=school_id, is_default=True, is_active=True).first()
    if scheme is None:
        raise field_error('grading_scheme_id', 'Create a grading scheme (or mark one as default) first: '
                                               'pass / fail rules are never assumed.')
    return scheme


# ---------------------------------------------------------------------------
# Calculation
# ---------------------------------------------------------------------------
def evaluate(result, subjects, scheme):
    """Totals, subject + overall status and grade from the subject rows (dicts or models)."""
    def get(row, key):
        return row[key] if isinstance(row, dict) else getattr(row, key)
    total, obtained = Decimal('0'), Decimal('0')
    statuses = []
    for row in subjects:
        maximum = Decimal(get(row, 'maximum_marks'))
        total += maximum
        absent, marks = get(row, 'is_absent'), get(row, 'obtained_marks')
        passing = q2(maximum * Decimal(scheme.passing_percentage) / 100) if scheme else get(row, 'passing_marks')
        if absent:
            state = 'ABSENT'
        elif marks is None:
            state = 'PENDING'
        else:
            obtained += Decimal(marks)
            state = 'PASS' if passing is None or Decimal(marks) >= passing else 'FAIL'
        percent = q2(Decimal(marks) * 100 / maximum) if marks is not None and maximum else None
        values = {'passing_marks': passing, 'result_status': state,
                  'grade': grade_for(scheme, percent) if state in ('PASS', 'FAIL') else ''}
        if isinstance(row, dict):
            row.update(values)
        else:
            for key, value in values.items():
                setattr(row, key, value)
        statuses.append(state)
    if not statuses or 'PENDING' in statuses:
        overall = 'PENDING'
    elif all(s == 'ABSENT' for s in statuses):
        overall = 'ABSENT'
    elif any(s in ('FAIL', 'ABSENT') for s in statuses):
        overall = 'FAIL'
    else:
        overall = 'PASS'
    result.total_marks = q2(total)
    result.obtained_marks = None if overall in ('ABSENT',) or 'PENDING' in statuses else q2(obtained)
    result.percentage = q2(obtained * 100 / total) if total and result.obtained_marks is not None else None
    result.result_status = overall
    result.grade = grade_for(scheme, result.percentage) if overall in ('PASS', 'FAIL') else ''
    return result


def _snapshot_from(enrollment, student):
    return {'standard_snapshot': (enrollment.standard if enrollment else student.standard) or '',
            'division_snapshot': (enrollment.division if enrollment else student.division) or '',
            'roll_number_snapshot': ((enrollment.roll_number if enrollment else student.roll_number) or '')[:20],
            'student_name_snapshot': full_name(student)[:255],
            'admission_number_snapshot': (student.register_no or student.student_id_no or '')[:50]}


def _subject_rows_for_exam(exam, classroom):
    """[(exam_subject, subject, snapshot_name, maximum)] for one exam + classroom."""
    from .models import ExamSubject
    rows, names = [], set()
    for es in ExamSubject.all_objects.filter(exam=exam, classroom=classroom, is_active=True) \
            .prefetch_related('subjects').order_by('id'):
        for subject in es.subjects.all().order_by('id'):
            name = subject.name.strip()
            if name.lower() in names:
                name = f'{name} ({es.name})'[:255]
            names.add(name.lower())
            rows.append((es, subject, name, Decimal(es.total_marks)))
    return rows


def finalize(request, year, exam, classroom=None, result_type='EXAM', scheme=None, dry_run=False):
    """
    Calculate DRAFT results of an examination from the existing MarksEntry rows.
    Returns {"created", "updated", "skipped_locked", "pending", "rows"}.
    """
    from school_classroom.models import Classroom
    from student_profile.models import StudentEnrollment

    from .models import ExamSubject, MarksEntry
    if exam.year_id != year.id or exam.school_id != year.school_id:
        raise field_error('examination_id', 'The examination belongs to another academic year or school.')
    if not dry_run:
        ensure_writable(year, 'results')
    rooms = [classroom] if classroom is not None else list(Classroom.all_objects.filter(
        pk__in=ExamSubject.all_objects.filter(exam=exam, is_active=True).values('classroom')))
    if user_role(request) == 'TEACHER':
        own = own_teacher_id(request)
        if any(room.class_teacher_id != own for room in rooms):
            raise ServiceError('Teachers finalize only their own class.', status_code=http.HTTP_403_FORBIDDEN)
    report = {'created': 0, 'updated': 0, 'skipped_locked': [], 'pending': [], 'rows': []}
    user = actor_of(request)
    with transaction.atomic():
        for room in rooms:
            subjects = _subject_rows_for_exam(exam, room)
            if not subjects:
                continue
            enrollments = StudentEnrollment.all_objects.filter(year_q(year), classroom=room, is_active=True) \
                .select_related('student')
            marks = {}
            for m in MarksEntry.all_objects.filter(exam_subject__in={s[0] for s in subjects},
                                                   student__in=[e.student_id for e in enrollments]):
                marks[(m.student_id, m.exam_subject_id, m.subject_id)] = m.marks_obtained
            for enrollment in enrollments:
                student = enrollment.student
                got = [marks.get((student.pk, es.id, subject.id)) for es, subject, _, _ in subjects]
                if all(v is None for v in got) and enrollment.status in EXIT_STATUSES:
                    continue   # left before the exam: no result is invented
                existing = FinalAcademicResult.all_objects.filter(
                    student=student, academic_year=year, result_key=f'{result_type}:{exam.id}').first()
                if existing is not None and existing.publication_status != 'DRAFT':
                    report['skipped_locked'].append(existing.id)
                    continue
                result = existing or FinalAcademicResult(
                    school_id=year.school_id, academic_year=year, student=student, examination=exam,
                    result_type=result_type, created_by=user)
                result.student_enrollment, result.classroom, result.grading_scheme = enrollment, room, scheme
                for key, value in _snapshot_from(enrollment, student).items():
                    setattr(result, key, value)
                rows = [{'subject': subject, 'subject_name_snapshot': name, 'maximum_marks': maximum,
                         'obtained_marks': value, 'is_absent': False, 'sequence': i}
                        for i, ((es, subject, name, maximum), value) in enumerate(zip(subjects, got))]
                evaluate(result, rows, scheme)
                report['rows'].append({'student': student.pk, 'student_name': result.student_name_snapshot,
                                       'classroom_id': room.id, 'percentage': result.percentage,
                                       'result_status': result.result_status, 'grade': result.grade})
                if result.result_status == 'PENDING':
                    report['pending'].append(student.pk)
                if dry_run:
                    continue
                report['updated' if existing else 'created'] += 1
                result.source = 'COMPUTED'
                result.save()
                FinalAcademicResultSubject.all_objects.filter(final_result=result).delete()
                for row in rows:
                    FinalAcademicResultSubject.objects.create(school_id=result.school_id, final_result=result, **row)
            if not dry_run:
                assign_ranks(year, f'{result_type}:{exam.id}', room)
        if dry_run:
            transaction.set_rollback(True)
    return report


def finalize_annual(request, year, exam_ids, classroom=None, scheme=None):
    """ANNUAL result: sum of the student's VERIFIED / PUBLISHED exam results of the given exams, per subject name."""
    from .models import ExamMaster
    ensure_writable(year, 'results')
    exams = list(ExamMaster.all_objects.filter(pk__in=exam_ids, year=year))
    if len(exams) != len(set(exam_ids)):
        raise field_error('exam_ids', 'Every examination must belong to this academic year.')
    sources = FinalAcademicResult.all_objects.filter(academic_year=year, examination__in=exams,
                                                     publication_status__in=VERIFIED_OR_LATER) \
        .select_related('student', 'student_enrollment', 'classroom').prefetch_related('subjects')
    if classroom is not None:
        sources = sources.filter(classroom=classroom)
    by_student = {}
    for result in sources:
        by_student.setdefault(result.student_id, []).append(result)
    report = {'created': 0, 'updated': 0, 'skipped_locked': [], 'pending': [], 'incomplete': []}
    user = actor_of(request)
    with transaction.atomic():
        for student_id, results in by_student.items():
            if len({r.examination_id for r in results}) != len(exams):
                report['incomplete'].append(student_id)   # a missing exam result is never invented
                continue
            existing = FinalAcademicResult.all_objects.filter(student_id=student_id, academic_year=year,
                                                              result_key='ANNUAL:0').first()
            if existing is not None and existing.publication_status != 'DRAFT':
                report['skipped_locked'].append(existing.id)
                continue
            latest = results[-1]
            totals = {}
            for result in results:
                for s in result.subjects.all():
                    row = totals.setdefault(s.subject_name_snapshot, {
                        'subject': s.subject, 'subject_name_snapshot': s.subject_name_snapshot,
                        'maximum_marks': Decimal('0'), 'obtained_marks': Decimal('0'), 'is_absent': True,
                        'sequence': s.sequence})
                    row['maximum_marks'] += s.maximum_marks
                    if s.obtained_marks is None and not s.is_absent:
                        row['obtained_marks'] = None
                    elif row['obtained_marks'] is not None and not s.is_absent:
                        row['obtained_marks'] += s.obtained_marks
                    row['is_absent'] = row['is_absent'] and s.is_absent
            annual = existing or FinalAcademicResult(school_id=year.school_id, academic_year=year,
                                                     student_id=student_id, result_type='ANNUAL', created_by=user)
            annual.student_enrollment, annual.classroom, annual.grading_scheme = (latest.student_enrollment,
                                                                                  latest.classroom, scheme)
            for key in ('standard_snapshot', 'division_snapshot', 'roll_number_snapshot', 'student_name_snapshot',
                        'admission_number_snapshot'):
                setattr(annual, key, getattr(latest, key))
            rows = list(totals.values())
            evaluate(annual, rows, scheme)
            annual.source = 'COMPUTED'
            annual.remarks = 'Annual result of: ' + ', '.join(e.name for e in exams)
            annual.save()
            report['updated' if existing else 'created'] += 1
            if annual.result_status == 'PENDING':
                report['pending'].append(student_id)
            FinalAcademicResultSubject.all_objects.filter(final_result=annual).delete()
            for row in rows:
                FinalAcademicResultSubject.objects.create(school_id=annual.school_id, final_result=annual, **row)
        rooms = {r.classroom for rs in by_student.values() for r in rs if r.classroom_id}
        for room in rooms:
            assign_ranks(year, 'ANNUAL:0', room)
    return report


def assign_ranks(year, result_key, classroom):
    """Class rank of PASS results by percentage (equal percentage = same rank). Only DRAFT rows change."""
    results = list(FinalAcademicResult.all_objects.filter(academic_year=year, result_key=result_key,
                                                          classroom=classroom).order_by('-percentage', 'id'))
    previous, rank = None, 0
    position = 0
    for result in results:
        new_rank = None
        if result.result_status == 'PASS' and result.percentage is not None:
            position += 1
            if result.percentage != previous:
                rank = position
            previous, new_rank = result.percentage, rank
        if result.publication_status == 'DRAFT' and result.rank != new_rank:
            result.rank = new_rank
            result.save(update_fields=['rank', 'updated_at'])


def update_draft_subjects(request, result, subjects):
    """Edit a DRAFT result's subjects (absent / marks / maximum); totals recalculated."""
    if result.publication_status != 'DRAFT':
        raise ServiceError('Only a DRAFT result is edited directly; use result/correct/ after publication.',
                           status_code=http.HTTP_409_CONFLICT)
    ensure_writable(result.academic_year, 'results')
    _apply_subjects(result, subjects)
    return result


def _apply_subjects(result, subjects):
    rows = {s.subject_name_snapshot.lower(): s for s in result.subjects.all()}
    for entry in subjects:
        name = entry['subject_name'].strip()
        row = rows.get(name.lower())
        if row is None:
            raise field_error('subjects', f'Subject {name} is not part of this result.')
        if 'maximum_marks' in entry and entry['maximum_marks'] is not None:
            row.maximum_marks = entry['maximum_marks']
        if entry.get('is_absent'):
            row.is_absent, row.obtained_marks = True, None
        elif 'obtained_marks' in entry:
            if entry['obtained_marks'] is not None and not 0 <= entry['obtained_marks'] <= row.maximum_marks:
                raise field_error('subjects', f'{name}: marks must be between 0 and {row.maximum_marks}.')
            row.is_absent, row.obtained_marks = False, entry['obtained_marks']
        if 'remarks' in entry:
            row.remarks = entry['remarks'] or ''
    evaluate(result, list(rows.values()), result.grading_scheme)
    for row in rows.values():
        row.save()
    result.save()


# ---------------------------------------------------------------------------
# Verify / publish / withhold / correct
# ---------------------------------------------------------------------------
def _move(queryset, from_status, to_status, user):
    now = timezone.now()
    moved, refused = [], []
    for result in queryset.filter(publication_status=from_status):
        if to_status == 'VERIFIED' and result.result_status == 'PENDING':
            refused.append({'id': result.id, 'reason': 'Marks are missing (result PENDING).'})
            continue
        ensure_writable(result.academic_year, 'results')
        result.publication_status = to_status
        if to_status == 'VERIFIED':
            result.verified_by, result.verified_at = user, now
        else:
            result.published_by, result.published_at = user, now
        result.save()
        moved.append(result.id)
    return moved, refused


def verify(queryset, user):
    with transaction.atomic():
        moved, refused = _move(queryset, 'DRAFT', 'VERIFIED', user)
    if not moved and not refused:
        raise ServiceError('No DRAFT result matches.', status_code=http.HTTP_409_CONFLICT)
    return moved, refused


def publish(queryset, user):
    with transaction.atomic():
        moved, _ = _move(queryset, 'VERIFIED', 'PUBLISHED', user)
    if not moved:
        raise ServiceError('No VERIFIED result matches. Verify the results first.', status_code=http.HTTP_409_CONFLICT)
    return moved


SNAPSHOT = ('total_marks', 'obtained_marks', 'percentage', 'grade', 'result_status', 'rank', 'publication_status',
            'standard_snapshot', 'division_snapshot', 'roll_number_snapshot', 'student_name_snapshot', 'remarks',
            'version')


def snapshot(result):
    from competitive_exam.services import _jsonable
    data = {k: getattr(result, k) for k in SNAPSHOT}
    data['subjects'] = [{'subject_name': s.subject_name_snapshot, 'maximum_marks': s.maximum_marks,
                         'obtained_marks': s.obtained_marks, 'is_absent': s.is_absent, 'grade': s.grade,
                         'result_status': s.result_status} for s in result.subjects.all()]
    return _jsonable(data)


def correct(request, result, data):
    if not is_admin_role(request):
        raise ServiceError('Only an admin can correct a published result.', status_code=http.HTTP_403_FORBIDDEN)
    if result.publication_status not in VISIBLE:
        raise ServiceError('Only a published result is corrected; a DRAFT is edited with result/subject-update/.',
                           status_code=http.HTTP_409_CONFLICT)
    from school_attendance.closed_year import closed_year_override
    locked = result.academic_year.is_locked
    if locked and user_role(request) != 'SUPERADMIN':
        ensure_writable(result.academic_year, 'results')
    before = snapshot(result)
    reason = data['reason'].strip()
    with (closed_year_override(reason) if locked else _Null()), transaction.atomic():
        if data.get('subjects'):
            _apply_subjects(result, data['subjects'])
        for key in ('remarks', 'roll_number_snapshot', 'student_name_snapshot'):
            if key in data:
                setattr(result, key, data[key])
        after = snapshot(result)
        changed = sorted(k for k in after if after[k] != before[k] and k not in ('version', 'publication_status'))
        if not changed:
            raise ServiceError('Nothing to correct.', errors={'reason': ['No value differs from the result.']})
        result.version += 1
        result.publication_status = 'CORRECTED'
        result.save()
        FinalAcademicResultRevision.objects.create(school_id=result.school_id, final_result=result,
                                                   version=result.version - 1, previous_snapshot=before,
                                                   changed_fields=changed, reason=reason,
                                                   corrected_by=actor_of(request))
    return result


def withhold(request, result, reason):
    ensure_writable(result.academic_year, 'results')
    if result.publication_status == 'WITHHELD':
        return result
    with transaction.atomic():
        FinalAcademicResultRevision.objects.create(school_id=result.school_id, final_result=result,
                                                   version=result.version, previous_snapshot=snapshot(result),
                                                   changed_fields=['publication_status'], reason=reason,
                                                   corrected_by=actor_of(request))
        result.publication_status, result.version = 'WITHHELD', result.version + 1
        result.save()
    return result


class _Null:
    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
def results_queryset(request, params, school_id):
    """Filters: academic_year_id, standard, division, examination_id, result_type, publication_status,
    result_status, student_id, classroom_id, search. Students: own published; teachers: own classes."""
    from .services import get_year
    queryset = FinalAcademicResult.all_objects.select_related('academic_year', 'examination')
    if school_id is not None:
        queryset = queryset.filter(school_id=school_id)
    if params.get('academic_year_id'):
        queryset = queryset.filter(academic_year=get_year(request, params['academic_year_id']))
    if params.get('standard'):
        queryset = queryset.filter(standard_snapshot__iexact=str(params['standard']).strip())
    if params.get('division'):
        queryset = queryset.filter(division_snapshot__iexact=str(params['division']).strip())
    for key in ('examination_id', 'result_type', 'publication_status', 'result_status', 'student_id',
                'classroom_id'):
        if params.get(key) not in (None, ''):
            queryset = queryset.filter(**{key: params[key]})
    search = str(params.get('search') or '').strip()
    if search:
        queryset = queryset.filter(Q(student_name_snapshot__icontains=search)
                                   | Q(admission_number_snapshot__iexact=search)
                                   | Q(roll_number_snapshot__iexact=search))
    role = user_role(request)
    if role == 'STUDENT':
        own = getattr(getattr(request.user, 'profile', None), 'pk', None)
        queryset = queryset.filter(student_id=own, publication_status__in=VISIBLE)
    elif role == 'TEACHER':
        from school_classroom.services import teacher_classroom_ids
        queryset = queryset.filter(classroom_id__in=teacher_classroom_ids(request))
    return queryset


def statistics(queryset):
    """Pass / fail counts from verified data; None (not 0) when nothing was recorded."""
    rows = queryset.filter(publication_status__in=VERIFIED_OR_LATER)
    counts = dict(rows.order_by().values('result_status').annotate(n=Count('id')).values_list('result_status', 'n'))
    appeared = sum(n for s, n in counts.items() if s in ('PASS', 'FAIL'))
    total = sum(counts.values())
    average = rows.filter(percentage__isnull=False).aggregate(avg=Avg('percentage'))['avg']
    return {
        'data_available': total > 0,
        'total_results': total,
        'appeared': appeared if total else None,
        'passed': counts.get('PASS', 0) if total else None,
        'failed': counts.get('FAIL', 0) if total else None,
        'absent': counts.get('ABSENT', 0) if total else None,
        'withheld': counts.get('WITHHELD', 0) if total else None,
        'pass_percentage': q2(Decimal(counts.get('PASS', 0)) * 100 / appeared) if appeared else None,
        'average_percentage': q2(average) if average is not None else None,
    }


def merit(queryset, limit=None):
    """Ordered by percentage; equal percentage = same position (1, 2, 2, 4)."""
    rows = list(queryset.filter(result_status='PASS', percentage__isnull=False).order_by('-percentage',
                                                                                        'student_name_snapshot'))
    out, previous, position = [], None, 0
    for index, result in enumerate(rows, start=1):
        if result.percentage != previous:
            position = index
        previous = result.percentage
        out.append((position, result))
    return out[:limit] if limit else out


# ---------------------------------------------------------------------------
# Alumni / former students
# ---------------------------------------------------------------------------
def alumni_queryset(request, school_id, params):
    from student_profile.models import StudentEnrollment, StudentProfile

    from .services import get_year
    exited = StudentEnrollment.all_objects.filter(status__in=EXIT_STATUSES).values('student_id')
    queryset = StudentProfile.all_objects.select_related(None).filter(Q(is_active=False) | Q(pk__in=exited))
    if school_id is not None:
        queryset = queryset.filter(school_id=school_id)
    if params.get('student_id'):
        queryset = queryset.filter(pk=params['student_id'])
    if params.get('gr_number'):
        queryset = queryset.filter(register_no__iexact=str(params['gr_number']).strip())
    if params.get('admission_number'):
        value = str(params['admission_number']).strip()
        match = Q(student_id_no__iexact=value) | Q(register_no__iexact=value)
        if value.isdigit():
            match |= Q(admission_form_id=int(value))
        queryset = queryset.filter(match)
    if params.get('name'):
        for part in str(params['name']).split():
            queryset = queryset.filter(Q(first_name__icontains=part) | Q(middle_name__icontains=part)
                                       | Q(last_name__icontains=part))
    enrol = StudentEnrollment.all_objects.all()
    filtered = False
    if params.get('academic_year_id'):
        enrol = enrol.filter(year_q(get_year(request, params['academic_year_id'])))
        filtered = True
    if params.get('standard'):
        enrol, filtered = enrol.filter(standard__iexact=str(params['standard']).strip()), True
    if params.get('division'):
        enrol, filtered = enrol.filter(division__iexact=str(params['division']).strip()), True
    if filtered:
        queryset = queryset.filter(pk__in=enrol.values('student_id'))
    return queryset.order_by('last_name', 'first_name', 'id')


def alumni_row(student):
    from student_profile.models import StudentEnrollment, StudentPromotionHistory
    rows = list(StudentEnrollment.all_objects.filter(student=student).select_related('academic_year_ref'))
    rows.sort(key=lambda r: r.academic_year_ref.year_range if r.academic_year_ref_id else r.academic_year)
    last = rows[-1] if rows else None
    exit_row = StudentPromotionHistory.all_objects.filter(student=student, promotion_type__in=(
        'TRANSFER', 'COMPLETE', 'LEAVE')).order_by('-created_at').first()
    return {
        'student_id': student.pk, 'student_name': full_name(student), 'gr_number': student.register_no,
        'admission_number': student.student_id_no, 'admission_date': student.admission_date,
        'school_left_date': student.school_left_date, 'is_active': student.is_active,
        'has_login': bool(student.user_id), 'exit_type': exit_row.promotion_type if exit_row else (
            last.status if last and last.status in EXIT_STATUSES else None),
        'last_academic_year': last.academic_year if last else student.academic_year,
        'last_standard': last.standard if last else student.standard,
        'last_division': last.division if last else student.division,
        'years_on_record': [r.academic_year for r in rows],
        'results_on_record': FinalAcademicResult.all_objects.filter(student=student).count(),
    }


# ---------------------------------------------------------------------------
# Unified student history (read only, built from existing tables)
# ---------------------------------------------------------------------------
def unified_history(request, student, year=None):
    from competitive_exam.services import student_history as exam_history
    from sports_management.services import student_sports_history
    from student_profile.models import StudentEnrollment, StudentPromotionHistory
    student_view = user_role(request) == 'STUDENT'
    enrollments = StudentEnrollment.all_objects.filter(student=student).select_related('academic_year_ref')
    promotions = StudentPromotionHistory.all_objects.filter(student=student).select_related(
        'from_academic_year', 'to_academic_year', 'from_classroom', 'to_classroom')
    results = FinalAcademicResult.all_objects.filter(student=student).select_related(
        'academic_year', 'examination').prefetch_related('subjects')
    if student_view:
        results = results.filter(publication_status__in=VISIBLE)
    if year is not None:
        enrollments = enrollments.filter(year_q(year))
        promotions = promotions.filter(from_academic_year=year)
        results = results.filter(academic_year=year)
    competitive, competitive_awards = exam_history(request, student, year)
    sports = student_sports_history(student, year, published_only=student_view)
    enrollment_rows = sorted(enrollments, key=lambda e: e.academic_year_ref.year_range if e.academic_year_ref_id
                             else e.academic_year)
    return {
        'student_id': student.pk,
        'student_name': full_name(student),
        'gr_number': student.register_no,
        'is_active': student.is_active,
        'current_academic_year': student.academic_year,
        'current_standard': student.standard,
        'current_division': student.division,
        'enrollment_history': [{'academic_year': e.academic_year, 'academic_year_id': e.academic_year_ref_id,
                                'standard': e.standard, 'division': e.division, 'roll_number': e.roll_number,
                                'status': {'STUDYING': 'ENROLLED', 'DETAINED': 'REPEATED'}.get(e.status, e.status)}
                               for e in enrollment_rows],
        'academic_history': [{
            'result_id': r.id, 'academic_year': r.academic_year.year_range, 'result_type': r.result_type,
            'examination': r.examination.name if r.examination_id else None, 'standard': r.standard_snapshot,
            'division': r.division_snapshot, 'roll_number': r.roll_number_snapshot, 'total_marks': r.total_marks,
            'obtained_marks': r.obtained_marks, 'percentage': r.percentage, 'grade': r.grade,
            'result_status': r.result_status, 'rank': r.rank, 'publication_status': r.publication_status,
            'subjects': [{'subject': s.subject_name_snapshot, 'maximum_marks': s.maximum_marks,
                          'obtained_marks': s.obtained_marks, 'grade': s.grade, 'result_status': s.result_status,
                          'is_absent': s.is_absent} for s in r.subjects.all()]}
            for r in results.order_by('academic_year__year_range', 'result_type', 'id')],
        'competitive_exam_history': competitive,
        'sports_history': {key: sports[key] for key in ('team_memberships', 'tournament_participation',
                                                         'event_results')},
        'achievements': {'competitive_exam': competitive_awards, 'sports_awards': sports['awards'],
                         'sports_achievements': sports['achievements']},
        'promotion_history': [{'from_academic_year': p.from_academic_year.year_range,
                               'to_academic_year': p.to_academic_year.year_range if p.to_academic_year_id else None,
                               'promotion_type': p.promotion_type, 'decision_basis': p.decision_basis,
                               'from_class': f'{p.from_classroom.standard} {p.from_classroom.division}'
                               if p.from_classroom_id else None,
                               'to_class': f'{p.to_classroom.standard} {p.to_classroom.division}'
                               if p.to_classroom_id else None, 'promotion_date': p.promotion_date}
                              for p in promotions.order_by('created_at')],
    }


# ---------------------------------------------------------------------------
# Marksheet documents
# ---------------------------------------------------------------------------
def _next_version(student, year):
    last = HistoricalMarksheetDocument.all_objects.filter(student=student, academic_year=year) \
        .order_by('-version').first()
    return (last.version + 1) if last else 1


def add_document(request, year, student, file_obj, document_type='UPLOADED', final_result=None, remarks='',
                 filename=None, size=None, content_type=''):
    if student.school_id != year.school_id:
        raise field_error('student_id', 'The student belongs to another school.')
    with transaction.atomic():
        HistoricalMarksheetDocument.all_objects.filter(student=student, academic_year=year, is_current=True) \
            .update(is_current=False)
        return HistoricalMarksheetDocument.objects.create(
            school_id=year.school_id, academic_year=year, student=student, final_result=final_result,
            document_type=document_type, file=file_obj, original_filename=(filename or file_obj.name)[:255],
            content_type=content_type[:100], file_size=size if size is not None else file_obj.size,
            version=_next_version(student, year), is_current=True, remarks=remarks or '',
            uploaded_by=actor_of(request))


def marksheet_pdf(result):
    from django.utils.html import escape

    from school_attendance.exports import html_to_pdf
    rows = ''.join(
        f'<tr><td>{escape(s.subject_name_snapshot)}</td><td>{s.maximum_marks}</td>'
        f'<td>{"AB" if s.is_absent else (s.obtained_marks if s.obtained_marks is not None else "")}</td>'
        f'<td>{escape(s.grade)}</td><td>{s.result_status}</td></tr>' for s in result.subjects.all())
    title = result.examination.name if result.examination_id else f'{result.result_type.title()} result'
    html = (f'<html><head><meta charset="utf-8"><style>body{{font-family:sans-serif;font-size:12px}}'
            f'table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #888;padding:4px}}</style></head>'
            f'<body><h2>Marksheet - {escape(title)} ({escape(result.academic_year.year_range)})</h2>'
            f'<p>Name: {escape(result.student_name_snapshot)} | Class: {escape(result.standard_snapshot)} '
            f'{escape(result.division_snapshot)} | Roll no.: {escape(result.roll_number_snapshot)} | '
            f'GR no.: {escape(result.admission_number_snapshot)}</p>'
            f'<table><tr><th>Subject</th><th>Max</th><th>Obtained</th><th>Grade</th><th>Status</th></tr>{rows}</table>'
            f'<p>Total: {result.obtained_marks if result.obtained_marks is not None else "-"} / {result.total_marks} '
            f'| Percentage: {result.percentage if result.percentage is not None else "-"} | Grade: '
            f'{escape(result.grade)} | Result: {result.result_status} | Version {result.version} '
            f'({result.publication_status})</p></body></html>')
    return html_to_pdf(html)
