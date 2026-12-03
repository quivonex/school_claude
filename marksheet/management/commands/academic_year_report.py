"""
Batch 8: report academic-year data problems (read only unless --link is given).

    python manage.py academic_year_report               # all schools
    python manage.py academic_year_report --school 3
    python manage.py academic_year_report --link        # also link rows that match exactly one year

Lists (ids and counts only, no student names or other personal data):
  - duplicate academic years per school ('2025-26' and '2025-2026' count as the same year)
  - schools with more than one current year, current years that are not OPEN
  - overlapping year dates within a school
  - duplicate classrooms (same school, year, standard, division)
  - classrooms / enrollments not linked to an AcademicYear: no matching year, or ambiguous
  - students enrolled twice in the same year (normalized label)
  - active students with no enrollment row in their school's current year
Nothing is deleted or merged. Exit code 1 when a problem is found (useful in CI / cron).
"""
from django.core.management.base import BaseCommand
from django.db.models import Count

from marksheet.models import AcademicYear
from school_attendance.academic_year import normalize_year, year_variants
from school_classroom.models import Classroom
from student_profile.models import StudentEnrollment, StudentProfile


class Command(BaseCommand):
    help = 'Report (and optionally link) academic-year data: duplicates, unlinked classrooms and enrollments.'

    def add_arguments(self, parser):
        parser.add_argument('--school', type=int, help='Only this school id.')
        parser.add_argument('--link', action='store_true',
                            help='Link classrooms / enrollments whose year text matches exactly one AcademicYear.')

    def section(self, title, rows):
        self.stdout.write(self.style.MIGRATE_HEADING(f'{title}: {len(rows)}'))
        for row in rows[:200]:
            self.stdout.write(f'  {row}')
        if len(rows) > 200:
            self.stdout.write(f'  ... {len(rows) - 200} more')
        return len(rows)

    def handle(self, *args, **options):
        school = options.get('school')
        years = AcademicYear.all_objects.all()
        rooms = Classroom.all_objects.all()
        enrollments = StudentEnrollment.all_objects.all()
        students = StudentProfile.all_objects.select_related(None).all()
        if school:
            years, rooms = years.filter(school_id=school), rooms.filter(school_id=school)
            enrollments, students = enrollments.filter(school_id=school), students.filter(school_id=school)
        problems = 0

        # ---- academic years
        groups = {}
        for row in years.values('id', 'school_id', 'year_range', 'status', 'is_current', 'start_date', 'end_date'):
            groups.setdefault((row['school_id'], normalize_year(row['year_range'])), []).append(row)
        problems += self.section('Duplicate academic years (school, year)', [
            f"school {key[0]} year {key[1]}: ids {[r['id'] for r in rows]}"
            for key, rows in sorted(groups.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1])) if len(rows) > 1])
        current = list(years.filter(is_current=True).order_by().values('school_id').annotate(n=Count('id'))
                       .filter(n__gt=1))
        problems += self.section('Schools with more than one current year',
                                 [f"school {r['school_id']}: {r['n']} current years" for r in current])
        problems += self.section('Current years that are not OPEN', [
            f"year {y.id} {y.year_range} (school {y.school_id}) is {y.status}"
            for y in years.filter(is_current=True).exclude(status=AcademicYear.Status.OPEN)])
        overlaps = []
        dated = list(years.exclude(start_date=None).exclude(end_date=None).order_by('school_id', 'start_date'))
        for a, b in zip(dated, dated[1:]):
            if a.school_id == b.school_id and b.start_date <= a.end_date:
                overlaps.append(f'school {a.school_id}: {a.year_range} (id {a.id}) overlaps {b.year_range} (id {b.id})')
        problems += self.section('Overlapping year dates', overlaps)

        # ---- year lookup per school
        index = {}
        for y in years.values('id', 'school_id', 'year_range'):
            for variant in year_variants(y['year_range']):
                index.setdefault((y['school_id'], variant), set()).add(y['id'])

        def match(school_id, label):
            found = set()
            for variant in year_variants(label):
                found |= index.get((school_id, variant), set())
            return found

        # ---- classrooms
        dup_rooms = list(rooms.order_by().values('school_id', 'academic_year', 'standard', 'division')
                         .annotate(n=Count('id')).filter(n__gt=1))
        problems += self.section('Duplicate classrooms (school, year, standard, division)', [
            f"school {r['school_id']} {r['academic_year']} {r['standard']}-{r['division']}: {r['n']} rows"
            for r in dup_rooms])
        problems += self._unlinked('Classrooms', Classroom, rooms, match, options['link'])

        # ---- enrollments
        problems += self._unlinked('Enrollments', StudentEnrollment, enrollments, match, options['link'])
        twice = {}
        for row in enrollments.values('student_id', 'academic_year'):
            key = (row['student_id'], normalize_year(row['academic_year']))
            twice[key] = twice.get(key, 0) + 1
        problems += self.section('Students enrolled twice in the same year', [
            f'student {k[0]} year {k[1]}: {n} rows' for k, n in twice.items() if n > 1])

        # ---- active students without a current-year enrollment (information, not an error)
        missing = []
        for year in years.filter(is_current=True):
            enrolled = set(StudentEnrollment.all_objects.filter(school_id=year.school_id,
                                                                academic_year__in=year_variants(year.year_range))
                           .values_list('student_id', flat=True))
            ids = set(students.filter(school_id=year.school_id, is_active=True).values_list('id', flat=True))
            if ids - enrolled:
                missing.append(f'school {year.school_id} {year.year_range}: {len(ids - enrolled)} active student(s) '
                               f'without an enrollment row (they are enrolled automatically at promotion)')
        self.section('Active students without a current-year enrollment (info)', missing)

        if problems:
            self.stdout.write(self.style.ERROR(f'{problems} problem(s) found. Nothing was deleted or merged.'))
            raise SystemExit(1)
        self.stdout.write(self.style.SUCCESS('No academic-year data problems found.'))

    def _unlinked(self, title, model, queryset, match, link):
        none, ambiguous, linked = [], [], 0
        for row in queryset.filter(academic_year_ref__isnull=True).values('id', 'school_id', 'academic_year'):
            found = match(row['school_id'], row['academic_year'])
            if len(found) == 1:
                if link:
                    model.all_objects.filter(pk=row['id'], academic_year_ref__isnull=True) \
                        .update(academic_year_ref_id=found.pop())
                    linked += 1
                else:
                    none.append(f"{title[:-1].lower()} {row['id']}: matches one year; run with --link")
            elif not found:
                none.append(f"{title[:-1].lower()} {row['id']}: no academic year {row['academic_year']!r} "
                            f"in school {row['school_id']}")
            else:
                ambiguous.append(f"{title[:-1].lower()} {row['id']}: {row['academic_year']!r} matches years "
                                 f'{sorted(found)}')
        if linked:
            self.stdout.write(self.style.SUCCESS(f'{title}: linked {linked} row(s).'))
        return (self.section(f'{title} not linked to an academic year', none)
                + self.section(f'{title} with an ambiguous academic year', ambiguous))
