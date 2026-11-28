from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models

from school_class_teacher.models import teacherProfile
from school_profile.models import AdminProfile
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from school_profile.models import schoolDetails

class teacher_leave_appDetails(models.Model):
   
     class LeaveType(models.TextChoices):
        CASUAL = 'Casual', 'Casual'
        SICK = 'Sick', 'Sick'
        PAID = 'Paid', 'Paid' 

     class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        APPROVED = 'Approved', 'Approved'
        REJECTED = 'Rejected', 'Rejected'

     id = models.AutoField(primary_key=True)
     user = models.ForeignKey(teacherProfile, on_delete=models.CASCADE)
     leave_type = models.CharField(max_length=50, choices=LeaveType.choices)
     start_date = models.DateField()
     end_date = models.DateField()
     reason = models.TextField()
     status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)  
     school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    
    
    
     class Meta:
        db_table = 'teacher_leave_app_details'
        verbose_name = 'teacher_leave_app Details'
        verbose_name_plural = 'teacher_leave_app Details'

     objects = SchoolScopedManager()  # batch 6: only the request's school
     all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
        
     def __str__(self):
           return f"{self.user.username} - {self.leave_type} - {self.status}"


#  For Student 



from django.db import models
from student_profile.models import StudentProfile

class student_leave_appDetails(models.Model):

    class LeaveType(models.TextChoices):
        CASUAL = 'Casual', 'Casual'
        SICK = 'Sick', 'Sick'

    class Status(models.TextChoices):
        APPROVED = 'Approved', 'Approved'

    id = models.AutoField(primary_key=True)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    leave_type = models.CharField(max_length=50, choices=LeaveType.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.APPROVED)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    class Meta:
        db_table = 'student_leave_app'
        verbose_name = 'student_leave_app'
        verbose_name_plural = 'student_leave_app'

    def __str__(self):
        return f"{self.student.username} - {self.leave_type} - {self.status}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
# 