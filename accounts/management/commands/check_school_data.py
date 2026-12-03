"""
Batch 6 data check. Run after migrating (and before going live):

    python manage.py check_school_data              # list problems; exit code 1 if duplicates exist
    python manage.py check_school_data --fix-years  # also store all academic years as 2025-2026

Lists:
  - duplicate Aadhaar numbers / register numbers within a school
  - duplicate APAAR IDs / PEN numbers (national ids) across schools
  - duplicate roll numbers within a classroom (active students)
  - academic years not in the 2025-2026 format
Nothing is changed unless --fix-years is given; duplicates are never changed automatically.
"""
from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import IntegrityError, transaction
from django.db.models import Count

from school_attendance.academic_year import YEAR_FIELDS, normalize_year


class Command(BaseCommand):
    help = 'List duplicate student ids / roll numbers and academic-year format problems.'

    def add_arguments(self, parser):
        parser.add_argument('--fix-years', action='store_true', help='Normalize stored academic years.')

    def duplicates(self, model, group_by, field):
        qs = model.all_objects.exclude(**{f'{field}__isnull': True}).exclude(**{field: ''})
        return list(qs.values(*group_by, field).annotate(n=Count('id')).filter(n__gt=1).order_by(*group_by, field))

    def handle(self, *args, **options):
        StudentProfile = apps.get_model('student_profile', 'StudentProfile')
        problems = 0
        checks = [
            ('Aadhaar number per school', ('school',), 'aadhar_card_number'),
            ('Register number per school', ('school',), 'register_no'),
            ('APAAR ID (all schools)', (), 'appar_id'),
            ('PEN (all schools)', (), 'PEN_no'),
        ]
        for title, group_by, field in checks:
            rows = self.duplicates(StudentProfile, group_by, field)
            problems += len(rows)
            self.report(title, rows, field, group_by)

        rows = list(StudentProfile.all_objects.filter(is_active=True, classroom__isnull=False)
                    .exclude(roll_number='').values('classroom', 'roll_number')
                    .annotate(n=Count('id')).filter(n__gt=1).order_by('classroom', 'roll_number'))
        problems += len(rows)
        self.report('Roll number per classroom (active students)', rows, 'roll_number', ('classroom',))

        bad_years = 0
        for label, field in YEAR_FIELDS:
            model = apps.get_model(label)
            manager = getattr(model, 'all_objects', model._base_manager)
            for value in manager.exclude(**{field: ''}).values_list(field, flat=True).distinct():
                fixed = normalize_year(value)
                if fixed != value:
                    bad_years += 1
                    if options['fix_years']:
                        try:
                            with transaction.atomic():
                                manager.filter(**{field: value}).update(**{field: fixed})
                        except IntegrityError:  # batch 8: the normalized value already exists (unique rule)
                            self.stdout.write(self.style.ERROR(
                                f'  NOT fixed {label}.{field}: {value!r} -> {fixed!r} would duplicate an existing '
                                f'row; resolve it manually (see academic_year_report)'))
                            continue
                        self.stdout.write(f'  fixed {label}.{field}: {value!r} -> {fixed!r}')
                    else:
                        self.stdout.write(f'  {label}.{field}: {value!r} (should be {fixed!r})')
        if bad_years and not options['fix_years']:
            self.stdout.write(self.style.WARNING(f'{bad_years} academic year value(s) to normalize: '
                                                 f'run with --fix-years'))

        if problems:
            self.stdout.write(self.style.ERROR(f'{problems} duplicate group(s) found. Fix them in the admin / '
                                               f'apps; they are never changed automatically.'))
            raise SystemExit(1)
        self.stdout.write(self.style.SUCCESS('No duplicates found.'))

    def report(self, title, rows, field, group_by):
        if not rows:
            self.stdout.write(f'OK  {title}')
            return
        self.stdout.write(self.style.ERROR(f'DUPLICATES  {title}:'))
        for row in rows:
            where = ', '.join(f'{g}={row[g]}' for g in group_by)
            self.stdout.write(f'  {field}={row[field]!r} x{row["n"]}' + (f' ({where})' if where else ''))
