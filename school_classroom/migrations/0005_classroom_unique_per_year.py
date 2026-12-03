# Batch 8 (hand-written): one classroom per school + academic year + standard + division.
# The same standard/division in ANOTHER year is still allowed.
#
# Checked first: if duplicates already exist the migration STOPS with their ids and changes
# nothing. Resolve them (e.g. rename the unused duplicate's division) and run migrate again.

from django.db import migrations, models
from django.db.models import Count


def check_no_duplicate_classrooms(apps, schema_editor):
    Classroom = apps.get_model('school_classroom', 'Classroom')
    keys = ('school_id', 'academic_year', 'standard', 'division')
    duplicates = list(Classroom.objects.values(*keys).annotate(n=Count('id')).filter(n__gt=1).order_by(*keys))
    if not duplicates:
        return
    lines = []
    for row in duplicates:
        ids = list(Classroom.objects.filter(**{k: row[k] for k in keys}).order_by('id').values_list('id', flat=True))
        lines.append(f"  school {row['school_id']} year {row['academic_year']!r} standard {row['standard']!r} "
                     f"division {row['division']!r}: classroom ids {ids}")
    raise RuntimeError(
        'Batch 8 migration stopped: duplicate classrooms exist (same school, year, standard, division).\n'
        + '\n'.join(lines)
        + '\nNothing was changed by this step. Resolve the duplicates manually, then run migrate again.'
    )


class Migration(migrations.Migration):

    dependencies = [
        ('school_classroom', '0004_classroom_academic_year_ref'),
    ]

    operations = [
        migrations.RunPython(check_no_duplicate_classrooms, migrations.RunPython.noop, elidable=False),
        migrations.AddConstraint(
            model_name='classroom',
            constraint=models.UniqueConstraint(fields=('school', 'academic_year', 'standard', 'division'), name='uniq_classroom_school_year_std_div'),
        ),
    ]
