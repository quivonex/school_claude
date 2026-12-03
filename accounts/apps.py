from django.apps import AppConfig
from django.db.models.signals import post_delete, post_save, pre_delete, pre_save


def delete_login_with_profile(sender, instance, **kwargs):
    """Deleting a teacher/student/staff/driver profile also deletes its login."""
    if getattr(instance, 'user_id', None):
        from .models import User
        User.objects.filter(pk=instance.user_id).delete()


def sync_login_active(sender, instance, **kwargs):
    """
    Batch 4: a profile marked inactive (teacher/student/staff who left, soft-deleted
    driver) can no longer log in; re-activating the profile re-enables the login.
    """
    user_id = getattr(instance, 'user_id', None)
    if user_id is not None and hasattr(instance, 'is_active'):
        from .models import User
        User.objects.filter(pk=user_id).exclude(is_active=instance.is_active).update(is_active=instance.is_active)


def normalize_year_fields(sender, instance, **kwargs):
    """Batch 6: store academic years as '2025-2026' whatever format the client sent."""
    from school_attendance.academic_year import normalize_year
    for field in getattr(sender, '_year_fields', ()):
        value = getattr(instance, field, None)
        if value:
            setattr(instance, field, normalize_year(value))


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
    verbose_name = 'Accounts & Authentication'

    def ready(self):
        from .utils import PROFILE_MODELS
        for label in PROFILE_MODELS.values():
            model = self.apps.get_model(label)
            post_delete.connect(delete_login_with_profile, sender=model, dispatch_uid=f'delete_login_{label}')
            post_save.connect(sync_login_active, sender=model, dispatch_uid=f'sync_login_active_{label}')

        from school_attendance.academic_year import YEAR_FIELDS
        for label, field in YEAR_FIELDS:
            model = self.apps.get_model(label)
            model._year_fields = tuple(getattr(model, '_year_fields', ())) + (field,)
            pre_save.connect(normalize_year_fields, sender=model, dispatch_uid=f'normalize_year_{label}')

        # Batch 8: year text <-> AcademicYear FK kept in step, then closed academic years are
        # read-only (also for the existing APIs and cascading deletes). Connected AFTER the
        # year normalization above, so the guard sees the stored format.
        from school_attendance.closed_year import GUARDS, sync_year_reference
        for label in ('school_classroom.Classroom', 'student_profile.StudentEnrollment'):
            pre_save.connect(sync_year_reference, sender=self.apps.get_model(label),
                             dispatch_uid=f'sync_year_reference_{label}')
        for label, guard in GUARDS:
            model = self.apps.get_model(label)
            pre_save.connect(guard, sender=model, dispatch_uid=f'closed_year_save_{label}')
            pre_delete.connect(guard, sender=model, dispatch_uid=f'closed_year_delete_{label}')
        # Batch 9: competitive exams, sports and historical results declare `_year_path`
        from school_attendance.closed_year import guard_year_path, year_path_models
        for model in year_path_models(self.apps):
            label = model._meta.label
            pre_save.connect(guard_year_path, sender=model, dispatch_uid=f'closed_year_path_save_{label}')
            pre_delete.connect(guard_year_path, sender=model, dispatch_uid=f'closed_year_path_delete_{label}')

        # Batch 7: a masked Aadhaar sent back unchanged (XXXXXXXX1234, e.g. a teacher saving a
        # form they loaded) keeps the stored number instead of failing validation.
        from rest_framework import serializers

        from .compliance import drop_masked_echo
        if not getattr(serializers.ModelSerializer, '_keeps_masked_values', False):
            original = serializers.ModelSerializer.to_internal_value

            def to_internal_value(serializer, data):
                return original(serializer, drop_masked_echo(serializer.instance, data))

            serializers.ModelSerializer.to_internal_value = to_internal_value
            serializers.ModelSerializer._keeps_masked_values = True
