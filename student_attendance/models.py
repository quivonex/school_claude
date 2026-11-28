from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models
from django.utils.timezone import now
from datetime import datetime
from school_profile.models import schoolDetails
from student_profile.models import StudentProfile  # Importing studentProfile model
import pytz


class StudentAttendance(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="attendance_records")
    in_time = models.CharField(max_length=50, null=True, blank=True)   # FIXED: Added max_length
    out_time = models.CharField(max_length=50, null=True, blank=True)  # FIXED: Added max_length

    date = models.DateField(default=now)  # Stores the date of attendance
    day = models.CharField(max_length=20, blank=True)  # Stores the day name (Monday, Tuesday, etc.)
    student_name = models.CharField(max_length=255, blank=True, null=True)  # New field
    class_name = models.CharField(max_length=255, blank=True, null=True)  # New field
    standard = models.CharField(max_length=255, blank=True, null=True)  # New field
    division = models.CharField(max_length=255, blank=True, null=True)  # New field
    roll_number = models.IntegerField( blank=True, null=True) # New field
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.first_name} {self.student.last_name} - {self.date} (In: {self.in_time}, Out: {self.out_time})"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

    class Meta:
        indexes = [  # batch 6
            models.Index(fields=["student", "date"]),
            models.Index(fields=["school", "date"]),
        ]


# 