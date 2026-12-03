"""
Batch 8: year-wise classrooms.

A classroom belongs to one academic year (Classroom.academic_year text + academic_year_ref FK).
The same standard/division can exist once per school and year. Classrooms of a CLOSED /
ARCHIVED year cannot be created or changed.
"""
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from rest_framework import status as http

from marksheet.services import ensure_writable, user_role, year_q
from school_attendance.api import ServiceError, field_error, int_or_none, not_found

from .models import Classroom


def admin_profile_of(user):
    """Classroom.created_by / updated_by point at AdminProfile: the caller's row, if they are an ADMIN."""
    from school_profile.models import AdminProfile
    if user is None or not user.is_authenticated or user.role != 'ADMIN':
        return None
    return AdminProfile.objects.filter(pk=user.pk).first()


def teacher_classroom_ids(request):
    """Classrooms a TEACHER is assigned to (class teacher or subject teacher), as a set of ids."""
    from school_homework.models import TeacherSubjectDetails
    teacher_id = getattr(getattr(request.user, 'profile', None), 'pk', None)
    if teacher_id is None:
        return set()
    ids = set(Classroom.all_objects.filter(class_teacher_id=teacher_id).values_list('id', flat=True))
    ids |= set(TeacherSubjectDetails.objects.filter(teacher_id=teacher_id, is_active=True)
               .values_list('classroom_id', flat=True))
    return ids


def get_classroom(request, classroom_id, field='classroom_id'):
    from marksheet.services import check_school_access
    pk = int_or_none(classroom_id)
    if pk is None:
        raise field_error(field, 'A valid classroom id is required.')
    room = Classroom.all_objects.select_related('academic_year_ref', 'class_teacher').filter(pk=pk).first()
    if room is None:
        raise not_found('Classroom')
    check_school_access(request, room.school_id, 'classroom')
    return room


def duplicate_exists(school_id, year, standard, division, exclude_id=None):
    return (Classroom.all_objects.filter(year_q(year), school_id=school_id, standard__iexact=standard.strip(),
                                         division__iexact=division.strip())
            .exclude(pk=exclude_id).exists())


def _check_teacher(school_id, teacher_id):
    from school_class_teacher.models import teacherProfile
    if teacher_id is None:
        return None
    teacher = teacherProfile.all_objects.filter(pk=teacher_id).first()
    if teacher is None:
        raise field_error('class_teacher_id', 'Teacher not found.')
    if teacher.school_id != school_id:
        raise field_error('class_teacher_id', 'The class teacher must belong to the same school.')
    return teacher


def create_classroom(year, data, user):
    """data: validated YearClassroomCreateSerializer data."""
    ensure_writable(year, 'classrooms')
    standard, division = data['standard'].strip(), data['division'].strip()
    if duplicate_exists(year.school_id, year, standard, division):
        raise ServiceError('This classroom already exists for the academic year.', status_code=http.HTTP_409_CONFLICT,
                           errors={'division': [f'Standard {standard} division {division} already exists in '
                                                f'{year.year_range}.']})
    teacher = _check_teacher(year.school_id, data.get('class_teacher_id'))
    admin = admin_profile_of(user)
    try:
        with transaction.atomic():
            return Classroom.objects.create(
                school_id=year.school_id, academic_year=year.year_range, academic_year_ref=year,
                standard=standard, division=division, total_students=data.get('total_students') or 0,
                class_teacher=teacher, created_by=admin, updated_by=admin)
    except IntegrityError:
        raise ServiceError('This classroom already exists for the academic year.', status_code=http.HTTP_409_CONFLICT,
                           errors={'division': [f'Standard {standard} division {division} already exists in '
                                                f'{year.year_range}.']})


def year_classrooms(year, standard=None, division=None, classroom_ids=None):
    queryset = Classroom.all_objects.filter(year_q(year), is_active=True).select_related('class_teacher')
    if standard:
        queryset = queryset.filter(standard__iexact=str(standard).strip())
    if division:
        queryset = queryset.filter(division__iexact=str(division).strip())
    if classroom_ids is not None:
        queryset = queryset.filter(pk__in=classroom_ids)
    return queryset.order_by('standard', 'division', 'id')


def standards_of_year(year):
    return list(Classroom.all_objects.filter(year_q(year), is_active=True).order_by('standard')
                .values_list('standard', flat=True).distinct())


def divisions_of_year(year, standard):
    return list(Classroom.all_objects.filter(year_q(year), is_active=True, standard__iexact=str(standard).strip())
                .order_by('division').values_list('division', flat=True).distinct())


def copy_classrooms(source, target, user, copy_class_teacher=False, standards=None):
    """
    Create in `target` every classroom of `source` that `target` does not have yet.
    Existing target classrooms are never changed. Returns {"created": [...], "skipped": [...]}.
    """
    if source.school_id != target.school_id:
        raise field_error('target_academic_year_id', 'Both academic years must belong to the same school.')
    if source.pk == target.pk:
        raise field_error('target_academic_year_id', 'Source and target academic years must be different.')
    ensure_writable(target, 'classrooms')
    admin = admin_profile_of(user)
    rooms = year_classrooms(source)
    if standards:
        wanted = {str(s).strip().lower() for s in standards}
        rooms = [room for room in rooms if room.standard.strip().lower() in wanted]
    existing = {(s.strip().lower(), d.strip().lower()) for s, d in
                Classroom.all_objects.filter(year_q(target)).values_list('standard', 'division')}
    created, skipped = [], []
    with transaction.atomic():
        for room in rooms:
            key = (room.standard.strip().lower(), room.division.strip().lower())
            if key in existing:
                skipped.append({'standard': room.standard, 'division': room.division, 'reason': 'already exists'})
                continue
            new = Classroom.objects.create(
                school_id=target.school_id, academic_year=target.year_range, academic_year_ref=target,
                standard=room.standard, division=room.division, total_students=room.total_students or 0,
                class_teacher=room.class_teacher if copy_class_teacher else None, created_by=admin, updated_by=admin)
            existing.add(key)
            created.append({'id': new.id, 'standard': new.standard, 'division': new.division,
                            'copied_from': room.id, 'class_teacher': new.class_teacher_id})
    return {'created': created, 'skipped': skipped}


def student_counts(year, classroom_ids=None):
    """Per classroom of the year: active enrollments by status and active student profiles."""
    from student_profile.models import StudentEnrollment, StudentProfile
    rooms = list(year_classrooms(year, classroom_ids=classroom_ids))
    room_ids = [room.id for room in rooms]
    enrolled = {}
    rows = (StudentEnrollment.all_objects.filter(year_q(year), classroom_id__in=room_ids, is_active=True)
            .order_by().values('classroom_id', 'status').annotate(n=Count('id')))
    for row in rows:
        enrolled.setdefault(row['classroom_id'], {})[row['status']] = row['n']
    profiles = dict(StudentProfile.all_objects.filter(classroom_id__in=room_ids, is_active=True)
                    .order_by().values('classroom_id').annotate(n=Count('id')).values_list('classroom_id', 'n'))
    result = []
    for room in rooms:
        statuses = enrolled.get(room.id, {})
        result.append({
            'classroom_id': room.id, 'standard': room.standard, 'division': room.division,
            'enrolled': sum(statuses.values()),
            'studying': sum(statuses.get(s, 0) for s in StudentEnrollment.ACTIVE_STATUSES),
            'by_status': statuses,
            'active_students_in_class': profiles.get(room.id, 0),
        })
    return result


def classroom_scope_for(request, queryset, field='pk'):
    """TEACHER: only assigned classrooms. Other roles: unchanged."""
    if user_role(request) == 'TEACHER':
        return queryset.filter(Q(**{f'{field}__in': teacher_classroom_ids(request)}))
    return queryset
