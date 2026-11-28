from django.apps import AppConfig
from django.db.models.signals import post_delete, post_save, pre_save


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
