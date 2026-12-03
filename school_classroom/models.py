from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models
from school_class_teacher.models import teacherProfile
from school_profile.models import schoolDetails,AdminProfile


class Classroom(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='classroom', null=True, blank=True)
    academic_year = models.CharField(max_length=20)
    # Batch 8: the marksheet.AcademicYear row of `academic_year` (kept in step by a pre_save hook;
    # empty when no single year of the school matches the text - see academic_year_report)
    academic_year_ref = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='classrooms')
    standard = models.CharField(max_length=100)  
    division = models.CharField(max_length=100)
    total_students = models.PositiveIntegerField()
    class_teacher = models.ForeignKey(teacherProfile,on_delete=models.SET_NULL, null=True, blank=True, related_name='class_teacher_of')
    created_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, related_name='Classroom_created_by', null=True, blank=True)  # batch 6: was default=1
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='Classroom_updated_by')
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)


    def __str__(self):
        return f"{self.standard} - {self.division} ({self.academic_year})"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

    class Meta:
        indexes = [  # batch 6
            models.Index(fields=["school", "academic_year", "standard", "division"]),
        ]
        constraints = [  # batch 8: same standard + division allowed once per school and year
            models.UniqueConstraint(fields=['school', 'academic_year', 'standard', 'division'],
                                    name='uniq_classroom_school_year_std_div'),
        ]



# ///////////////////////////////////////////////////////////////////////////////////////////////


from django.db import models

class Event(models.Model):
    """Model to store event details including gallery images."""
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    event_id = models.AutoField(primary_key=True)
    event_name = models.CharField(max_length=255, blank=False)
    event_description = models.TextField(blank=False)
    event_date = models.DateField(blank=False)
    remarks = models.TextField(blank=True, null=True)
    is_active= models.BooleanField(default=True)

    class Meta:
        db_table = 'school_events'
        verbose_name = 'School Event'
        verbose_name_plural = 'School Events'

    def __str__(self):
        return self.event_name

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class EventImage(models.Model):
    """Model to store images related to events in 'media/event/' folder."""
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    event = models.ForeignKey(Event, related_name="gallery_images", on_delete=models.CASCADE)
    image = models.ImageField(upload_to='event/')  # Storing images in 'media/event/' folder
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_active= models.BooleanField(default=True)

    class Meta:
        db_table = 'event_images'

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# //////////////////////////////////////////////////////////////////////////////////////////////////////////


