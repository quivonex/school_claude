from django.apps import AppConfig


class FeestuctureConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'feeStucture'

    def ready(self):
        from django.db.models.signals import post_save
        from .automatic import student_saved, structure_saved
        from .models import FeeStructure
        from student_profile.models import StudentProfile
        post_save.connect(student_saved, sender=StudentProfile, dispatch_uid='auto_student_fee')
        post_save.connect(structure_saved, sender=FeeStructure, dispatch_uid='auto_structure_fee')
