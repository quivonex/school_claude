# Batch 8 (hand-written to match the models; Django 4.2): yearly enrollment + promotion history.
#
# Safe on a live MySQL database:
#   - StudentEnrollment.status grows from 10 to 12 characters (TRANSFERRED); old values kept
#   - only nullable columns / columns with a default are added to student_enrollment
#   - creates the new student_promotion_history table
#   - no table is dropped or recreated, no primary key changes, no row is deleted

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('school_profile', '0003_leavepolicy_carry_forward_paid_leave_and_more'),
        ('marksheet', '0006_batch8_academic_year_unique'),
        ('school_classroom', '0005_classroom_unique_per_year'),
        ('student_profile', '0004_alter_studentprofile_aadhar_card_number_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='studentenrollment',
            name='status',
            field=models.CharField(choices=[('STUDYING', 'Studying'), ('PROMOTED', 'Promoted'), ('DETAINED', 'Detained'), ('LEFT', 'Left'), ('ENROLLED', 'Enrolled'), ('REPEATED', 'Repeated'), ('TRANSFERRED', 'Transferred'), ('COMPLETED', 'Completed')], default='STUDYING', max_length=12),
        ),
        migrations.AddField(
            model_name='studentenrollment',
            name='academic_year_ref',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='enrollments', to='marksheet.academicyear'),
        ),
        migrations.AddField(
            model_name='studentenrollment',
            name='enrollment_date',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='studentenrollment',
            name='previous_enrollment',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='next_enrollments', to='student_profile.studentenrollment'),
        ),
        migrations.AddField(
            model_name='studentenrollment',
            name='created_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='student_enrollments_created', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='studentenrollment',
            name='updated_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='student_enrollments_updated', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='studentenrollment',
            name='is_active',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='studentenrollment',
            name='flag',
            field=models.BooleanField(default=True),
        ),
        migrations.AddIndex(
            model_name='studentenrollment',
            index=models.Index(fields=['school', 'academic_year', 'status'], name='enrol_school_year_status_idx'),
        ),
        migrations.AddIndex(
            model_name='studentenrollment',
            index=models.Index(fields=['classroom', 'roll_number'], name='enrol_classroom_roll_idx'),
        ),
        migrations.CreateModel(
            name='StudentPromotionHistory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('promotion_type', models.CharField(choices=[('PROMOTE', 'Promote'), ('REPEAT', 'Repeat'), ('TRANSFER', 'Transfer'), ('COMPLETE', 'Complete'), ('LEAVE', 'Leave')], max_length=10)),
                ('decision_basis', models.CharField(choices=[('RESULTS_VERIFIED', 'Results verified'), ('AUTHORIZED_DECISION', 'Authorized decision')], default='AUTHORIZED_DECISION', max_length=20)),
                ('promotion_date', models.DateField()),
                ('remarks', models.TextField(blank=True, default='')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('from_academic_year', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='promotions_from', to='marksheet.academicyear')),
                ('from_classroom', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='promotions_from', to='school_classroom.classroom')),
                ('promoted_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='student_promotions', to=settings.AUTH_USER_MODEL)),
                ('school', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='promotion_history', to='school_profile.schooldetails')),
                ('source_enrollment', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='promotions_out', to='student_profile.studentenrollment')),
                ('student', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='promotion_history', to='student_profile.studentprofile')),
                ('target_enrollment', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='promotions_in', to='student_profile.studentenrollment')),
                ('to_academic_year', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='promotions_to', to='marksheet.academicyear')),
                ('to_classroom', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='promotions_to', to='school_classroom.classroom')),
            ],
            options={
                'db_table': 'student_promotion_history',
                'ordering': ['-created_at', '-id'],
                'indexes': [models.Index(fields=['school', 'from_academic_year', 'promotion_type'], name='promo_school_year_type_idx')],
                'constraints': [models.UniqueConstraint(fields=('student', 'from_academic_year'), name='uniq_promotion_student_from_year')],
            },
        ),
    ]
