from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models
from datetime import datetime, timedelta
from school_profile.models import schoolDetails
from school_class_teacher.models import teacherProfile


class TeacherAttendance(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    user = models.ForeignKey(teacherProfile, on_delete=models.CASCADE)
    date = models.DateField()
    in_time = models.CharField(max_length=20, blank=True, null=True)
    out_time = models.CharField(max_length=20, blank=True, null=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    photo = models.CharField(max_length=255, blank=True, null=True)
    out_photo = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        unique_together = ('user', 'date')
        db_table = 'attendance_teacher'

    def convert_to_12hr_format(self, time_str):
        if time_str:
            try:
                time_obj = datetime.strptime(time_str, '%H:%M:%S')
                return time_obj.strftime('%I:%M:%S %p')
            except ValueError:
                return None
        return None

    def __str__(self):
        return f"{self.user.name} - {self.date}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)