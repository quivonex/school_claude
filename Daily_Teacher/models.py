from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models

# Create your models here.
from django.db import models
from school_profile.models import schoolDetails
from school_homework.models import SubjectMaster
from school_classroom.models import  Classroom
# Create your models here.
from django.db import models
from school_class_teacher.models import teacherProfile

class LectureDescription(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    lec_no = models.IntegerField()
    class_name = models.CharField(max_length=255,blank=True, null=True) # Avoid using "class" as it's a Python keyword
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE)
    is_off = models.BooleanField(default=False)
    reason = models.TextField(blank=True, null=True)
    chapter = models.CharField(max_length=255,blank=True, null=True)
    learning_outcomes = models.TextField(blank=True, null=True)
    teaching_methods = models.TextField(blank=True, null=True)
    teaching_aids = models.TextField(blank=True, null=True)
    teacher_activity = models.TextField(blank=True, null=True)
    student_activity = models.TextField(blank=True, null=True)
    assessment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return f"Lec {self.lec_no} - {self.class_name} - {self.subject}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



class DailyTeacher(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    date = models.DateField()
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE)
    today_spl = models.TextField(blank=True, null=True)
    lec_descriptions = models.ManyToManyField(LectureDescription)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.teacher.first_name} - {self.date}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)