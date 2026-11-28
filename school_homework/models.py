from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models
from school_profile.models import schoolDetails
from school_classroom.models import  Classroom
from school_class_teacher.models import teacherProfile

class SubjectMaster(models.Model):
    school=models.ForeignKey(schoolDetails, on_delete=models.CASCADE) 
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=20)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



class homeworkDetails(models.Model):
    
    """Model to manage class and day-wise homework for students."""
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    subject = models.ForeignKey(
        SubjectMaster, 
        on_delete=models.CASCADE, 
        related_name="hw_subject"  # 🔥 Unique related_name
    ) 
    
    classroom = models.ForeignKey(
        Classroom, 
        on_delete=models.CASCADE, 
        related_name="hw_class"  # 🔥 Unique related_name
    )
    
    teacher = models.ForeignKey(
        teacherProfile, 
        on_delete=models.CASCADE, 
        related_name="hw_assigned"  # 🔥 Unique related_name
    )
   
    assigned_date = models.DateField(blank=False)
    due_date = models.DateField()
    homework_description = models.TextField(blank=False)
    # homework_file = models.FileField(upload_to="homework_files/", null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "homework_school"
    

    def __str__(self):
        return f"{self.classroom} - {self.subject}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
    
    
    
class TeacherTimetable(models.Model):
    DAYS_OF_WEEK = [
        ("Monday", "Monday"),
        ("Tuesday", "Tuesday"),
        ("Wednesday", "Wednesday"),
        ("Thursday", "Thursday"),
        ("Friday", "Friday"),
        ("Saturday", "Saturday"),
        ("Sunday", "Sunday"),
    ]
     
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE, related_name="teacher_timetables")
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="school_timetables")
    day = models.CharField(max_length=20, choices=DAYS_OF_WEEK, blank=False)
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE, related_name="subject_timetables")
    classroom = models.ForeignKey( Classroom, on_delete=models.CASCADE, related_name="classroom_timetables")
   
    start_time = models.TimeField(blank=False)
    end_time = models.TimeField(blank=False)
    academic_year = models.CharField(max_length=10, blank=False)  # Example: "2024-25"
    

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    flag = models.BooleanField(default=True)  # Used for soft delete or active/inactive status

    class Meta:
        db_table = "teacher_timetable"
        verbose_name = "Teacher Timetable"
        verbose_name_plural = "Teacher Timetables"
        unique_together = ["teacher", "day", "start_time"]  # Prevents duplicate entries for the same teacher

    def _str_(self):
        return f"{self.teacher} - {self.subject} ({self.academic_year}, {self.day})"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
    


class TeacherSubjectDetails(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE)
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE)
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE)
    # Batch 4: the year this assignment is for (filled from the classroom when empty)
    academic_year = models.CharField(max_length=20, blank=True, default='')
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.academic_year and self.classroom_id:
            self.academic_year = self.classroom.academic_year or ''
        super().save(*args, **kwargs)

    class Meta:
        db_table = "teacher_subject_details"

    def __str__(self):
        return f" {self.subject} "

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# //////////////   NEW TIMETABLE ////////////////////////



class TimetableEntry(models.Model):
    DAYS_OF_WEEK = [
        ('Monday', 'Monday'),
        ('Tuesday', 'Tuesday'),
        ('Wednesday', 'Wednesday'),
        ('Thursday', 'Thursday'),
        ('Friday', 'Friday'),
        ('Saturday', 'Saturday'),
        ('Sunday', 'Sunday'),
    ]

    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE)
    teacher_subject = models.ForeignKey(TeacherSubjectDetails, on_delete=models.CASCADE,null=True)
    day = models.CharField(max_length=10, choices=DAYS_OF_WEEK)
    period_detail = models.JSONField(null=True)  # Replaces period_number, start_time, end_time

    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    class Meta:
        db_table = "studentNew_timetable"
        unique_together = ('classroom', 'day', 'teacher_subject')

