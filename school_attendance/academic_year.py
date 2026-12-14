"""
One place for "which academic year is it?" and year-aware classroom lookups.

The CURRENT year of a school is the marksheet.AcademicYear row with
is_current=True (set it with POST marksheet/year_set_current/).

Classrooms store their year as text ("2025-2026" or "2025-26"); both formats
are matched.

    from school_attendance.academic_year import current_year_label, find_classroom, get_classroom

    classroom = find_classroom(school_id, '5', 'A')          # current year, else newest
    classroom = find_classroom(school_id, '5', 'A', '2025-2026')
    classroom = get_classroom(school_id, '5', 'A')           # same, raises Classroom.DoesNotExist
"""
import re


def year_variants(label):
    """'2025-2026' -> {'2025-2026', '2025-26'}; '2025-26' -> the same set. Unknown formats as-is."""
    if not label:
        return set()
    label = str(label).strip()
    match = re.fullmatch(r'(\d{4})\s*-\s*(\d{2}|\d{4})', label)
    if not match:
        return {label}
    start = int(match.group(1))
    return {f'{start}-{start + 1}', f'{start}-{str(start + 1)[-2:]}'}


def normalize_year(label):
    """Batch 6: one stored format. '2025-26' / '2025 - 2026' -> '2025-2026'. Unknown formats unchanged."""
    if not label:
        return label
    match = re.fullmatch(r'\s*(\d{4})\s*[-/]\s*(\d{2}|\d{4})\s*', str(label))
    if not match:
        return label
    start = int(match.group(1))
    return f'{start}-{start + 1}'


# Models / fields stored in the normalized format (accounts.apps connects a pre_save hook).
YEAR_FIELDS = (
    ('marksheet.AcademicYear', 'year_range'),
    ('school_classroom.Classroom', 'academic_year'),
    ('school_homework.TeacherTimetable', 'academic_year'),
    ('school_homework.TeacherSubjectDetails', 'academic_year'),
    ('student_profile.StudentProfile', 'academic_year'),
    ('student_profile.StudentEnrollment', 'academic_year'),
    ('student_profile.FormerStudentBonafide', 'academic_year'),
    ('school_class_teacher.TeacherLeaveBalance', 'academic_year'),
)


def start_year(label):
    """'2025-2026' -> 2025 (used for salary years). None if unknown."""
    match = re.match(r'\s*(\d{4})', str(label or ''))
    return int(match.group(1)) if match else None


def current_year(school):
    from marksheet.models import AcademicYear

    if not school:
        return None
    return AcademicYear.objects.filter(school=school, is_current=True).order_by('-id').first()


def current_year_label(school):
    year = current_year(school)
    return year.year_range if year else None


def find_classroom(school, standard, division, academic_year=None):
    """
    Classroom for standard + division (+ school).
    academic_year given -> only that year. Otherwise the school's current year,
    else the newest classroom. None if not found.
    """
    from school_classroom.models import Classroom

    if not standard or not division:
        return None
    qs = Classroom.objects.filter(standard__iexact=str(standard).strip(), division__iexact=str(division).strip())
    if school:
        qs = qs.filter(school=school)
    if academic_year:  # an explicit year must match exactly
        return qs.filter(academic_year__in=year_variants(academic_year)).order_by('-id').first()
    year = current_year_label(school)
    if year:
        in_year = qs.filter(academic_year__in=year_variants(year))
        if in_year.exists():
            return in_year.order_by('-id').first()
    return qs.order_by('-id').first()


def get_classroom(school, standard, division, academic_year=None):
    """Like find_classroom() but raises Classroom.DoesNotExist (drop-in for Classroom.objects.get)."""
    from school_classroom.models import Classroom

    classroom = find_classroom(school, standard, division, academic_year)
    if classroom is None:
        raise Classroom.DoesNotExist('Classroom not found.')
    return classroom


def same_year(label_a, label_b):
    return bool(year_variants(label_a) & year_variants(label_b))


def students_for_class(school, standard, division, academic_year=None, *, active_only=True):
    """Current class roster, or an explicitly requested historical year.
    Enrollment snapshots take precedence over the current classroom in that year.
    Never use empty legacy StudentProfile.standard/division as the primary mapping.
    """
    from django.db.models import Q
    from student_profile.models import StudentProfile, StudentEnrollment

    if not school or not standard or not division:
        return StudentProfile.objects.none()
    school_id = getattr(school, 'pk', school)
    year = academic_year or current_year_label(school_id)
    room = find_classroom(school_id, standard, division, year)
    if room is None:
        return StudentProfile.objects.none()
    current = StudentProfile.objects.filter(school_id=school_id, classroom=room)
    if active_only:
        return current.filter(is_active=True).select_related('classroom')
    snapshots = StudentEnrollment.objects.filter(school_id=school_id, academic_year__in=year_variants(room.academic_year), is_active=True)
    members = snapshots.filter(Q(classroom=room) | Q(classroom__isnull=True, standard__iexact=standard, division__iexact=division))
    return StudentProfile.objects.filter(school_id=school_id).filter(
        Q(pk__in=members.values('student_id')) |
        (Q(classroom=room) & ~Q(pk__in=snapshots.values('student_id')))
    ).select_related('classroom').distinct()


def current_class_values(student):
    room = student.classroom
    if room and room.school_id == student.school_id:
        return room.standard, room.division
    return student.standard, student.division
