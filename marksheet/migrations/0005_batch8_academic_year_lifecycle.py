# Batch 8 (hand-written to match the models; Django 4.2): academic-year lifecycle.
#
# Safe on a live MySQL database:
#   - only ADDS nullable columns / columns with a default (existing rows: status OPEN, no dates)
#   - ExamMaster.year CASCADE -> PROTECT is a Django-side rule only (no SQL is generated)
#   - creates the new marksheet_academicyearstatuschange table
#   - no table is dropped or recreated, no primary key changes, no row is deleted

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('school_profile', '0003_leavepolicy_carry_forward_paid_leave_and_more'),
        ('marksheet', '0004_marksentry_marksheet_m_student_feeeda_idx'),
    ]

    operations = [
        migrations.AddField(
            model_name='academicyear',
            name='start_date',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='academicyear',
            name='end_date',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='academicyear',
            name='status',
            field=models.CharField(choices=[('DRAFT', 'Draft'), ('OPEN', 'Open'), ('CLOSED', 'Closed'), ('ARCHIVED', 'Archived')], default='OPEN', max_length=10),
        ),
        migrations.AddField(
            model_name='academicyear',
            name='description',
            field=models.CharField(blank=True, default='', max_length=255),
        ),
        migrations.AddField(
            model_name='academicyear',
            name='created_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='academic_years_created', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='academicyear',
            name='updated_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='academic_years_updated', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='academicyear',
            name='closed_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='academic_years_closed', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='academicyear',
            name='closed_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name='academicyear',
            index=models.Index(fields=['school', 'is_current'], name='acad_year_school_current_idx'),
        ),
        migrations.AddIndex(
            model_name='academicyear',
            index=models.Index(fields=['school', 'status'], name='acad_year_school_status_idx'),
        ),
        migrations.AlterField(
            model_name='exammaster',
            name='year',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='marksheet.academicyear'),
        ),
        migrations.CreateModel(
            name='AcademicYearStatusChange',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(choices=[('CREATE', 'Create'), ('OPEN', 'Open'), ('CLOSE', 'Close'), ('ARCHIVE', 'Archive'), ('REOPEN', 'Reopen'), ('SET_CURRENT', 'Set current')], max_length=12)),
                ('from_status', models.CharField(blank=True, default='', max_length=10)),
                ('to_status', models.CharField(blank=True, default='', max_length=10)),
                ('reason', models.TextField(blank=True, default='')),
                ('summary', models.JSONField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('academic_year', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='status_changes', to='marksheet.academicyear')),
                ('changed_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='academic_year_changes', to=settings.AUTH_USER_MODEL)),
                ('school', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='academic_year_changes', to='school_profile.schooldetails')),
            ],
            options={
                'ordering': ['-created_at', '-id'],
            },
        ),
    ]
