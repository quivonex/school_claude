from school_attendance.utils import SchoolScopedManager  # batch 6
    # models.py
from django.db import models
from school_profile.models import schoolDetails,AdminProfile


class SchoolLeaveCalendar(models.Model):    
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="leave_calendar")  
    month = models.CharField(max_length=255)          
    from_date = models.DateField(null=True, blank=True)   
    to_date = models.DateField(null=True, blank=True)      
    festival = models.CharField(max_length=255)   
    paid_holiday = models.BooleanField(default=True) 

    created_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, related_name='HolidayCal_created_by', null=True, blank=True)  # batch 6: was default=1
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='HolidayCal_updated_by')
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
       

    class Meta:        
        db_table = 'school_leave_calendar'
    
    def __str__(self):
        return self.month

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

