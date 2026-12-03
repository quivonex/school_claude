# Batch 8 (hand-written): fill StudentEnrollment.academic_year_ref from reliable data only.
#
# An enrollment row is linked when its school has exactly one marksheet.AcademicYear whose
# year_range matches the row's academic_year text. Everything else stays empty and is listed
# by `python manage.py academic_year_report`. Existing values are never overwritten and no
# academic year, date or result is invented.

from django.db import migrations


def _variants(label):
    import re
    label = str(label or '').strip()
    match = re.fullmatch(r'(\d{4})\s*[-/]\s*(\d{2}|\d{4})', label)
    if not match:
        return {label} if label else set()
    start = int(match.group(1))
    return {f'{start}-{start + 1}', f'{start}-{str(start + 1)[-2:]}'}


def link_enrollments(apps, schema_editor):
    StudentEnrollment = apps.get_model('student_profile', 'StudentEnrollment')
    AcademicYear = apps.get_model('marksheet', 'AcademicYear')
    years = {}
    for year in AcademicYear.objects.exclude(school_id=None).values('id', 'school_id', 'year_range'):
        for variant in _variants(year['year_range']):
            years.setdefault((year['school_id'], variant), set()).add(year['id'])
    groups = {}
    rows = StudentEnrollment.objects.filter(academic_year_ref__isnull=True).values('id', 'school_id', 'academic_year')
    for row in rows.iterator():
        matches = set()
        for variant in _variants(row['academic_year']):
            matches |= years.get((row['school_id'], variant), set())
        if len(matches) == 1:
            groups.setdefault(matches.pop(), []).append(row['id'])
    for year_id, ids in groups.items():
        for start in range(0, len(ids), 500):
            StudentEnrollment.objects.filter(pk__in=ids[start:start + 500]).update(academic_year_ref_id=year_id)


class Migration(migrations.Migration):

    dependencies = [
        ('student_profile', '0005_batch8_enrollment_and_promotion'),
    ]

    operations = [
        migrations.RunPython(link_enrollments, migrations.RunPython.noop, elidable=False),
    ]
