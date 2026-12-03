"""
Batch 8: one enrollment (StudentEnrollment) per student per academic year.

  - a student has at most one enrollment per year (DB: unique student + academic_year)
  - student, academic year and classroom must belong to the same school; the classroom must
    belong to that academic year
  - roll numbers are unique within a classroom and year (checked here: blank roll numbers are
    allowed, so the database cannot enforce it)
  - enrollments of a CLOSED / ARCHIVED year cannot be created or changed
  - when the enrollment is for the school's CURRENT year, the student profile (classroom,
    standard, division, roll number, academic year) follows it, as the existing APIs expect
Nothing here deletes a student or an enrollment.
"""
import re

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status as http

from marksheet.services import (belongs_to_year, check_school_access, ensure_writable, label_start,
                                user_role, year_q)
from school_attendance.api import ServiceError, field_error, int_or_none, not_found

from .models import StudentEnrollment, StudentProfile

Status = StudentEnrollment.Status
NEW_STATUSES = ('ENROLLED', 'PROMOTED', 'REPEATED', 'TRANSFERRED', 'LEFT', 'COMPLETED')


def actor(user):
    return user if (user is not None and user.is_authenticated) else None


def own_student_id(request):
    if user_role(request) == 'STUDENT':
        return getattr(getattr(request.user, 'profile', None), 'pk', None)
    return None


def get_student(request, student_id, field='student_id'):
    pk = int_or_none(student_id)
    if pk is None:
        raise field_error(field, 'A valid student id is required.')
    student = StudentProfile.all_objects.filter(pk=pk).first()
    if student is None:
        raise not_found('Student')
    check_school_access(request, student.school_id, 'student')
    own = own_student_id(request)
    if user_role(request) == 'STUDENT' and own != student.pk:
        raise ServiceError('You can only access your own records.', status_code=http.HTTP_403_FORBIDDEN)
    if user_role(request) == 'TEACHER':
        from school_classroom.services import teacher_classroom_ids
        rooms = teacher_classroom_ids(request)
        if student.classroom_id not in rooms and not StudentEnrollment.all_objects.filter(
                student_id=student.pk, classroom_id__in=rooms).exists():
            raise ServiceError('You can only view students of your assigned classrooms.',
                               status_code=http.HTTP_403_FORBIDDEN)
    return student


def get_enrollment(request, enrollment_id, field='id'):
    pk = int_or_none(enrollment_id)
    if pk is None:
        raise field_error(field, 'A valid enrollment id is required.')
    enrollment = (StudentEnrollment.all_objects.select_related('student', 'classroom', 'academic_year_ref')
                  .filter(pk=pk).first())
    if enrollment is None:
        raise not_found('Enrollment')
    check_school_access(request, enrollment.school_id, 'enrollment')
    if user_role(request) == 'STUDENT' and own_student_id(request) != enrollment.student_id:
        raise ServiceError('You can only access your own records.', status_code=http.HTTP_403_FORBIDDEN)
    if user_role(request) == 'TEACHER':
        from school_classroom.services import teacher_classroom_ids
        if enrollment.classroom_id not in teacher_classroom_ids(request):
            raise ServiceError('You can only view enrollments of your assigned classrooms.',
                               status_code=http.HTTP_403_FORBIDDEN)
    return enrollment


def enrollment_for_year(student, year):
    return StudentEnrollment.all_objects.filter(year_q(year), student_id=student.pk).first()


def _roll_key(value):
    match = re.fullmatch(r'\s*(\d+)\s*', str(value or ''))
    return int(match.group(1)) if match else None


def roll_taken(classroom, year, roll_number, exclude_id=None):
    """Another enrollment of this classroom + year already uses the roll number ('7' and '007' are the same)."""
    wanted = _roll_key(roll_number)
    rows = (StudentEnrollment.all_objects.filter(year_q(year), classroom_id=classroom.pk, is_active=True)
            .exclude(pk=exclude_id).exclude(roll_number='').values_list('roll_number', flat=True))
    for roll in rows:
        if roll.strip() == str(roll_number).strip() or (wanted is not None and _roll_key(roll) == wanted):
            return True
    return False


def next_roll_number(classroom, year):
    numbers = [_roll_key(r) for r in StudentEnrollment.all_objects.filter(year_q(year), classroom_id=classroom.pk)
               .values_list('roll_number', flat=True)]
    return f'{max([n for n in numbers if n is not None] or [0]) + 1:03d}'


def previous_enrollment_of(student, year):
    """The student's latest enrollment of an earlier academic year (by label)."""
    start = label_start(year.year_range)
    best = None
    for row in StudentEnrollment.all_objects.filter(student_id=student.pk).select_related('academic_year_ref'):
        label = row.academic_year_ref.year_range if row.academic_year_ref_id else row.academic_year
        row_start = label_start(label)
        if start is not None and row_start is not None and row_start < start:
            if best is None or row_start > best[0]:
                best = (row_start, row)
    return best[1] if best else None


def sync_profile(student, enrollment, year):
    """Keep the student profile on its current-year class (only for the school's current year)."""
    if not year.is_current or enrollment.status not in StudentEnrollment.ACTIVE_STATUSES:
        return
    room = enrollment.classroom
    student.classroom = room
    if room is not None:
        student.standard, student.division = room.standard, room.division
    student.academic_year = year.year_range
    student.roll_number = enrollment.roll_number or student.roll_number
    student.save(update_fields=['classroom', 'standard', 'division', 'academic_year', 'roll_number'])


def validate_placement(student, year, classroom, field='classroom_id'):
    if student.school_id != year.school_id:
        raise field_error('student_id', 'The student does not belong to the academic year\'s school.')
    if classroom is not None:
        if classroom.school_id != year.school_id:
            raise field_error(field, 'The classroom belongs to another school.')
        if not belongs_to_year(classroom, year):
            raise field_error(field, f'The classroom is not part of academic year {year.year_range}.')
        if not classroom.is_active:
            raise field_error(field, 'The classroom is inactive.')


def create_enrollment(student, year, classroom, data, user):
    """data: validated EnrollmentCreateSerializer data (roll_number, enrollment_date, remarks, status...)."""
    ensure_writable(year, 'enrollments')
    validate_placement(student, year, classroom)
    if not student.is_active:
        raise field_error('student_id', 'The student is inactive (left the school).')
    status_value = data.get('enrollment_status') or Status.ENROLLED
    if enrollment_for_year(student, year) is not None:
        raise ServiceError('The student is already enrolled in this academic year.',
                           status_code=http.HTTP_409_CONFLICT,
                           errors={'student_id': [f'Already enrolled in {year.year_range}.']})
    roll = (data.get('roll_number') or '').strip()
    if roll and classroom is not None and roll_taken(classroom, year, roll):
        raise ServiceError('This roll number is already used in the classroom.', status_code=http.HTTP_409_CONFLICT,
                           errors={'roll_number': [f'Roll number {roll} is already used in this classroom.']})
    if not roll and classroom is not None and data.get('auto_roll_number', True):
        roll = next_roll_number(classroom, year)
    previous = None
    if data.get('previous_enrollment_id'):
        previous = StudentEnrollment.all_objects.filter(pk=data['previous_enrollment_id'],
                                                        student_id=student.pk).first()
        if previous is None:
            raise field_error('previous_enrollment_id', 'The previous enrollment must be one of this student\'s.')
    else:
        previous = previous_enrollment_of(student, year)
    try:
        with transaction.atomic():
            enrollment = StudentEnrollment.objects.create(
                school_id=year.school_id, student=student, academic_year=year.year_range, academic_year_ref=year,
                classroom=classroom, standard=classroom.standard if classroom else student.standard or '',
                division=classroom.division if classroom else student.division or '', roll_number=roll,
                status=status_value, enrollment_date=data.get('enrollment_date') or timezone.localdate(),
                previous_enrollment=previous, remarks=data.get('remarks') or '', changed_by=actor(user),
                created_by=actor(user), updated_by=actor(user))
            sync_profile(student, enrollment, year)
    except IntegrityError:
        raise ServiceError('The student is already enrolled in this academic year.',
                           status_code=http.HTTP_409_CONFLICT,
                           errors={'student_id': [f'Already enrolled in {year.year_range}.']})
    return enrollment


def year_of(enrollment):
    if enrollment.academic_year_ref_id:
        return enrollment.academic_year_ref
    from school_attendance.closed_year import resolve_year
    year = resolve_year(enrollment.school_id, enrollment.academic_year)
    if year is None:
        raise ServiceError('This enrollment is not linked to an academic year of the school. '
                           'Create the academic year first (see academic_year_report).',
                           status_code=http.HTTP_409_CONFLICT)
    return year


def update_enrollment(enrollment, data, user):
    """Roll number, enrollment date and remarks. Class changes: transfer-division; status: promotion."""
    year = year_of(enrollment)
    ensure_writable(year, 'enrollments')
    fields = ['updated_by', 'changed_by', 'updated_at']
    if 'roll_number' in data:
        roll = (data.get('roll_number') or '').strip()
        if roll and enrollment.classroom and roll_taken(enrollment.classroom, year, roll, exclude_id=enrollment.pk):
            raise ServiceError('This roll number is already used in the classroom.',
                               status_code=http.HTTP_409_CONFLICT,
                               errors={'roll_number': [f'Roll number {roll} is already used in this classroom.']})
        enrollment.roll_number = roll
        fields.append('roll_number')
    if 'enrollment_date' in data:
        enrollment.enrollment_date = data.get('enrollment_date')
        fields.append('enrollment_date')
    if 'remarks' in data:
        enrollment.remarks = data.get('remarks') or ''
        fields.append('remarks')
    enrollment.updated_by = enrollment.changed_by = actor(user)
    with transaction.atomic():
        enrollment.save(update_fields=fields)
        student = enrollment.student
        if 'roll_number' in data and student.classroom_id and student.classroom_id == enrollment.classroom_id:
            student.roll_number = enrollment.roll_number
            student.save(update_fields=['roll_number'])
    return enrollment


def transfer_division(enrollment, to_classroom, data, user):
    """Move a student to another division of the same standard in the same academic year."""
    year = year_of(enrollment)
    ensure_writable(year, 'enrollments')
    if enrollment.status not in StudentEnrollment.ACTIVE_STATUSES:
        raise ServiceError('Only a studying (ENROLLED) student can change division.',
                           status_code=http.HTTP_409_CONFLICT)
    validate_placement(enrollment.student, year, to_classroom, field='to_classroom_id')
    if enrollment.classroom_id == to_classroom.pk:
        raise field_error('to_classroom_id', 'The student is already in this classroom.')
    if (enrollment.classroom and enrollment.classroom.standard.strip().lower()
            != to_classroom.standard.strip().lower()):
        raise field_error('to_classroom_id', 'A division transfer keeps the same standard. '
                                             'Use promotion to change the standard.')
    roll = (data.get('roll_number') or '').strip()
    if roll and roll_taken(to_classroom, year, roll, exclude_id=enrollment.pk):
        raise ServiceError('This roll number is already used in the classroom.', status_code=http.HTTP_409_CONFLICT,
                           errors={'roll_number': [f'Roll number {roll} is already used in this classroom.']})
    from_classroom = enrollment.classroom
    with transaction.atomic():
        enrollment.classroom = to_classroom
        enrollment.standard, enrollment.division = to_classroom.standard, to_classroom.division
        enrollment.roll_number = roll or next_roll_number(to_classroom, year)
        note = (data.get('remarks') or '').strip()
        moved = f'Division transfer {from_classroom.division if from_classroom else "-"} -> {to_classroom.division}'
        enrollment.remarks = '; '.join(part for part in (enrollment.remarks, moved, note) if part)
        enrollment.updated_by = enrollment.changed_by = actor(user)
        enrollment.save()
        student = enrollment.student
        if from_classroom is None or student.classroom_id in (None, from_classroom.pk):
            student.classroom = to_classroom
            student.standard, student.division = to_classroom.standard, to_classroom.division
            student.roll_number = enrollment.roll_number
            student.save(update_fields=['classroom', 'standard', 'division', 'roll_number'])
    return enrollment, from_classroom


def filtered_enrollments(request, params, school_id):
    """Enrollment list with the batch 8 filters; TEACHER: assigned classrooms; STUDENT: own rows."""
    from marksheet.models import AcademicYear
    from school_attendance.academic_year import year_variants
    queryset = StudentEnrollment.all_objects.select_related('student', 'classroom', 'academic_year_ref')
    if school_id is not None:
        queryset = queryset.filter(school_id=school_id)
    year_id = int_or_none(params.get('academic_year_id'))
    if params.get('academic_year_id') not in (None, '') and year_id is None:
        raise field_error('academic_year_id', 'A valid academic year id is required.')
    if year_id is not None:
        year = AcademicYear.all_objects.filter(pk=year_id).first()
        if year is None:
            raise not_found('Academic year')
        check_school_access(request, year.school_id, 'academic year')
        queryset = queryset.filter(year_q(year))
    elif params.get('academic_year'):
        queryset = queryset.filter(academic_year__in=year_variants(params.get('academic_year')))
    for key, field in (('student_id', 'student_id'), ('classroom_id', 'classroom_id')):
        if params.get(key) not in (None, ''):
            value = int_or_none(params.get(key))
            if value is None:
                raise field_error(key, f'A valid {key.replace("_id", "")} id is required.')
            queryset = queryset.filter(**{field: value})
    if params.get('standard'):
        queryset = queryset.filter(standard__iexact=str(params['standard']).strip())
    if params.get('division'):
        queryset = queryset.filter(division__iexact=str(params['division']).strip())
    if params.get('enrollment_status'):
        wanted = str(params['enrollment_status']).strip().upper()
        if wanted not in Status.values:
            raise field_error('enrollment_status', f'Use one of: {", ".join(NEW_STATUSES)}.')
        aliases = {'ENROLLED': ('ENROLLED', 'STUDYING'), 'REPEATED': ('REPEATED', 'DETAINED')}
        queryset = queryset.filter(status__in=aliases.get(wanted, (wanted,)))
    if params.get('is_active') not in (None, ''):
        queryset = queryset.filter(is_active=str(params['is_active']).lower() in ('1', 'true', 'yes'))
    search = str(params.get('search') or '').strip()
    if search:
        queryset = queryset.filter(Q(student__first_name__icontains=search) | Q(student__last_name__icontains=search)
                                   | Q(student__register_no__iexact=search) | Q(roll_number__iexact=search))
    role = user_role(request)
    if role == 'TEACHER':
        from school_classroom.services import teacher_classroom_ids
        queryset = queryset.filter(classroom_id__in=teacher_classroom_ids(request))
    elif role == 'STUDENT':
        queryset = queryset.filter(student_id=own_student_id(request))
    return queryset.order_by('standard', 'division', 'roll_number', 'student__last_name', 'id')
