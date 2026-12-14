from school_attendance.utils import SchoolScopedManager  # batch 6
import io
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator,validate_email

# from school_class_teacher.models import teacherProfile
# from school_attendance import school_class_teacher
# from student_profile.models import StudentProfile
from state.models import State, District, Taluka, LocationMaster

class Trust(models.Model):
    name = models.CharField(max_length=255)
    registration_number = models.CharField(max_length=100, unique=True)
    slogan = models.CharField(max_length=255, blank=True, null=True)
    trust_logo = models.ImageField(upload_to='trust_logos/', blank=True, null=True)
    trust_logo2 = models.ImageField(upload_to='trust_logos/', blank=True, null=True)
    established_date = models.DateField()
    trustee_name = models.CharField(max_length=255)
    address = models.TextField()
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        help_text="Latitude in decimal degrees format (e.g., 18.5204)",
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        help_text="Longitude in decimal degrees format (e.g., 73.8567)",
    )
    

    contact_email = models.EmailField()
    website = models.URLField(blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    flag = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class schoolDetails(models.Model):
    id = models.AutoField(primary_key=True)
    school_name = models.CharField(max_length=255, blank=False)
    school_logo = models.ImageField(upload_to='school_logos/', blank=True, null=True)
    slogan = models.CharField(max_length=255, blank=True, null=True)
    register_number = models.CharField(max_length=100, blank=False, unique=True, validators=[
        RegexValidator(
            regex='^[A-Z0-9]+$',
            message='Register number must be alphanumeric and uppercase.'
        )
    ])
    email_id = models.TextField(blank=False)
    contact_number = models.TextField(blank=False)
    address = models.TextField(blank=True, null=True)
    pin_code = models.CharField(max_length=6,blank=False,validators=[RegexValidator(regex=r'^[1-9][0-9]{5}$',message="Enter a valid 6-digit pincode.")])
    grant_certificate = models.ImageField(upload_to='grant_certificate/', blank=True, null=True)
    trust_description = models.TextField(blank=True, null=True)
    telephone_number = models.CharField(max_length=15, blank=False,null=True )
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        help_text="Latitude in decimal degrees format (e.g., 18.5204)",
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        blank=True,
        null=True,
        help_text="Longitude in decimal degrees format (e.g., 73.8567)",
    )
    allowed_area = models.IntegerField(blank=True, null=True, help_text="Numeric code for the allowed area")

    affilation_number = models.CharField(
        max_length=11, unique=False, blank=False, 
        validators=[RegexValidator(regex=r'^\d{11}$', message='Affiliation number must be exactly 11 digits.')]
    )
    school_index_number = models.CharField(
        max_length=7, unique=False, blank=False, 
        validators=[RegexValidator(regex=r'^\d{7}$', message='School index number must be exactly 7 digits.')]
    )
    trust_name = models.CharField(max_length=255, blank=False, )
    trust= models.ForeignKey(Trust, on_delete=models.CASCADE,  blank=True, null=True) 
    country = models.CharField(max_length=100,default="India")
    state= models.ForeignKey(State, on_delete=models.CASCADE,  blank=True, null=True) 
    district= models.ForeignKey(District, on_delete=models.CASCADE,  blank=True, null=True) 
    taluka= models.ForeignKey(Taluka, on_delete=models.CASCADE,  blank=True, null=True)
    locality = models.CharField(max_length=255,blank=True,null=True)
    location = models.ForeignKey(LocationMaster,on_delete=models.PROTECT,related_name="schools",blank=True,null=True)                            

    # District Taluka

    school_establish_year = models.PositiveIntegerField(blank=False, null=False, )
    principle_name = models.CharField(max_length=255, blank=False, )
    board_name = models.CharField(max_length=100, blank=False, null= True) 
    upi_id = models.CharField(max_length=100,blank=True, null=True)
    SCHOOL_TYPE_CHOICES = [
        ('Private', 'Private'),
        ('Public', 'Public'),
        ('Government', 'Government'),
        ('Semi-Government', 'Semi-Government'),
        ('Other', 'Other')
    ]
    school_type = models.CharField(
        max_length=20, choices=SCHOOL_TYPE_CHOICES, blank=False, default='Other'
    )
    school_grade = models.CharField(max_length=50, blank=True, null=True)
    website = models.URLField(max_length=255, blank=True, null=True)
    school_start_time = models.CharField(max_length=20, blank=True, null=True)
    school_end_time = models.CharField(max_length=20, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
       

    class Meta:
        db_table = 'school_details'
        verbose_name = 'school Details'
        verbose_name_plural = 'school Details'

    def __str__(self):
        return self.school_name


from accounts.models import RoleUserManager
from accounts.models import User


class AdminProfileManager(RoleUserManager):
    role = User.Role.ADMIN


class AdminProfile(User):
    """
    School admin.

    This is a *proxy* of accounts.User: there is no separate admin table any
    more. id, first_name, last_name, username, email, password, school,
    created_at, updated_at, is_active and flag all live on accounts.User, and
    `AdminProfile.objects` only returns ADMIN users, so existing code such as
    AdminProfile.objects.get(username=...) and FKs to AdminProfile keep working.
    """

    objects = AdminProfileManager()

    class Meta:
        proxy = True
        verbose_name = 'Admin Profile'
        verbose_name_plural = 'Admin Profiles'

    def save(self, *args, **kwargs):
        self.role = User.Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self):
        return self.username



from django.db import models
import json

class RoleTabAccess(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE,  null=True, blank=True)
    role = models.CharField(max_length=50, unique=True)
    allowed_tabs = models.JSONField(default=list)  # Stores list of tab names

    class Meta:
        db_table = 'role_tab_access'
        verbose_name = 'Role Tab Access'
        verbose_name_plural = 'Roles Tab Accesses'

    def __str__(self):
        return self.role

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


from django.core.validators import RegexValidator, EmailValidator
class BranchMaster(models.Model):
    id = models.AutoField(primary_key=True)
    branch_name = models.CharField(max_length=255, blank=False, unique=True)
    branch_code = models.CharField(max_length=20, blank=False, unique=True, validators=[
        RegexValidator(
            regex='^[A-Z0-9]+$',
            message='Branch code must be alphanumeric and uppercase.'
        )
    ])
    email_id = models.EmailField(
        max_length=255, blank=False, validators=[EmailValidator])
    booking_contact = models.TextField(blank=False)
    delivery_contact = models.TextField(blank=False)
    address = models.TextField(blank=True, null=True)
    pincode = models.CharField(max_length=10, blank=False, validators=[
        RegexValidator(
            regex='^\\d{6}$',
            message='Pincode must be a 6-digit number.'
        )
    ])
    latitude = models.FloatField(
        blank=True, null=True, default=0.0,
        validators=[RegexValidator(
            regex='^-?([0-8]?[0-9]|90)\\.([0-9]{1,15})$',
            message='Latitude must be a valid float value between -90 and 90.'
        )]
    )
    longitude = models.FloatField(
        blank=True, null=True, default=0.0,
        validators=[RegexValidator(
            regex='^-?((1[0-7][0-9])|([0-9]{1,2}))\\.([0-9]{1,15})$',
            message='Longitude must be a valid float value between -180 and 180.'
        )]
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)


class Notice(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True)
    students = models.ManyToManyField('student_profile.StudentProfile', blank=True)
    teachers = models.ManyToManyField('school_class_teacher.teacherProfile', blank=True)

    title = models.CharField(max_length=255)
    message = models.TextField()
    file = models.FileField(upload_to='notices/', blank=True, null=True)
    audience = models.CharField(max_length=50, choices=[
        ('All', 'All'),
        ('Students', 'Students'),
        ('Teachers', 'Teachers'),
        ('Parents', 'Parents'),
        ('SelectedTeachers', 'SelectedTeachers'),
        ('SelectedStudents', 'SelectedStudents'),
        # Add more groups as needed
    ])
    
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now_add=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.title} - {self.audience}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



# //////////////////////////////////////////////////////

from django.db import models

class Visitor(models.Model):
    
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=255)
    contact_number = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    purpose_of_visit = models.CharField(max_length=50)
    visiting_person = models.CharField(max_length=255, help_text="Name of staff/person they are visiting")
    visit_date = models.DateField(auto_now_add=True)
    time_in = models.TimeField()
    time_out = models.TimeField(blank=True, null=True)
    id_proof_type = models.CharField(max_length=50, blank=True, null=True)
    id_proof_number = models.CharField(max_length=100, blank=True, null=True)
    remarks = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.full_name} - {self.visit_date}"

    class Meta:
        ordering = ['-visit_date']

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# ///////////////////////////////////////////////////////////////////////



class StaffTour(models.Model):
    STAFF_ROLE_CHOICES = [
        ('Teacher', 'Teacher'),
        ('Principal', 'Principal'),
        ('Admin', 'Admin Staff'),
        ('Other', 'Other'),
    ]
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    teacher = models.ForeignKey('school_class_teacher.teacherProfile', on_delete=models.CASCADE)
    full_name = models.CharField(max_length=255, blank=True, null=True)
    role = models.CharField(max_length=50, choices=STAFF_ROLE_CHOICES)
    contact_number = models.CharField(max_length=15, blank=True, null=True)
    purpose_of_tour = models.TextField()
    location = models.CharField(max_length=255, help_text="City / Place they are visiting")
    tour_date = models.DateField()
    time_out = models.TimeField()
    expected_return_time = models.TimeField()
    actual_return_time = models.TimeField(blank=True, null=True)
    vehicle_details = models.CharField(max_length=255, blank=True, null=True, help_text="Vehicle No / Driver details if any")
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.full_name} - {self.tour_date}"

    class Meta:
        ordering = ['-tour_date']

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

#//////////////////////////////////////////////////////////////////////////////

class DonationRegister(models.Model):
    DONATION_TYPE_CHOICES = [
        ('cash', 'Cash'),
        ('item', 'Item'),
        ('service', 'Service'),
        ('other', 'Other')
    ]
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    donor_name = models.CharField(max_length=255, help_text="Name of the person, trust, group, or batch")
    contact_number = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    donation_type = models.CharField(max_length=50, choices=DONATION_TYPE_CHOICES)
    donation_details = models.TextField(help_text="Details of donation - item name, amount, etc.")
    donation_date = models.DateField(auto_now_add=True)
    estimated_value = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, help_text="Estimated value in INR")
    received_by = models.CharField(max_length=255, help_text="Name of staff/principal who received the donation")
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.donor_name} - {self.donation_date}"

    class Meta:
        ordering = ['-donation_date']

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



# ////////////////////////////////////////////////////////////////

from django.db.models import JSONField



class TimeMaster(models.Model):
    DAYS = [
        ('MON', 'Monday'),
        ('TUE', 'Tuesday'),
        ('WED', 'Wednesday'),
        ('THU', 'Thursday'),
        ('FRI', 'Friday'),
        ('SAT', 'Saturday'),
        ('SUN', 'Sunday'),
    ]
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    periods = JSONField(help_text="List of periods with start/end times",null=True,blank=True)  # Example below
    weekday = models.CharField(max_length=3, choices=DAYS)
    break_time = models.ManyToManyField('BreakTime', blank=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f" ({self.start_time} - {self.end_time})"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class BreakTime(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    start_break = models.TimeField()
    end_break = models.TimeField()
    break_number = models.PositiveIntegerField()

    class Meta:
        ordering = ['break_number']

    def __str__(self):
        return f"{self.name} ({self.start_break} - {self.end_break})"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class Period(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    # time_master = models.ForeignKey(TimeMaster, on_delete=models.CASCADE, related_name='periods')
    period_number = models.PositiveIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # unique_together = ('time_master', 'period_number')
        ordering = ['period_number']

    def __str__(self):
        return f"{self.time_master.get_weekday_display()} - Period {self.period_number}: {self.start_time} to {self.end_time}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# ////////////////////////////////////////////////////////////////////////////////////////////////////////////////

# Define leave entitlements per role
class LeavePolicy(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    role =  models.CharField(max_length=100)
    sick_leave = models.IntegerField(default=0)
    casual_leave = models.IntegerField(default=0)
    personal_leave = models.IntegerField(default=0)   # = teacher's paid leave
    # Batch 4: at the year rollover, carry unused paid leave into the new year?
    carry_forward_paid_leave = models.BooleanField(default=False)
    max_carry_forward = models.PositiveIntegerField(default=0, help_text="0 = no limit")

    def __str__(self):
        return f"Leave Policy for {self.role}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
