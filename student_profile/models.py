from school_attendance.fields import EncryptedCharField  # batch 7: Aadhaar encrypted at rest
from school_attendance.utils import SchoolScopedManager  # batch 6
from accounts.models import ProfileManager, ScopedProfileManager
from django.db import models
from django.conf import settings
from django.core.validators import RegexValidator, EmailValidator
from school_classroom.models import Classroom
from student_addmission.models import Admission
from school_profile.models import schoolDetails
from school_profile.models import schoolDetails,AdminProfile
from bus.models import Bus

class StudentProfile(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.SET_NULL, null=True, blank=True, related_name="students")
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="students")
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="students_bus",null=True, blank=True)
    ROLE_CHOICES = [
        ('Student', 'Student')
    ]
    admission_form = models.OneToOneField(
        Admission, on_delete=models.CASCADE, blank=True,null=True ,related_name="student_profile"
    )
    first_name = models.CharField(max_length=100, blank=False, default="")
    middle_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=False, default="")
    date_of_birth = models.DateField( blank=True,null=True)
    gender = models.CharField(
        max_length=10,
        choices=[("Male", "Male"), ("Female", "Female"), ("Other", "Other")],
        default=""
        ,
    )
    birth_place = models.CharField(max_length=100, blank=True, default="")
    blood_group = models.CharField(max_length=5, blank=True, default="")
    religion = models.CharField(max_length=50, blank=True, default="")
    caste = models.CharField(max_length=50, blank=True, default="")
    category = models.CharField(max_length=50, blank=True, default="")
    aadhar_card_number = EncryptedCharField(  # batch 7: encrypted; column 128, input still 12 digits
        max_length=128, plain_max_length=12,
        db_index=True,  # batch 6: unique per SCHOOL (checked in the serializer), was unique nationwide
        blank=False,
        default="",
        validators=[
            RegexValidator(regex=r"^\d{12}$", message="Aadhar number must be exactly 12 digits.")
        ],
    )
    birth_certificate = models.FileField(
        upload_to="admission/birth_certificates/", blank=True, null=True
    )
    student_photo = models.ImageField(
        upload_to="admission/student_photos/", blank=True, null=True
    )
    parent_full_name = models.CharField(max_length=255, blank=False, default="")
    parent_aadhar = EncryptedCharField(max_length=512, plain_max_length=255, blank=True, null=True)  # batch 7
    guardian_full_name = models.CharField(max_length=255, blank=True,null=True , default="")
    parent_mobile = models.CharField(
        max_length=10,
        blank=False,
        default="",
        validators=[
            RegexValidator(regex=r"^\d{10}$", message="Mobile number must be exactly 10 digits.")
        ],
    )
    guardian_mobile = models.CharField(
        max_length=10,
        blank=True,
        null=True ,
        default="",
        validators=[
            RegexValidator(regex=r"^\d{10}$", message="Mobile number must be exactly 10 digits.")
        ],
    )
    rte_number = models.CharField(max_length=100,blank=True, null=True, default="")
    parent_occupation = models.CharField(max_length=100, blank=True, default="")
    guardian_occupation = models.CharField(max_length=100, blank=True,null=True,default="")
    parent_education = models.CharField(max_length=100, blank=True, null=True, default="")
    guardian_education = models.CharField(max_length=100, blank=True,null=True , default="")
    mother_full_name = models.CharField(max_length=255, blank=False, default="")
    mother_occupation = models.CharField(max_length=100, blank=True, default="")
    annual_income = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    guardian_relation = models.CharField(max_length=100, blank=True, null=True,default="")
    parent_address = models.TextField(blank=False, default="")
    guardian_address = models.TextField(blank=True,null=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    pin_code = models.CharField(
        max_length=6,
        blank=False,
        default="",
        validators=[
            RegexValidator(regex=r"^\d{6}$", message="Pin code must be exactly 6 digits.")
        ],
    )
    saral_id = models.CharField(
        max_length=13,
        blank=True,
        default="",
        validators=[
            RegexValidator(regex=r"^\d{13}$", message="Saral ID must be exactly 13 digits.")
        ],
    )
    disability = models.CharField(
        max_length=3, choices=[("Yes", "Yes"), ("No", "No")], default="No"
    )
    type_of_disability = models.CharField(max_length=255, blank=True,  null=True ,default="")
    medical_certificate = models.FileField(
        upload_to="admission/medical_certificates/", blank=True, null=True
    )
    sports_cultural_activities = models.TextField(blank=True, default="")
    parent_email = models.EmailField(validators=[EmailValidator()], blank=False, default="")
    nationality = models.CharField(max_length=50, blank=True, default="")
    mother_tongue = models.CharField(max_length=50, blank=True, default="")
    division = models.CharField(max_length=50, blank=False, default="")
    standard = models.CharField(max_length=50, blank=False, default="")
    qr_code = models.ImageField(upload_to="Student_Profile_QR/", blank=True, null=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, blank=False, default="Student")
    # Login account (username/password) lives on accounts.User.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
        related_name='student_profile',
    )
    objects = ScopedProfileManager()  # batch 6: + scoped to the request's school
    all_objects = ProfileManager()  # batch 6: unscoped (deliberate cross-school queries)
    roll_number = models.CharField(max_length=10, blank=False, default="")


    academic_year = models.CharField(max_length=20, blank=True, default="")
    admission_date = models.DateField(blank=True, null=True)
    last_school_name = models.CharField(max_length=255, blank=True, default="")
    last_standard = models.CharField(max_length=50, blank=True, default="")
    u_dise = models.CharField(max_length=50, blank=True, default="")
    student_id_no = models.CharField(max_length=50, blank=True, default="")
    u_id_no = models.CharField(max_length=50, blank=True, default="")
    study_status = models.CharField(max_length=100, blank=True, default="")  # STUDY
    behaviour = models.TextField(blank=True, default="")
    school_left_date = models.DateField(blank=True, null=True)  # sch_left_day
    reason_left_school = models.TextField(blank=True, default="")
    tc_issue_date = models.DateField(blank=True, null=True)  # date_of_TC_issue
    register_no = models.CharField(max_length=50, db_index=True, blank=True,null=True)  # batch 6: unique per school
    appar_id=models.CharField(max_length=50, unique=True, blank=True,null=True)
    PEN_no=models.CharField(max_length=50, unique=True, blank=True,null=True)
    
    created_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, related_name='student_created_by', null=True, blank=True)  # batch 6: was default=1
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='student_updated_by')
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
       
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.standard} - {self.division})"

    @property
    def username(self):
        """Login username now lives on accounts.User (read-only here)."""
        return self.user.username if self.user_id else None

    def generate_roll_number(self, roll_number_type):
        """
        Generate roll number dynamically based on the given type.
        """
        if roll_number_type == "surname":
            return self.last_name[0].upper() + str(self.id).zfill(4)
        elif roll_number_type == "mother_first_name":
            return self.mother_full_name[0].upper() + str(self.id).zfill(4)
        elif roll_number_type == "student_first_name":
            return self.first_name[0].upper() + str(self.id).zfill(4)
        return str(self.id).zfill(4)

    class Meta:
        indexes = [  # batch 6
            models.Index(fields=["school", "standard", "division"]),
            models.Index(fields=["classroom", "roll_number"]),
        ]
    


    # //////////////////////////////////////////////////////////////////////////////


from django.db import models


# ///////////////////////////////////////////////////////////////////////////////////
class BonafideEntry(models.Model):
    school=models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    reason = models.TextField()
    date_taken = models.DateField()

    def __str__(self):
        return f"{self.student_name} - {self.date_taken}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

# /////////////////////////////////////////////////////////////////////////////////

class FormerStudentBonafide(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE)
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, null=True)
    last_name = models.CharField(max_length=100)
    register_number = models.CharField(max_length=50, null=True, blank=True)
    date_of_birth = models.DateField()
    last_standard = models.CharField(max_length=20)
    division=models.CharField(max_length=20,null=True)
    academic_year = models.CharField(max_length=20)  # Example: "2022-2023"
    reason = models.TextField()
    cast = models.CharField(max_length=20,null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

    class Meta:
            db_table = 'former_details'
            verbose_name = 'former_details'
            verbose_name_plural = 'former_details'

    def __str__(self):
            return f"{self.first_name} {self.last_name}"




# ///////////////////////////////////////////////////////////////////////////

from django.db import models
from django.utils import timezone

class FoodLog(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="foodlogs")
    students = models.ManyToManyField(StudentProfile, related_name='food_logs')  # Changed here
    date = models.DateField(default=timezone.now)

    def __str__(self):
        return f"{self.school.school_name} - {self.date}"  # Updated to reflect no single student

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# ///////////////////////////////////////////////////////////////////////////
# Batch 4: one row per student per academic year (class history / promotion)

class StudentEnrollment(models.Model):
    """
    A student's class for one academic year (batch 4 class history, extended in batch 8).

    Batch 8 statuses: ENROLLED, PROMOTED, REPEATED, TRANSFERRED, LEFT, COMPLETED.
    STUDYING (= ENROLLED) and DETAINED (= REPEATED) are the batch 4 values; they stay valid
    because the existing promote API and the apps already use them.
    """

    class Status(models.TextChoices):
        STUDYING = 'STUDYING', 'Studying'
        PROMOTED = 'PROMOTED', 'Promoted'
        DETAINED = 'DETAINED', 'Detained'
        LEFT = 'LEFT', 'Left'
        ENROLLED = 'ENROLLED', 'Enrolled'
        REPEATED = 'REPEATED', 'Repeated'
        TRANSFERRED = 'TRANSFERRED', 'Transferred'
        COMPLETED = 'COMPLETED', 'Completed'

    # Still studying in that year (no year-end decision yet)
    ACTIVE_STATUSES = ('ENROLLED', 'STUDYING')

    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='enrollments')
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='enrollments')
    academic_year = models.CharField(max_length=20)
    # Batch 8: the marksheet.AcademicYear row (kept in step with `academic_year` by a pre_save hook)
    academic_year_ref = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='enrollments')
    classroom = models.ForeignKey(Classroom, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='enrollments')
    standard = models.CharField(max_length=50, blank=True, default='')
    division = models.CharField(max_length=50, blank=True, default='')
    roll_number = models.CharField(max_length=10, blank=True, default='')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.STUDYING)
    enrollment_date = models.DateField(null=True, blank=True)  # batch 8
    previous_enrollment = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='next_enrollments')  # batch 8
    remarks = models.TextField(blank=True, default='')
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='student_enrollment_changes')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='student_enrollments_created')  # batch 8
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='student_enrollments_updated')  # batch 8
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)  # batch 8
    flag = models.BooleanField(default=True)  # batch 8

    class Meta:
        db_table = 'student_enrollment'
        unique_together = ('student', 'academic_year')
        ordering = ['-academic_year']
        indexes = [  # batch 8
            models.Index(fields=['school', 'academic_year', 'status'], name='enrol_school_year_status_idx'),
            models.Index(fields=['classroom', 'roll_number'], name='enrol_classroom_roll_idx'),
        ]

    def __str__(self):
        return f"{self.student} - {self.academic_year} - {self.status}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class StudentPromotionHistory(models.Model):
    """
    Batch 8: one year-end decision per student and academic year (promote, repeat,
    transfer out, complete, leave). Rows are never changed or deleted; the unique
    (student, from_academic_year) pair makes a promotion idempotent and stops two
    concurrent requests from deciding the same year twice.
    """

    class PromotionType(models.TextChoices):
        PROMOTE = 'PROMOTE', 'Promote'
        REPEAT = 'REPEAT', 'Repeat'
        TRANSFER = 'TRANSFER', 'Transfer'
        COMPLETE = 'COMPLETE', 'Complete'
        LEAVE = 'LEAVE', 'Leave'

    class DecisionBasis(models.TextChoices):
        RESULTS_VERIFIED = 'RESULTS_VERIFIED', 'Results verified'
        AUTHORIZED_DECISION = 'AUTHORIZED_DECISION', 'Authorized decision'

    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='promotion_history')
    student = models.ForeignKey(StudentProfile, on_delete=models.PROTECT, related_name='promotion_history')
    source_enrollment = models.ForeignKey(StudentEnrollment, on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='promotions_out')
    target_enrollment = models.ForeignKey(StudentEnrollment, on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='promotions_in')
    from_academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT,
                                           related_name='promotions_from')
    to_academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, null=True, blank=True,
                                         related_name='promotions_to')
    from_classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, null=True, blank=True,
                                       related_name='promotions_from')
    to_classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, null=True, blank=True,
                                     related_name='promotions_to')
    promotion_type = models.CharField(max_length=10, choices=PromotionType.choices)
    decision_basis = models.CharField(max_length=20, choices=DecisionBasis.choices,
                                      default=DecisionBasis.AUTHORIZED_DECISION)
    promotion_date = models.DateField()
    remarks = models.TextField(blank=True, default='')
    promoted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='student_promotions')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        db_table = 'student_promotion_history'
        ordering = ['-created_at', '-id']
        constraints = [
            models.UniqueConstraint(fields=['student', 'from_academic_year'], name='uniq_promotion_student_from_year'),
        ]
        indexes = [
            models.Index(fields=['school', 'from_academic_year', 'promotion_type'], name='promo_school_year_type_idx'),
        ]

    def __str__(self):
        return f'{self.student_id} {self.promotion_type} {self.from_academic_year_id}->{self.to_academic_year_id}'

