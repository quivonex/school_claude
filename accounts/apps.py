from django.apps import AppConfig
from django.db.models.signals import post_delete


def delete_login_with_profile(sender, instance, **kwargs):
    """Deleting a teacher/student/staff/driver profile also deletes its login."""
    if getattr(instance, 'user_id', None):
        from .models import User
        User.objects.filter(pk=instance.user_id).delete()


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
    verbose_name = 'Accounts & Authentication'

    def ready(self):
        from .utils import PROFILE_MODELS
        for label in PROFILE_MODELS.values():
            post_delete.connect(delete_login_with_profile, sender=self.apps.get_model(label),
                                dispatch_uid=f'delete_login_{label}')
