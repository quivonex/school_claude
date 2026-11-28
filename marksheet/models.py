from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models

from school_profile.models import schoolDetails

class AcademicYear(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    year_range = models.CharField(max_length=9)  # e.g., "2024-2025"
    is_active = models.BooleanField(default=True)
    # Batch 4: exactly one year per school is the CURRENT one (marksheet/year_set_current/)
    is_current = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return self.year_range

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

# Create your models here.
class ExamMaster(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    name = models.CharField(max_length=100)  # e.g., Unit Test, Mid Term, Final Exam
    year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE,null=True, blank=True,)
    start_date = models.DateField()
    end_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)



    def __str__(self):
        return self.name

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

   
# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////


from django.db import models
from  school_homework.models import SubjectMaster
from school_classroom.models import Classroom

class ExamSubject(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    exam = models.ForeignKey(ExamMaster, on_delete=models.CASCADE)
    exam_type = models.CharField(max_length=255,null=True, blank=True,)
    # subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE)
    subjects = models.ManyToManyField(SubjectMaster)  # Changed to ManyToMany
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE,null=True, blank=True,)
    name = models.CharField(max_length=255)
    total_marks = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)


    def __str__(self):
        return f"{self.name} "

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

   
# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////


from student_profile.models import StudentProfile

class MarksEntry(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    exam_subject = models.ForeignKey(ExamSubject, on_delete=models.CASCADE)
    marks_obtained = models.IntegerField()
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE, default=1)  # ID of default subject
    is_active = models.BooleanField(default=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

    class Meta:
        indexes = [  # batch 6
            models.Index(fields=["student", "exam_subject"]),
        ]


# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

class Timetable(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    exam = models.ForeignKey(ExamMaster, on_delete=models.CASCADE)
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE,null=True)  # ✅ This is important
    exam_subject = models.ForeignKey(ExamSubject, on_delete=models.CASCADE,null=True)  # ✅ This is important
    # classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, null=True, blank=True)
    # ExamSubject
    standard = models.CharField(max_length=50,null=True)  # Add the standard field
    exam_date = models.DateField(null=True,unique=True)  # When the subject exam will be held
    start_time = models.TimeField(null=True)  # Start time of the exam
    end_time = models.TimeField(null=True)    # End time of the exam
    start_date = models.DateField(null=True, blank=True)  # ✅ Add this
    end_date = models.DateField(null=True, blank=True)    # ✅ Add this
    total_marks = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# ///////////////////////////////////////////////////////////////////////////////////////////////////////