# Batch 8 (hand-written to match the models; Django 4.2): classroom -> academic year link.
#
# Adds a NULLABLE foreign key, then fills it only from reliable data: the school's
# marksheet.AcademicYear whose year_range matches the classroom's text ("2025-26" and
# "2025-2026" match). Classrooms with no match or more than one match stay empty and are
# listed by `python manage.py academic_year_report`. No academic year is invented.

from django.db import migrations, models
import django.db.models.deletion


def _variants(label):
    import re
    label = str(label or '').strip()
    match = re.fullmatch(r'(\d{4})\s*[-/]\s*(\d{2}|\d{4})', label)
    if not match:
        return {label} if label else set()
    start = int(match.group(1))
    return {f'{start}-{start + 1}', f'{start}-{str(start + 1)[-2:]}'}


def link_classrooms(apps, schema_editor):
    Classroom = apps.get_model('school_classroom', 'Classroom')
    AcademicYear = apps.get_model('marksheet', 'AcademicYear')
    years = {}
    for year in AcademicYear.objects.exclude(school_id=None).values('id', 'school_id', 'year_range'):
        for variant in _variants(year['year_range']):
            years.setdefault((year['school_id'], variant), set()).add(year['id'])
    for room in Classroom.objects.filter(academic_year_ref__isnull=True).exclude(school_id=None).values(
            'id', 'school_id', 'academic_year').iterator():
        matches = set()
        for variant in _variants(room['academic_year']):
            matches |= years.get((room['school_id'], variant), set())
        if len(matches) == 1:
            Classroom.objects.filter(pk=room['id']).update(academic_year_ref_id=matches.pop())


class Migration(migrations.Migration):

    dependencies = [
        ('marksheet', '0006_batch8_academic_year_unique'),
        ('school_classroom', '0003_alter_classroom_created_by_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='classroom',
            name='academic_year_ref',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='classrooms', to='marksheet.academicyear'),
        ),
        migrations.RunPython(link_classrooms, migrations.RunPython.noop, elidable=False),
    ]
