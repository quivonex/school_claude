from school_attendance.fields import EncryptedCharField  # batch 7: Aadhaar encrypted at rest
from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models

# Create your models here.
from django.db import models
from django.core.validators import RegexValidator, EmailValidator

from school_profile.models import schoolDetails

class Admission(models.Model):
    # Student Details
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    first_name = models.CharField(max_length=100, blank=False, default="")
    middle_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=False, default="")
    date_of_birth = models.DateField(blank=False)
    gender = models.CharField(max_length=10, choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')], default="")
    blood_group = models.CharField(max_length=5, blank=True, default="")
    religion = models.CharField(max_length=50, blank=True, default="")
    caste = models.CharField(max_length=50, blank=True, default="")
    category = models.CharField(max_length=50, blank=True, default="")
    aadhar_card_number = EncryptedCharField(  # batch 7: encrypted (deterministic, so unique still works)
        max_length=128, plain_max_length=12, unique=True, blank=False, default="",
        validators=[RegexValidator(regex=r'^\d{12}$', message='Aadhar number must be exactly 12 digits.')]
    )
    birth_certificate = models.FileField(upload_to='admission/birth_certificates/', blank=True, null=True)
    student_photo = models.ImageField(upload_to='admission/student_photos/', blank=True, null=True)
    
    # Parent & Guardian Details
    parent_full_name = models.CharField(max_length=255, blank=False, default="")
    birth_place = models.CharField(max_length=255, blank=False, default="")
    guardian_full_name = models.CharField(max_length=255, blank=True, default="")
    parent_mobile = models.CharField(
        max_length=10, blank=False, default="",
        validators=[RegexValidator(regex=r'^\d{10}$', message='Mobile number must be exactly 10 digits.')]
    )
    guardian_mobile = models.CharField(
        max_length=10, blank=True, default="",
        validators=[RegexValidator(regex=r'^\d{10}$', message='Mobile number must be exactly 10 digits.')]
    )
    parent_occupation = models.CharField(max_length=100, blank=True, default="")
    guardian_occupation = models.CharField(max_length=100, blank=True, default="")
    parent_education = models.CharField(max_length=100, blank=True, default="")
    guardian_education = models.CharField(max_length=100, blank=True, default="")
    mother_full_name = models.CharField(max_length=255, blank=False, default="")
    mother_occupation = models.CharField(max_length=100, blank=True, default="")
    annual_income = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    guardian_relation = models.CharField(max_length=100, blank=True, default="")
    parent_address = models.TextField(blank=False, default="")
    guardian_address = models.TextField(blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    pin_code = models.CharField(
        max_length=6, blank=False, default="",
        validators=[RegexValidator(regex=r'^\d{6}$', message='Pin code must be exactly 6 digits.')]
    )
    
    # Previous School Details
    previous_school_name = models.CharField(max_length=255, blank=True, default="")
    last_class_attended = models.CharField(max_length=50, blank=True, default="")
    Grade_of_last_class = models.CharField(max_length=2, blank=True, null= True)
    percentage_of_last_class = models.FloatField(max_length=10, blank=True, null= True)
    medium_of_instruction = models.CharField(max_length=50, blank=True, default="")
    transfer_certificate = models.FileField(upload_to='admission/transfer_certificates/', blank=True, null=True)
    
    
    # Admission Details
    # Previous School Details
    SCHOOL_TYPE_CHOICES = [
        ('Private', 'Private'),
        ('Public', 'Public'),
        ('Government', 'Government'),
        ('Other', 'Other')
    ]
    previous_school_type = models.CharField(
        max_length=20, choices=SCHOOL_TYPE_CHOICES, default="Other", blank=True
    )
    marksheet = models.FileField(upload_to='admission/marksheets/', blank=True, null=True)
    class_for_admission = models.CharField(max_length=50, blank=False, default="")
    academic_year = models.CharField(max_length=10, blank=False, default="")
    admission_type = models.CharField(
        max_length=50, choices=[('General Admission', 'General Admission'), ('RTE', 'RTE'), ('Minority', 'Minority'), ('Management Quota', 'Management Quota')], default=""
    )
    rte_eligibility = models.BooleanField(default=False)
    rte_document = models.FileField(upload_to='admission/rte_documents/', blank=True, null=True)
    rte_number = models.CharField(max_length=20, blank=False,null= True)
    disability = models.CharField(max_length=3, choices=[('Yes', 'Yes'), ('No', 'No')], default="No")
    type_of_disability = models.CharField(max_length=255, blank=True, default="")
    medical_certificate = models.FileField(upload_to='admission/medical_certificates/', blank=True, null=True)
   # sports_cultural_activities = models.TextField(blank=True, default="")
    
    # Documents
    student_aadhar = models.FileField(upload_to='admission/student_aadhar/', blank=True, null=True)
    parent_aadhar = models.FileField(upload_to='admission/parent_aadhar/', blank=True, null=True)
    caste_certificate = models.FileField(upload_to='admission/caste_certificates/', blank=True, null=True)
    income_certificate = models.FileField(upload_to='admission/income_certificates/', blank=True, null=True)
    ration_card = models.FileField(upload_to='admission/ration_cards/', blank=True, null=True)
    parent_signature = models.FileField(upload_to='admission/parent_signatures/', blank=True, null=True)
    
    # Additional Information
    date_of_application = models.DateField(auto_now_add=True)
    parent_email = models.EmailField(validators=[EmailValidator()], blank=False, default="")
    nationality = models.CharField(max_length=50, blank=True, default="")
    mother_tongue = models.CharField(max_length=50, blank=True, default="")
    ex_army_person_in_family = models.CharField(max_length=3, choices=[('Yes', 'Yes'), ('No', 'No')], default="No")
    ex_army_person_name = models.CharField(max_length=255, blank=True, default="")
    ex_army_person_relation = models.CharField(max_length=100, blank=True, default="")
    
    class Meta:
        db_table = 'student_admission_form'
        verbose_name = 'Student Admission Form'
        verbose_name_plural = 'Student Admission Forms'
    
    def __str__(self):
        return f"Admission Form - {self.first_name} {self.last_name}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

    
