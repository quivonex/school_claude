from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models
from school_profile.models import AdminProfile, schoolDetails

class ContactUs(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    school_name = models.CharField(max_length=255, default=" ")
    school_logo = models.ImageField(null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    phone_no = models.CharField(max_length=15)
    email = models.EmailField(null=True, blank=True)
    website = models.URLField(null=True, blank=True)
    instagram = models.URLField(null=True, blank=True)
    facebook = models.URLField(null=True, blank=True)
    twitter = models.URLField(null=True, blank=True)
    linkedin = models.URLField(null=True, blank=True)
    created_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, related_name='contactUs_created_by', null=True, blank=True)  # batch 6: was default=1
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='contactUs_updated_by')
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)

    class Meta:
        db_table = 'school_contact_us'

    def __str__(self):
        return self.school_name

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)