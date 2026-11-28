from school_attendance.fields import EncryptedCharField  # batch 7: Aadhaar encrypted at rest
from school_attendance.utils import SchoolScopedManager  # batch 6
from accounts.models import ProfileManager, ScopedProfileManager
from django.db import models
from django.conf import settings
from django.core.validators import RegexValidator
from django.contrib.auth.hashers import check_password
from superuser.models import SuperAdmin
from school_profile.models import schoolDetails
from django.core.exceptions import ValidationError
from school_profile.models import schoolDetails,AdminProfile  

def validate_pdf(value):
    """ Ensure uploaded file is a PDF. """
    if not value.name.endswith('.pdf'):
        raise ValidationError("Only PDF files are allowed.")
    
class teacherProfile(models.Model):
    ROLE_CHOICES = [
        ('Teacher', 'Teacher'),
        ('Principal', 'Principal'),
        ('Clerk', 'Clerk'),
        ('Librarian', 'Librarian'),
        ('Lab Assistant', 'Lab Assistant'),
        ('Admin Staff', 'Admin Staff'),
        ('Security', 'Security'),
        ('Peon', 'Peon'),
        ('Other', 'Other'),
    ]
    id = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=50, blank=False, default="")
    middel_name = models.CharField(max_length=50, blank=False, default="")
    last_name = models.CharField(max_length=50,blank=False, default="")
    role = models.CharField(max_length=20, default="Teacher")
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='teachers', null=True, blank=True)
    teacher_photo = models.ImageField(upload_to='school_attendance/teacher_profile/photo', blank=True, null=True)
    date_of_birth = models.DateField(blank=False, null=False)
    no_sick_leave = models.PositiveIntegerField(blank=True, null=True,default=0)
    no_casual_leave = models.PositiveIntegerField(blank=True, null=True,default=0)
    no_paid_leave = models.PositiveIntegerField(blank=True, null=True,default=0)
    pan_card = models.FileField(upload_to='teacher_documents/pan_card/', blank=True, null=True)

    GENDER_CHOICES = [('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')]
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=False, default="Male")

    nationality = models.CharField(max_length=100, blank=False, default="")
    religion = models.CharField(max_length=100, blank=False, default="")
    blood_group = models.CharField(max_length=5, blank=False, default="")

    mobile_number = models.CharField(
        max_length=10, blank=False, default="",
        validators=[RegexValidator(regex=r'^\d{10}$', message='Mobile number must be exactly 10 digits.')]
    )
    alternate_contact_number = models.CharField(
        max_length=10, blank=True, default="",
        validators=[RegexValidator(regex=r'^\d{10}$', message='Alternate contact number must be exactly 10 digits.')]
    )

    permanent_address = models.TextField(blank=False, default="")
    current_address = models.TextField(blank=False, default="")

    specialization = models.CharField(max_length=255, blank=False, default="")
    highest_qualification = models.CharField(max_length=255, blank=False, default="")
    university_name = models.CharField(max_length=255, blank=False, default="")
    passing_year = models.PositiveIntegerField(blank=False, default=0)

    total_experience = models.PositiveIntegerField(blank=False, default=0)
    previous_school = models.CharField(max_length=255, blank=True, null=True, default="")
    previous_school_release_date = models.DateField(blank=True, null=True)
    previous_designation = models.CharField(max_length=255, blank=True, null=True, default="")

    EMPLOYMENT_TYPE_CHOICES = [('Full-Time', 'Full-Time'), ('Part-Time', 'Part-Time'), ('Contract', 'Contract')]
    employment_type = models.CharField(max_length=20, choices=EMPLOYMENT_TYPE_CHOICES, blank=False, default="Full-Time")

    DESIGNATION_CHOICES = [('Teacher', 'Teacher'), ('Assistant Teacher', 'Assistant Teacher'), ('HOD', 'HOD'),
        ('Principal', 'Principal'),
        ('Clerk', 'Clerk'),
        ('Librarian', 'Librarian'),
        ('Lab Assistant', 'Lab Assistant'),
        ('Admin Staff', 'Admin Staff'),
        ('Security', 'Security'),
        ('Peon', 'Peon'),
        ('Other', 'Other'),]
    designation = models.CharField(max_length=50, choices=DESIGNATION_CHOICES, blank=False, default="Teacher")

    medical_conditions = models.TextField(blank=True, null=True, default="")

    MARITAL_STATUS_CHOICES = [('Single', 'Single'), ('Married', 'Married'), ('Divorced', 'Divorced')]
    marital_status = models.CharField(max_length=20, choices=MARITAL_STATUS_CHOICES, blank=False, default="Single")
    pincode = models.CharField(max_length=6, blank=True, default="", validators=[RegexValidator(regex=r'^\d{6}$', message='Pincode must be exactly 6 digits.')])
    caste = models.CharField(max_length=100, blank=True, default="")
    sub_caste = models.CharField(max_length=100, blank=True, default="")
    category = models.CharField(max_length=100, blank=True, default="")
    aadhar_no = EncryptedCharField(  # batch 7: encrypted; column 128, input still 12 digits
        max_length=128, plain_max_length=12, blank=True, default="",
        validators=[RegexValidator(regex=r'^\d{12}$', message='Aadhar Card number must be exactly 12 digits.')]
    )
    joining_date = models.DateField(blank=True, null=True)

    # Login account (username/password) lives on accounts.User.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
        related_name='teacher_profile',
    )
    objects = ScopedProfileManager()  # batch 6: + scoped to the request's school
    all_objects = ProfileManager()  # batch 6: unscoped (deliberate cross-school queries)

    
    aadhar_card = models.ImageField(upload_to='teacher_documents/aadhar_card/', blank=True, null=True)
    degree_certificate = models.ImageField(upload_to='teacher_documents/degree_certificate/', blank=True, null=True)
    character_certificate = models.ImageField(upload_to='teacher_documents/character_certificate/', blank=True, null=True)

    last_six_months_bank_statements = models.FileField(
        upload_to='teacher_documents/bank_statements/',
        blank=True,
        null=True,
        validators=[validate_pdf]  # ✅ Allows only PDF files
    )

    last_three_months_payment_slips = models.FileField(
        upload_to='teacher_documents/payment_slips/',
        blank=True,
        null=True,
        validators=[validate_pdf]  # ✅ Allows only PDF files
    )

    created_by = models.ForeignKey(
        AdminProfile, 
        on_delete=models.CASCADE, 
        related_name="created_teacher_profiles",null=True, blank=True,
    )
    updated_by = models.ForeignKey(
        AdminProfile, 
        on_delete=models.CASCADE, 
        related_name="updated_teacher_profiles",null=True, blank=True,
    )
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
    reported_by=models.ForeignKey(
        SuperAdmin, 
        on_delete=models.CASCADE, 
        null=True, blank=True,
    )
    reporting_completed = models.BooleanField(default=True)
    reporting_date =models.DateField(blank=True, null=True)


    class Meta:
        db_table = 'teacher_profile'
        verbose_name = 'Teacher Profile'
        verbose_name_plural = 'Teacher Profiles'

    # def __str__(self):
    #     return f"{self.first_name or ''} {self.middel_name or ''} {self.last_name or ''}".strip()

    def __str__(self):
        return f"{self.first_name} {self.middel_name} {self.last_name}".strip()

    @property
    def username(self):
        """Login username now lives on accounts.User (read-only here)."""
        return self.user.username if self.user_id else None




class teacherDocuments(models.Model):
    id = models.AutoField(primary_key=True)
    teacher = models.OneToOneField(
        teacherProfile, on_delete=models.CASCADE, related_name='documents'
    )

    aadhar_card = models.ImageField(upload_to='teacher_documents/aadhar_card/', blank=True, null=True)
    degree_certificate = models.ImageField(upload_to='teacher_documents/degree_certificate/', blank=True, null=True)
    character_certificate = models.ImageField(upload_to='teacher_documents/character_certificate/', blank=True, null=True)

    last_six_months_bank_statements = models.FileField(
        upload_to='teacher_documents/bank_statements/',
        blank=True,
        null=True,
        validators=[validate_pdf]  # ✅ Allows only PDF files
    )

    last_three_months_payment_slips = models.FileField(
        upload_to='teacher_documents/payment_slips/',
        blank=True,
        null=True,
        validators=[validate_pdf]  # ✅ Allows only PDF files
    )

    class Meta:
        db_table = 'teacher_documents'
        verbose_name = 'Teacher Document'
        verbose_name_plural = 'Teacher Documents'

    def __str__(self):
        return f"Documents for {self.teacher.id}"




# ////////////////////////////////////////////////////////////////////



from django.db import models
from decimal import Decimal
# from teacher_profile.models import teacherProfile

class teacher_paymentDetails(models.Model):
    # Batch 4: ForeignKey (was OneToOne) -> one salary record per teacher per year.
    # Duplicate (teacher, year) is refused by teacher_paymentDetailsSerializer.
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE, related_name='payment_details')
    year = models.IntegerField(null=True)
    uan_number = models.CharField(max_length=50, blank=True, null=True)
    esic_number = models.CharField(max_length=50, blank=True, null=True)
    pf_number = models.CharField(max_length=50, blank=True, null=True)
    basic_salary = models.FloatField(blank=True, null=True)
    hra = models.FloatField(default=0)
    conveyance_allowance = models.FloatField(default=0)
    special_allowance = models.FloatField(default=0)
    salary_difference = models.FloatField(blank=True, null=True)
        
        
    class Meta:
            db_table = 'teacher_payment_details'
            verbose_name = 'teacher_payment Details'
            verbose_name_plural = 'teacher_payment Details'
        
    def __str__(self):
            return f"{self.teacher} - {self.year}"  # batch 6: was a number (Django needs text)

class teacher_Payment_report(models.Model):
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE,null=True)
    month = models.DateField()  # Store the month (e.g., "2025-01-01") as a DateField
    uan_number = models.CharField(max_length=50, blank=True, null=True)
    esic_number = models.CharField(max_length=50, blank=True, null=True)
    pf_number = models.CharField(max_length=50, blank=True, null=True)
    basic_salary = models.FloatField(blank=True, null=True)
    hra = models.FloatField(default=0)
    conveyance_allowance = models.FloatField(default=0)
    special_allowance = models.FloatField(default=0)
    salary_difference = models.FloatField(blank=True, null=True)
    earned_basic_salary = models.FloatField(blank=True, null=True)
    gross_salary = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal(0))
    
   
    prof_tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal(0))
    pf_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal(0))
    mlwf_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal(0))
    esic_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal(0))
    present_days = models.CharField(max_length=50, null=True, blank=True)
    deduction_total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal(0))
    net_salary = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal(0))
    
   
    class Meta:
            db_table = 'teacher_payment_report'
            verbose_name = 'teacher_payment_report '
            verbose_name_plural = 'teacher_payment_report'
        
    def __str__(self):
            return f"{self.teacher} - {self.month}"  # batch 6: was a number (Django needs text)


# ////////////////////////////////////////////////////////////////////
# Batch 4: leave balance per academic year (written by the teacher year rollover)

class TeacherLeaveBalance(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True)
    teacher = models.ForeignKey(teacherProfile, on_delete=models.CASCADE, related_name='leave_balances')
    academic_year = models.CharField(max_length=20)
    opening_sick_leave = models.PositiveIntegerField(default=0)
    opening_casual_leave = models.PositiveIntegerField(default=0)
    opening_paid_leave = models.PositiveIntegerField(default=0)
    closing_sick_leave = models.PositiveIntegerField(null=True, blank=True)   # filled when the year is closed
    closing_casual_leave = models.PositiveIntegerField(null=True, blank=True)
    closing_paid_leave = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'teacher_leave_balance'
        unique_together = ('teacher', 'academic_year')
        ordering = ['-academic_year']

    def __str__(self):
        return f"{self.teacher} - {self.academic_year}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

