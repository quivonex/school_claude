from school_attendance.fields import EncryptedCharField  # batch 7: Aadhaar encrypted at rest
from accounts.models import ProfileManager, ScopedProfileManager
from django.db import models
from django.conf import settings
from django.core.validators import RegexValidator
from school_profile.models import schoolDetails

# Create your models here.
class SchoolStaffProfile(models.Model):
    ROLE_CHOICES = [
        ('Clerk', 'Clerk'),
        ('Librarian', 'Librarian'),
        ('Lab Assistant', 'Lab Assistant'),
        ('Admin Staff', 'Admin Staff'),
        ('Security', 'Security'),
        ('Peon', 'Peon'),
        ('Other', 'Other'),
    ]

    EMPLOYMENT_TYPE_CHOICES = [('Full-Time', 'Full-Time'), ('Part-Time', 'Part-Time'), ('Contract', 'Contract')]

    id = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=50, blank=False, default="")
    middle_name = models.CharField(max_length=50, blank=False, default="")
    last_name = models.CharField(max_length=50, blank=False, default="")

    role = models.CharField(max_length=50, choices=ROLE_CHOICES, blank=False, default="Other")
    designation = models.CharField(max_length=100, blank=False, default="")

    school = models.ForeignKey(
        schoolDetails,
        on_delete=models.CASCADE,
        related_name='staff_members',
        null=True,
        blank=True
    )

    staff_photo = models.ImageField(upload_to='school_attendance/staff_profile/photo', blank=True, null=True)
    date_of_birth = models.DateField(blank=False, null=False)

    gender = models.CharField(
        max_length=10,
        choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')],
        default="Male"
    )

    nationality = models.CharField(max_length=100, blank=False, default="")
    religion = models.CharField(max_length=100, blank=False, default="")
    blood_group = models.CharField(max_length=5, blank=False, default="")

    mobile_number = models.CharField(
        max_length=10,
        validators=[RegexValidator(regex=r'^\d{10}$', message='Mobile number must be exactly 10 digits.')],
        blank=False,
        default=""
    )

    alternate_contact_number = models.CharField(
        max_length=10,
        validators=[RegexValidator(regex=r'^\d{10}$', message='Alternate contact number must be exactly 10 digits.')],
        blank=True,
        default=""
    )

    permanent_address = models.TextField(blank=False, default="")
    current_address = models.TextField(blank=False, default="")

    highest_qualification = models.CharField(max_length=255, blank=False, default="")
    specialization = models.CharField(max_length=255, blank=True, null=True, default="")
    university_name = models.CharField(max_length=255, blank=True, null=True, default="")
    passing_year = models.PositiveIntegerField(blank=True, null=True, default=0)

    total_experience = models.PositiveIntegerField(blank=True, null=True, default=0)
    previous_organization = models.CharField(max_length=255, blank=True, null=True, default="")
    previous_designation = models.CharField(max_length=255, blank=True, null=True, default="")
    previous_release_date = models.DateField(blank=True, null=True)

    employment_type = models.CharField(max_length=20, choices=EMPLOYMENT_TYPE_CHOICES, default="Full-Time")

    pan_card = models.FileField(upload_to='staff_documents/pan_card/', blank=True, null=True)
    aadhar_card = models.ImageField(upload_to='staff_documents/aadhar_card/', blank=True, null=True)
    degree_certificate = models.ImageField(upload_to='staff_documents/degree_certificate/', blank=True, null=True)
    character_certificate = models.ImageField(upload_to='staff_documents/character_certificate/', blank=True, null=True)

    aadhar_no = EncryptedCharField(  # batch 7: encrypted; column 128, input still 12 digits
        max_length=128, plain_max_length=12,
        validators=[RegexValidator(regex=r'^\d{12}$', message='Aadhar Card number must be exactly 12 digits.')],
        blank=True,
        default=""
    )

    medical_conditions = models.TextField(blank=True, null=True, default="")
    marital_status = models.CharField(
        max_length=20,
        choices=[('Single', 'Single'), ('Married', 'Married'), ('Divorced', 'Divorced')],
        default="Single"
    )

    pincode = models.CharField(
        max_length=6,
        validators=[RegexValidator(regex=r'^\d{6}$', message='Pincode must be exactly 6 digits.')],
        blank=True,
        default=""
    )

    caste = models.CharField(max_length=100, blank=True, default="")
    sub_caste = models.CharField(max_length=100, blank=True, default="")
    category = models.CharField(max_length=100, blank=True, default="")

    joining_date = models.DateField(blank=True, null=True)

    # Login account (username/password) lives on accounts.User.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
        related_name='staff_profile',
    )
    objects = ScopedProfileManager()  # batch 6: + scoped to the request's school
    all_objects = ProfileManager()  # batch 6: unscoped (deliberate cross-school queries)
    created_at = models.DateTimeField(auto_now=True, null=True, blank=True)
 
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    class Meta:
        db_table = 'school_staff_profile'
        verbose_name = 'School Staff Profile'
        verbose_name_plural = 'School Staff Profiles'

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.role}"

    @property
    def username(self):
        """Login username now lives on accounts.User (read-only here)."""
        return self.user.username if self.user_id else None

# //////////