from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models
from django.core.validators import RegexValidator

from school_profile.models import AdminProfile, schoolDetails


class PhoneNumber(models.Model):
    phone_regex = RegexValidator(
        regex=r'^\+\d{1,3} \d{10}$',  # Example: +91-9876543210
        message="Phone number must be entered in the format: +91 XXXXXXXXXX"
    )
    
    phone_number = models.CharField(
        max_length=15,
        unique=True,
        validators=[phone_regex]
    )
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE) 
    created_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, related_name='help_created_by', null=True, blank=True)  # batch 6: was default=1
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='help_updated_by')
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)

    
    class Meta:
        db_table = 'school_help_numbers'

    def __str__(self):
        return self.phone_number

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
