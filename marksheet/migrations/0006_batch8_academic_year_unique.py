# Batch 8 (hand-written): one academic year label per school.
#
# The constraint is added only after checking the data. If the database already holds two
# rows with the same school + year_range, the migration STOPS with the list of row ids and
# changes nothing (no row is merged or deleted automatically). Fix the rows first, e.g.
# rename the unused duplicate, then run `migrate` again. `python manage.py academic_year_report`
# lists the same problems.

from django.db import migrations, models
from django.db.models import Count


def check_no_duplicate_years(apps, schema_editor):
    AcademicYear = apps.get_model('marksheet', 'AcademicYear')
    duplicates = list(AcademicYear.objects.values('school_id', 'year_range')
                      .annotate(n=Count('id')).filter(n__gt=1).order_by('school_id', 'year_range'))
    if not duplicates:
        return
    lines = []
    for row in duplicates:
        ids = list(AcademicYear.objects.filter(school_id=row['school_id'], year_range=row['year_range'])
                   .order_by('id').values_list('id', flat=True))
        lines.append(f"  school {row['school_id']} year {row['year_range']!r}: academic year ids {ids}")
    raise RuntimeError(
        'Batch 8 migration stopped: duplicate academic years exist (same school + year_range).\n'
        + '\n'.join(lines)
        + '\nNothing was changed by this step. Rename or merge the duplicates manually, then run migrate again.'
    )


class Migration(migrations.Migration):

    dependencies = [
        ('marksheet', '0005_batch8_academic_year_lifecycle'),
    ]

    operations = [
        migrations.RunPython(check_no_duplicate_years, migrations.RunPython.noop, elidable=False),
        migrations.AddConstraint(
            model_name='academicyear',
            constraint=models.UniqueConstraint(fields=('school', 'year_range'), name='uniq_academic_year_school_range'),
        ),
    ]
