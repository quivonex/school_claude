# Batch 8 (hand-written to match the models; Django 4.2): deleting an academic year must not
# delete fee structures or fee records. CASCADE -> PROTECT is enforced by Django only, so this
# migration generates no SQL.

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('marksheet', '0005_batch8_academic_year_lifecycle'),
        ('feeStucture', '0003_feerecorddetail_feestucture_student_bacaad_idx'),
    ]

    operations = [
        migrations.AlterField(
            model_name='feestructure',
            name='year',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='marksheet.academicyear'),
        ),
        migrations.AlterField(
            model_name='feerecorddetail',
            name='Year',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='marksheet.academicyear'),
        ),
    ]
