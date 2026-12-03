"""
Batch 9: historical data import (CSV / Excel).

    template -> upload (validated at once, nothing imported) -> preview (valid rows + row errors)
    -> confirm (imports the valid rows) -> status / history / error report

Safety
  - .csv / .xlsx only, at most 5 MB and 5000 data rows; Excel formulas are refused and text
    cells starting with = + - @ are refused (spreadsheet formula injection)
  - the same file (SHA-256) cannot be imported twice for the same school and import type
  - nothing is invented: unknown students, academic years, examinations, tournaments or
    teams are row errors; empty marks stay empty
  - existing rows are never overwritten (reported as skipped)
  - closed academic years: only a super admin may import into them, with a stored reason
  - imported results are DRAFT: they are verified and published with the normal APIs
Large files are processed inside the request (bounded by the row limit); the existing Celery
setup is not needed for 5000 rows.
"""
import csv
import hashlib
import io
import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status as http

from school_attendance.academic_year import normalize_year
from school_attendance.api import ServiceError, field_error

from .history_models import FinalAcademicResult, FinalAcademicResultSubject, HistoricalImportJob
from .services import actor_of, user_role

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
FORMULA_START = ('=', '+', '@', '\t', '\r')

# column, required, kind
COLUMNS = {
    'ACADEMIC_RESULTS': [
        ('academic_year', False, 'text'), ('student_id', False, 'int'), ('gr_number', False, 'text'),
        ('standard', True, 'text'), ('division', False, 'text'), ('roll_number', False, 'text'),
        ('examination_name', False, 'text'), ('result_type', False, 'choice:EXAM,ANNUAL,SUPPLEMENTARY'),
        ('subject_name', True, 'text'), ('maximum_marks', True, 'decimal'), ('obtained_marks', False, 'decimal'),
        ('is_absent', False, 'bool'), ('grade', False, 'text'),
        ('result_status', False, 'choice:PASS,FAIL,ABSENT,WITHHELD'), ('remarks', False, 'text'),
    ],
    'ENROLLMENT_HISTORY': [
        ('academic_year', False, 'text'), ('student_id', False, 'int'), ('gr_number', False, 'text'),
        ('standard', True, 'text'), ('division', True, 'text'), ('roll_number', False, 'text'),
        ('enrollment_status', False, 'choice:ENROLLED,PROMOTED,REPEATED,TRANSFERRED,LEFT,COMPLETED'),
        ('enrollment_date', False, 'date'), ('remarks', False, 'text'),
    ],
    'COMPETITIVE_RESULTS': [
        ('academic_year', False, 'text'), ('student_id', False, 'int'), ('gr_number', False, 'text'),
        ('exam_code', True, 'text'), ('exam_title', False, 'text'), ('obtained_marks', False, 'decimal'),
        ('total_marks', False, 'decimal'), ('qualification_status', False, 'choice:QUALIFIED,NOT_QUALIFIED,ABSENT,PENDING'),
        ('school_rank', False, 'int'), ('taluka_rank', False, 'int'), ('district_rank', False, 'int'),
        ('state_rank', False, 'int'), ('national_rank', False, 'int'), ('external_result_reference', False, 'text'),
        ('remarks', False, 'text'),
    ],
    'SPORTS_WINNERS': [
        ('academic_year', False, 'text'), ('student_id', False, 'int'), ('gr_number', False, 'text'),
        ('team_code', False, 'text'), ('tournament_code', False, 'text'),
        ('award_category', True, 'choice:WINNER,RUNNER_UP,THIRD_PLACE,BEST_PLAYER,BEST_BATSMAN,BEST_BOWLER,'
                                 'PLAYER_OF_THE_MATCH,PLAYER_OF_THE_TOURNAMENT,PARTICIPATION,CUSTOM'),
        ('event_name', False, 'text'), ('position', False, 'int'), ('medal_type', False, 'choice:GOLD,SILVER,BRONZE,OTHER'),
        ('award_name', False, 'text'),
        ('award_level', False, 'choice:SCHOOL,TALUKA,DISTRICT,DIVISION,STATE,NATIONAL,INTERNATIONAL'),
        ('award_date', True, 'date'), ('external_reference', False, 'text'), ('remarks', False, 'text'),
    ],
}
NOTES = [
    'One row per record (academic results: one row per subject).',
    'academic_year like 2019-2020; it must already exist for the school (it is never created by the import).',
    'Identify the student by student_id or gr_number (register number); both must agree when both are given.',
    'Leave obtained_marks empty only when is_absent is TRUE. Dates as YYYY-MM-DD.',
    'Formulas and text starting with = + - @ are refused.',
]


# ---------------------------------------------------------------------------
# Templates and reading
# ---------------------------------------------------------------------------
def template(import_type, fmt):
    from school_attendance.exports import CONTENT_TYPES, bytes_download, rows_to_csv, rows_to_xlsx
    columns = [(name, name) for name, _, _ in COLUMNS[import_type]]
    if fmt == 'xlsx':
        required = ['Required columns: ' + ', '.join(n for n, req, _ in COLUMNS[import_type] if req)]
        return bytes_download(rows_to_xlsx(columns, [], import_type.lower(), notes=NOTES + required),
                              f'{import_type.lower()}_template.xlsx', CONTENT_TYPES['.xlsx'])
    return bytes_download(rows_to_csv(columns, []), f'{import_type.lower()}_template.csv', 'text/csv; charset=utf-8')


def read_file(upload):
    """(rows as dicts with lower-case headers, sha256). Field errors for bad files."""
    name = getattr(upload, 'name', '') or ''
    ext = os.path.splitext(name)[1].lower()
    if ext not in ('.csv', '.xlsx'):
        raise field_error('file', 'Upload a .csv or .xlsx file.')
    if upload.size > MAX_BYTES:
        raise field_error('file', 'The file is larger than 5 MB.')
    data = upload.read()
    upload.seek(0)
    digest = hashlib.sha256(data).hexdigest()
    if ext == '.csv':
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            raise field_error('file', 'Save the CSV as UTF-8.')
        reader = csv.reader(io.StringIO(text))
        table = [row for row in reader]
    else:
        if not data.startswith(b'PK'):
            raise field_error('file', 'The file is not a valid .xlsx workbook.')
        from openpyxl import load_workbook
        try:
            book = load_workbook(io.BytesIO(data), read_only=True, data_only=False)
        except Exception:  # noqa: BLE001 - corrupt workbook
            raise field_error('file', 'The workbook could not be read.')
        sheet = book.worksheets[0]
        table = []
        for row in sheet.iter_rows():
            values = []
            for cell in row:
                if cell.data_type == 'f':
                    raise field_error('file', f'Cell {cell.coordinate} contains a formula; formulas are not allowed.')
                values.append(cell.value)
            table.append(values)
            if len(table) > MAX_ROWS + 1:
                break
    table = [r for r in table if any(v not in (None, '') for v in r)]
    if not table:
        raise field_error('file', 'The file is empty.')
    header = [str(h or '').strip().lower() for h in table[0]]
    if len(table) - 1 > MAX_ROWS:
        raise field_error('file', f'At most {MAX_ROWS} data rows per file.')
    rows = [{header[i]: row[i] if i < len(row) else None for i in range(len(header)) if header[i]}
            for row in table[1:]]
    return header, rows, digest


def _cell(value, kind):
    """Typed value or raise ValueError(message)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, str):
        value = value.strip()
        if value.startswith(FORMULA_START) or (value.startswith('-') and kind == 'text'):
            raise ValueError('Text starting with = + - @ is not allowed.')
    if kind == 'text':
        return str(value)[:255]
    if kind == 'int':
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            raise ValueError('A whole number is required.')
        if number != number.to_integral_value() or number < 0:
            raise ValueError('A whole number (0 or more) is required.')
        return int(number)
    if kind == 'decimal':
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            raise ValueError('A number is required.')
        if number < 0:
            raise ValueError('The number cannot be negative.')
        return number.quantize(Decimal('0.01'))
    if kind == 'date':
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        try:
            return datetime.strptime(str(value), '%Y-%m-%d').date()
        except ValueError:
            raise ValueError('Use the date format YYYY-MM-DD.')
    if kind == 'bool':
        text = str(value).strip().lower()
        if text in ('1', 'true', 'yes', 'y'):
            return True
        if text in ('0', 'false', 'no', 'n'):
            return False
        raise ValueError('Use TRUE or FALSE.')
    if kind.startswith('choice:'):
        options = kind[7:].split(',')
        text = str(value).strip().upper()
        if text not in options:
            raise ValueError(f'Use one of: {", ".join(options)}.')
        return text
    return value


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
class Lookups:
    """Cached, school-scoped lookups (no query per row for repeated values)."""

    def __init__(self, school_id, default_year):
        from student_profile.models import StudentProfile

        from .models import AcademicYear
        self.school_id, self.default_year = school_id, default_year
        self.years = {y.year_range: y for y in AcademicYear.all_objects.filter(school_id=school_id)}
        self.students = StudentProfile.all_objects.select_related(None).filter(school_id=school_id)
        self._by_id, self._by_gr = {}, {}

    def year(self, label):
        if not label:
            if self.default_year is None:
                raise ValueError('academic_year is required (no academic year was chosen for the import).')
            return self.default_year
        year = self.years.get(normalize_year(str(label)))
        if year is None:
            raise ValueError(f'Academic year {label} does not exist for this school.')
        if self.default_year is not None and year.id != self.default_year.id:
            raise ValueError(f'This import is for {self.default_year.year_range}.')
        return year

    def student(self, student_id, gr_number):
        if student_id is None and not gr_number:
            raise ValueError('Give student_id or gr_number.')
        by_id = by_gr = None
        if student_id is not None:
            if student_id not in self._by_id:
                self._by_id[student_id] = self.students.filter(pk=student_id).first()
            by_id = self._by_id[student_id]
            if by_id is None:
                raise ValueError(f'No student {student_id} in this school.')
        if gr_number:
            if gr_number not in self._by_gr:
                matches = list(self.students.filter(register_no__iexact=gr_number)[:2])
                self._by_gr[gr_number] = matches[0] if len(matches) == 1 else (None if not matches else 'MANY')
            by_gr = self._by_gr[gr_number]
            if by_gr is None:
                raise ValueError(f'No student with GR number {gr_number}.')
            if by_gr == 'MANY':
                raise ValueError(f'GR number {gr_number} matches more than one student; use student_id.')
        if by_id is not None and by_gr is not None and by_id.pk != by_gr.pk:
            raise ValueError('student_id and gr_number point to different students.')
        return by_id or by_gr


def validate_rows(import_type, school_id, default_year, header, rows):
    """(valid normalized rows, errors [{row, field, message}])"""
    spec = COLUMNS[import_type]
    missing = [name for name, required, _ in spec if required and name not in header]
    if missing:
        raise ServiceError('Validation failed.', errors={'file': [f'Missing required columns: {", ".join(missing)}.']})
    look = Lookups(school_id, default_year)
    valid, errors, seen = [], [], set()
    for number, raw in enumerate(rows, start=2):
        row, row_errors = {'row': number}, []
        for name, required, kind in spec:
            try:
                row[name] = _cell(raw.get(name), kind)
            except ValueError as exc:
                row_errors.append({'row': number, 'field': name, 'message': str(exc)})
                continue
            if required and row[name] is None:
                row_errors.append({'row': number, 'field': name, 'message': 'This value is required.'})
        if not row_errors:
            try:
                year = look.year(row.get('academic_year'))
                student = look.student(row.get('student_id'), row.get('gr_number'))
                row['academic_year_id'], row['academic_year'] = year.id, year.year_range
                if student is not None:
                    row['student_id'], row['student_name'] = student.pk, ' '.join(
                        p for p in (student.first_name, student.last_name) if p)
                CHECKS[import_type](row, look, year, seen)
            except ValueError as exc:
                row_errors.append({'row': number, 'field': getattr(exc, 'field', 'row'), 'message': str(exc)})
        if row_errors:
            errors.extend(row_errors)
        else:
            valid.append(row)
    return valid, errors


def _err(message, field):
    exc = ValueError(message)
    exc.field = field
    return exc


def _check_academic(row, look, year, seen):
    from .models import ExamMaster
    result_type = row.get('result_type') or ('ANNUAL' if not row.get('examination_name') else 'EXAM')
    exam_id = 0
    if result_type != 'ANNUAL':
        if not row.get('examination_name'):
            raise _err('examination_name is required for EXAM / SUPPLEMENTARY results.', 'examination_name')
        exams = list(ExamMaster.all_objects.filter(school_id=look.school_id, year=year,
                                                   name__iexact=row['examination_name'])[:2])
        if len(exams) != 1:
            raise _err(f'Examination "{row["examination_name"]}" '
                       f'{"is ambiguous" if exams else "does not exist"} in {year.year_range}.', 'examination_name')
        exam_id = exams[0].id
    if row['maximum_marks'] <= 0:
        raise _err('maximum_marks must be greater than 0.', 'maximum_marks')
    if row.get('is_absent'):
        if row.get('obtained_marks') is not None:
            raise _err('An absent subject has no obtained_marks.', 'obtained_marks')
    elif row.get('obtained_marks') is None:
        raise _err('obtained_marks is required unless is_absent is TRUE (marks are never invented).', 'obtained_marks')
    elif row['obtained_marks'] > row['maximum_marks']:
        raise _err('obtained_marks cannot exceed maximum_marks.', 'obtained_marks')
    key = (row['student_id'], year.id, result_type, exam_id, row['subject_name'].lower())
    if key in seen:
        raise _err('This subject appears twice for the same student and result.', 'subject_name')
    seen.add(key)
    row['result_type'], row['examination_id'] = result_type, exam_id or None
    row['result_key'] = f'{result_type}:{exam_id}'
    row['action'] = 'SKIP_EXISTS' if FinalAcademicResult.all_objects.filter(
        student_id=row['student_id'], academic_year=year, result_key=row['result_key']).exists() else 'CREATE'


def _check_enrollment(row, look, year, seen):
    from student_profile.models import StudentEnrollment

    from .services import year_q
    key = (row['student_id'], year.id)
    if key in seen:
        raise _err('The student appears twice for this academic year.', 'student_id')
    seen.add(key)
    row['action'] = 'SKIP_EXISTS' if StudentEnrollment.all_objects.filter(
        year_q(year), student_id=row['student_id']).exists() else 'CREATE'


def _check_competitive(row, look, year, seen):
    from competitive_exam.models import CompetitiveExam, CompetitiveExamResult
    exams = CompetitiveExam.all_objects.filter(school_id=look.school_id, academic_year=year,
                                               exam_master__exam_code__iexact=row['exam_code'])
    if row.get('exam_title'):
        exams = exams.filter(exam_title__iexact=row['exam_title'])
    exams = list(exams[:2])
    if len(exams) != 1:
        raise _err(f'Competitive exam {row["exam_code"]} {"is ambiguous (add exam_title)" if exams else "not found"} '
                   f'in {year.year_range}.', 'exam_code')
    if any(row.get(k) for k in ('taluka_rank', 'district_rank', 'state_rank', 'national_rank')) and \
            not row.get('external_result_reference'):
        raise _err('External ranks need external_result_reference.', 'external_result_reference')
    if row.get('obtained_marks') is not None and row.get('total_marks') is not None and \
            row['obtained_marks'] > row['total_marks']:
        raise _err('obtained_marks cannot exceed total_marks.', 'obtained_marks')
    key = (row['student_id'], exams[0].id)
    if key in seen:
        raise _err('The student appears twice for this exam.', 'student_id')
    seen.add(key)
    row['competitive_exam_id'] = exams[0].id
    row['action'] = 'SKIP_EXISTS' if CompetitiveExamResult.all_objects.filter(
        competitive_exam=exams[0], student_id=row['student_id']).exists() else 'CREATE'


def _check_sports(row, look, year, seen):
    from sports_management.models import SportsTeam, Tournament, TournamentAward, TournamentTeamRegistration
    tournament = team = None
    if row.get('tournament_code'):
        tournament = Tournament.all_objects.filter(school_id=look.school_id, academic_year=year,
                                                   tournament_code__iexact=row['tournament_code']).first()
        if tournament is None:
            raise _err(f'Tournament {row["tournament_code"]} not found in {year.year_range}.', 'tournament_code')
    if row.get('team_code'):
        team = SportsTeam.all_objects.filter(school_id=look.school_id, academic_year=year,
                                             team_code__iexact=row['team_code']).first()
        if team is None:
            raise _err(f'Team {row["team_code"]} not found in {year.year_range}.', 'team_code')
        if tournament is not None and not TournamentTeamRegistration.all_objects.filter(
                tournament=tournament, team=team, registration_status='APPROVED').exists():
            raise _err('The team is not an approved participant of the tournament.', 'team_code')
    if team is None and row.get('student_id') is None:
        raise _err('Give the student (student_id / gr_number) or team_code.', 'student_id')
    if tournament is None and not row.get('external_reference'):
        raise _err('Without a tournament_code an external_reference is required.', 'external_reference')
    if tournament is None and row.get('student_id') is None:
        raise _err('An achievement without a tournament belongs to a student.', 'student_id')
    if tournament is not None and team is None and row.get('student_id') is not None:
        from sports_management.services import _eligible_student
        if not _eligible_student(tournament, row['student_id'], row.get('event_name') or ''):
            raise _err('The student is not an approved participant of the tournament.', 'student_id')
    if tournament is None and not (row.get('award_name') or row.get('event_name')):
        raise _err('award_name is required for an external achievement.', 'award_name')
    key = (row.get('tournament_code'), row['award_category'], row.get('event_name'), row.get('team_code'),
           row.get('student_id'))
    if key in seen:
        raise _err('This award appears twice in the file.', 'award_category')
    seen.add(key)
    row['tournament_id'] = tournament.id if tournament else None
    row['team_id'] = team.id if team else None
    exists = tournament is not None and TournamentAward.all_objects.filter(
        tournament=tournament, award_category=row['award_category'], event_name__iexact=row.get('event_name') or '',
        team=team, student_id=None if team else row.get('student_id'), is_active=True).exists()
    row['action'] = 'SKIP_EXISTS' if exists else 'CREATE'


CHECKS = {'ACADEMIC_RESULTS': _check_academic, 'ENROLLMENT_HISTORY': _check_enrollment,
          'COMPETITIVE_RESULTS': _check_competitive, 'SPORTS_WINNERS': _check_sports}


def _json_rows(rows):
    from competitive_exam.services import _jsonable
    return [_jsonable(r) for r in rows]


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------
def upload(request, school_id, import_type, file_obj, year=None, allow_closed_year=False, reason=''):
    if file_obj is None:
        raise field_error('file', 'A file is required.')
    if allow_closed_year and user_role(request) != 'SUPERADMIN':
        raise ServiceError('Only a super admin may import into a closed academic year.',
                           status_code=http.HTTP_403_FORBIDDEN)
    if allow_closed_year and len((reason or '').strip()) < 10:
        raise field_error('override_reason', 'Give the reason (at least 10 characters) for importing into a closed '
                                             'academic year.')
    if year is not None and year.is_locked and not allow_closed_year:
        raise ServiceError(f'Academic year {year.year_range} is {year.status}; only a super admin import with a reason '
                           f'is allowed.', status_code=http.HTTP_409_CONFLICT)
    header, rows, digest = read_file(file_obj)
    if HistoricalImportJob.all_objects.filter(school_id=school_id, import_type=import_type, file_hash=digest,
                                              status__in=('PROCESSING', 'COMPLETED', 'PARTIALLY_COMPLETED')).exists():
        raise ServiceError('This file was already imported.', status_code=http.HTTP_409_CONFLICT,
                           errors={'file': ['The same file (identical content) was imported before.']})
    valid, errors = validate_rows(import_type, school_id, year, header, rows)
    job = HistoricalImportJob.objects.create(
        school_id=school_id, academic_year=year, import_type=import_type, source_file=file_obj,
        original_filename=file_obj.name[:255], file_hash=digest, total_rows=len(rows), valid_rows=len(valid),
        invalid_rows=len({e['row'] for e in errors}), status='VALIDATED' if valid else 'FAILED',
        errors=_json_rows(errors), preview=_json_rows(valid), allow_closed_year=bool(allow_closed_year),
        override_reason=(reason or '').strip(), imported_by=actor_of(request))
    return job


def confirm(request, job, grading_scheme=None):
    """Import the valid rows of a VALIDATED job (once)."""
    from school_attendance.closed_year import closed_year_override
    with transaction.atomic():
        job = HistoricalImportJob.all_objects.select_for_update().get(pk=job.pk)
        if job.status != 'VALIDATED':
            raise ServiceError(f'The import is {job.status}; only a VALIDATED import can be confirmed.',
                               status_code=http.HTTP_409_CONFLICT)
        if job.allow_closed_year and user_role(request) != 'SUPERADMIN':
            raise ServiceError('This import into a closed year must be confirmed by a super admin.',
                               status_code=http.HTTP_403_FORBIDDEN)
        job.status = 'PROCESSING'
        job.save(update_fields=['status'])
    importer = IMPORTERS[job.import_type]
    imported, skipped, failures = 0, 0, []
    context = closed_year_override(job.override_reason) if job.allow_closed_year else _Null()
    with context:
        for group in importer['group'](job.preview):
            if group[0].get('action') == 'SKIP_EXISTS':
                skipped += len(group)
                continue
            try:
                with transaction.atomic():
                    importer['save'](request, job, group, grading_scheme)
                imported += len(group)
            except (ServiceError, IntegrityError, ValueError) as exc:
                skipped += len(group)
                message = getattr(exc, 'msg', None) or str(exc)
                failures.extend({'row': r['row'], 'field': 'row', 'message': f'Not imported: {message}'} for r in group)
            except Exception as exc:  # noqa: BLE001 - e.g. a closed year: reported per row, not a crash
                skipped += len(group)
                message = getattr(exc, 'msg', None) or 'The row could not be saved.'
                failures.extend({'row': r['row'], 'field': 'row', 'message': f'Not imported: {message}'} for r in group)
    job.imported_rows, job.skipped_rows = imported, skipped
    job.errors = list(job.errors) + failures
    job.status = ('COMPLETED' if imported and not skipped and not job.invalid_rows else
                  'PARTIALLY_COMPLETED' if imported else 'FAILED')
    job.completed_at = timezone.now()
    job.result_summary = {'imported_rows': imported, 'skipped_rows': skipped, 'failed_rows': len(failures)}
    job.save()
    return job


class _Null:
    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


def _single(rows):
    return [[r] for r in rows]


def _by_result(rows):
    groups = {}
    for r in rows:
        groups.setdefault((r['student_id'], r['academic_year_id'], r['result_key']), []).append(r)
    return list(groups.values())


def _save_academic(request, job, rows, scheme):
    from school_classroom.models import Classroom
    from student_profile.enrollment_service import enrollment_for_year
    from student_profile.models import StudentProfile

    from .history_services import _snapshot_from, evaluate
    from .models import AcademicYear
    first = rows[0]
    year = AcademicYear.all_objects.get(pk=first['academic_year_id'])
    student = StudentProfile.all_objects.get(pk=first['student_id'])
    if scheme is None:
        from .history_services import scheme_for
        scheme = scheme_for(job.school_id)
    enrollment = enrollment_for_year(student, year)
    snap = _snapshot_from(enrollment, student)
    snap.update({'standard_snapshot': first['standard'], 'division_snapshot': first.get('division') or '',
                 'roll_number_snapshot': (first.get('roll_number') or '')[:20]})
    from school_attendance.academic_year import year_variants
    room = Classroom.all_objects.filter(school_id=job.school_id, academic_year__in=year_variants(year.year_range),
                                        standard__iexact=first['standard'],
                                        division__iexact=first.get('division') or '').first()
    result = FinalAcademicResult(school_id=job.school_id, academic_year=year, student=student,
                                 student_enrollment=enrollment, examination_id=first.get('examination_id'),
                                 classroom=room, grading_scheme=scheme, result_type=first['result_type'],
                                 source='IMPORTED', import_job=job, created_by=actor_of(request),
                                 remarks=first.get('remarks') or '', **snap)
    subjects = [{'subject_name_snapshot': r['subject_name'], 'maximum_marks': Decimal(r['maximum_marks']),
                 'obtained_marks': None if r.get('obtained_marks') is None else Decimal(r['obtained_marks']),
                 'is_absent': bool(r.get('is_absent')), 'sequence': i, 'remarks': r.get('remarks') or ''}
                for i, r in enumerate(rows)]
    evaluate(result, subjects, scheme)
    for row, subject in zip(rows, subjects):   # an official historical grade in the file is kept as recorded
        if row.get('grade'):
            subject['grade'] = row['grade'][:10]
    if first.get('result_status'):
        result.result_status = first['result_status']
    if first.get('grade'):
        result.grade = first['grade'][:10]
    result.save()
    for subject in subjects:
        FinalAcademicResultSubject.objects.create(school_id=job.school_id, final_result=result, **subject)


def _save_enrollment(request, job, rows, scheme):
    from school_classroom.models import Classroom
    from student_profile.models import StudentEnrollment, StudentProfile

    from .models import AcademicYear
    from school_attendance.academic_year import year_variants
    row = rows[0]
    year = AcademicYear.all_objects.get(pk=row['academic_year_id'])
    student = StudentProfile.all_objects.get(pk=row['student_id'])
    room = Classroom.all_objects.filter(school_id=job.school_id, academic_year__in=year_variants(year.year_range),
                                        standard__iexact=row['standard'], division__iexact=row['division']).first()
    StudentEnrollment.objects.create(
        school_id=job.school_id, student=student, academic_year=year.year_range, academic_year_ref=year,
        classroom=room, standard=row['standard'], division=row['division'],
        roll_number=(row.get('roll_number') or '')[:10], status=row.get('enrollment_status') or 'ENROLLED',
        enrollment_date=row.get('enrollment_date'), remarks=(row.get('remarks') or 'Historical import').strip(),
        created_by=actor_of(request), updated_by=actor_of(request), changed_by=actor_of(request))


def _save_competitive(request, job, rows, scheme):
    from competitive_exam.models import CompetitiveExam, CompetitiveExamRegistration, CompetitiveExamResult
    from student_profile.enrollment_service import enrollment_for_year
    from student_profile.models import StudentProfile
    row = rows[0]
    exam = CompetitiveExam.all_objects.select_related('academic_year').get(pk=row['competitive_exam_id'])
    student = StudentProfile.all_objects.get(pk=row['student_id'])
    registration = CompetitiveExamRegistration.all_objects.filter(competitive_exam=exam, student=student).first()
    absent = row.get('qualification_status') == 'ABSENT'
    if registration is None:
        enrollment = enrollment_for_year(student, exam.academic_year)
        registration = CompetitiveExamRegistration.objects.create(
            school_id=job.school_id, academic_year=exam.academic_year, competitive_exam=exam, student=student,
            student_enrollment=enrollment, registration_number=f'IMP-{job.id}-{row["row"]}',
            registration_date=exam.exam_date or timezone.localdate(),
            standard_snapshot=enrollment.standard if enrollment else student.standard or '',
            division_snapshot=enrollment.division if enrollment else student.division or '',
            student_name_snapshot=row.get('student_name', '')[:255], registration_status='ABSENT' if absent else 'APPEARED',
            remarks='Historical import', registered_by=actor_of(request))
    percentage = None
    if row.get('obtained_marks') is not None and row.get('total_marks') and Decimal(row['total_marks']) > 0:
        percentage = (Decimal(row['obtained_marks']) * 100 / Decimal(row['total_marks'])).quantize(Decimal('0.01'))
    CompetitiveExamResult.objects.create(
        school_id=job.school_id, academic_year=exam.academic_year, competitive_exam=exam, registration=registration,
        student=student, total_marks=row.get('total_marks'), obtained_marks=row.get('obtained_marks'),
        percentage=percentage, school_rank=row.get('school_rank'), taluka_rank=row.get('taluka_rank'),
        district_rank=row.get('district_rank'), state_rank=row.get('state_rank'),
        national_rank=row.get('national_rank'), external_result_reference=row.get('external_result_reference') or '',
        external_rank_source=row.get('external_result_reference') or '',
        qualification_status=row.get('qualification_status') or 'PENDING', source='IMPORTED',
        remarks=row.get('remarks') or 'Historical import')


def _save_sports(request, job, rows, scheme):
    from sports_management.models import SportsAchievement, TournamentAward
    from student_profile.models import StudentProfile

    from .models import AcademicYear
    row = rows[0]
    year = AcademicYear.all_objects.get(pk=row['academic_year_id'])
    student = StudentProfile.all_objects.get(pk=row['student_id']) if row.get('student_id') else None
    if row.get('tournament_id') or row.get('team_id'):
        position = row.get('position') or {'WINNER': 1, 'RUNNER_UP': 2, 'THIRD_PLACE': 3}.get(row['award_category'])
        TournamentAward.objects.create(
            school_id=job.school_id, academic_year=year, tournament_id=row.get('tournament_id'),
            award_category=row['award_category'], event_name=row.get('event_name') or '',
            team_id=row.get('team_id'), student=None if row.get('team_id') else student, position=position,
            award_level=row.get('award_level') or 'SCHOOL', medal_type=row.get('medal_type') or '',
            award_name=row.get('award_name') or '', award_date=row['award_date'],
            is_external_verified=bool(row.get('external_reference')), external_reference=row.get('external_reference')
            or '', remarks=row.get('remarks') or 'Historical import', created_by=actor_of(request))
    else:
        SportsAchievement.objects.create(
            school_id=job.school_id, academic_year=year, student=student,
            competition_level=row.get('award_level') or 'SCHOOL',
            achievement_name=row.get('award_name') or row.get('event_name'), position=row.get('position'),
            medal_type=row.get('medal_type') or '', achievement_date=row['award_date'],
            external_reference=row.get('external_reference') or '', remarks=row.get('remarks') or 'Historical import',
            created_by=actor_of(request))


IMPORTERS = {
    'ACADEMIC_RESULTS': {'group': _by_result, 'save': _save_academic},
    'ENROLLMENT_HISTORY': {'group': _single, 'save': _save_enrollment},
    'COMPETITIVE_RESULTS': {'group': _single, 'save': _save_competitive},
    'SPORTS_WINNERS': {'group': _single, 'save': _save_sports},
}


def error_report_csv(job):
    from school_attendance.exports import rows_to_csv
    return rows_to_csv([('row', 'Row'), ('field', 'Field'), ('message', 'Message')], job.errors or [])
