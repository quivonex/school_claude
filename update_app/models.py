from school_attendance.utils import SchoolScopedManager  # batch 6
# update/models.py

from django.db import models

from bus.models import Driver
from student_profile.models import StudentProfile
from school_class_teacher.models import teacherProfile
from school_profile.models import schoolDetails

class TeacherAppUpdate(models.Model):
    version_code = models.CharField(max_length=20)
    is_force_update = models.CharField(max_length=20)
    clear_cache_version_code = models.CharField(max_length=20, blank=True, null=True)
    mandatory_update = models.CharField(max_length=20)
    is_under_maintenance = models.CharField(max_length=20)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)  
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE, null=True, blank=True) 

    def __str__(self):
        return f"Update {self.version_code} (Force: {self.is_force_update})"

    class Meta:
        db_table = 'teacher_app_update'  

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class StudentAppUpdate(models.Model):
    version_code = models.CharField(max_length=20)
    is_force_update = models.CharField(max_length=20)
    clear_cache_version_code = models.CharField(max_length=20, blank=True, null=True)
    mandatory_update = models.CharField(max_length=20)
    is_under_maintenance = models.CharField(max_length=20)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)  
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, null=True, blank=True) 
    
    
    def __str__(self):
        return f"Update {self.version_code} (Force: {self.is_force_update})"

    class Meta:
        db_table = 'student_app_update'  

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



class DriverAppUpdate(models.Model):
    version_code = models.CharField(max_length=20)
    is_force_update = models.CharField(max_length=20)
    clear_cache_version_code = models.CharField(max_length=20, blank=True, null=True)
    mandatory_update = models.CharField(max_length=20)
    is_under_maintenance = models.CharField(max_length=20)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    driver = models.ForeignKey(Driver, on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return f"Driver Update {self.version_code}"

    class Meta:
        db_table = 'driver_app_update'

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# models.py
from django.db import models


class FCMDevice(models.Model):
    teacher_user = models.ForeignKey(teacherProfile, on_delete=models.CASCADE,null=True, blank=True)
    student_user = models.ForeignKey(StudentProfile, on_delete=models.CASCADE,null=True, blank=True)
    token = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.token[:20]}"
