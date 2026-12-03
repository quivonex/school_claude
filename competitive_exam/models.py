"""
Batch 9: competitive examinations (NMMS, Olympiad, Navodaya, scholarship ...).

Every school-owned model has `objects` (scoped to the request's school) and `all_objects`
(unscoped). Models with `_year_path` are read-only while their academic year is CLOSED /
ARCHIVED (school_attendance/closed_year.py).
"""
from django.conf import settings
from django.db import models

from school_attendance.utils import SchoolScopedManager

EXAM_CATEGORIES = [('SCHOLARSHIP', 'Scholarship'), ('OLYMPIAD', 'Olympiad'), ('ENTRANCE', 'Entrance'), ('TALENT_SEARCH', 'Talent search'), ('ART', 'Art'), ('GENERAL_KNOWLEDGE', 'General knowledge'), ('OTHER', 'Other')]
LEVELS = [('SCHOOL', 'School'), ('TALUKA', 'Taluka'), ('DISTRICT', 'District'), ('DIVISION', 'Division'), ('STATE', 'State'), ('NATIONAL', 'National'), ('INTERNATIONAL', 'International')]
EXAM_MODES = [('ONLINE', 'Online'), ('OFFLINE', 'Offline'), ('HYBRID', 'Hybrid')]
EXAM_STATUSES = [('DRAFT', 'Draft'), ('REGISTRATION_OPEN', 'Registration open'), ('REGISTRATION_CLOSED', 'Registration closed'), ('SCHEDULED', 'Scheduled'), ('COMPLETED', 'Completed'), ('RESULT_PUBLISHED', 'Result published'), ('CANCELLED', 'Cancelled')]
PAYMENT_STATUSES = [('NOT_REQUIRED', 'Not required'), ('PENDING', 'Pending'), ('PAID', 'Paid'), ('WAIVED', 'Waived')]
REGISTRATION_STATUSES = [('PENDING', 'Pending'), ('REGISTERED', 'Registered'), ('APPROVED', 'Approved'), ('REJECTED', 'Rejected'), ('CANCELLED', 'Cancelled'), ('APPEARED', 'Appeared'), ('ABSENT', 'Absent')]
RESULT_STATUSES = [('DRAFT', 'Draft'), ('VERIFIED', 'Verified'), ('PUBLISHED', 'Published'), ('CORRECTED', 'Corrected'), ('WITHHELD', 'Withheld')]
QUALIFICATION_STATUSES = [('QUALIFIED', 'Qualified'), ('NOT_QUALIFIED', 'Not qualified'), ('ABSENT', 'Absent'), ('PENDING', 'Pending')]
RESULT_SOURCES = [('COMPUTED', 'Computed'), ('EXTERNAL', 'External'), ('IMPORTED', 'Imported')]
ACHIEVEMENT_TYPES = [('PARTICIPATION', 'Participation'), ('QUALIFICATION', 'Qualification'), ('MERIT', 'Merit'), ('SCHOLARSHIP', 'Scholarship'), ('AWARD', 'Award')]


class CompetitiveExamMaster(models.Model):
    """A kind of competitive examination (NMMS, Olympiad, ...). Each school adds its own."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    exam_name = models.CharField(max_length=200)
    exam_code = models.CharField(max_length=50)
    exam_category = models.CharField(max_length=30, choices=EXAM_CATEGORIES, default='OTHER')
    organizing_authority = models.CharField(max_length=255, blank=True, default='')
    description = models.TextField(blank=True, default='')
    eligibility_details = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['exam_name', 'id']
        indexes = [
            models.Index(fields=['school', 'is_active'], name='cexm_school_active_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['school', 'exam_code'], name='uniq_cexam_master_code'),
        ]

    def __str__(self):
        return f'{self.exam_name} ({self.exam_code})'


class CompetitiveExam(models.Model):
    """One sitting of a competitive examination in one academic year."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    exam_master = models.ForeignKey('competitive_exam.CompetitiveExamMaster', on_delete=models.PROTECT, related_name='+')
    exam_title = models.CharField(max_length=255)
    exam_level = models.CharField(max_length=20, choices=LEVELS, default='SCHOOL')
    exam_date = models.DateField(null=True, blank=True)
    registration_start_date = models.DateField(null=True, blank=True)
    registration_end_date = models.DateField(null=True, blank=True)
    result_date = models.DateField(null=True, blank=True)
    exam_center = models.CharField(max_length=255, blank=True, default='')
    is_external_center = models.BooleanField(default=False)
    examination_mode = models.CharField(max_length=10, choices=EXAM_MODES, default='OFFLINE')
    eligible_standards = models.JSONField(default=list, blank=True)
    total_marks = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    qualifying_marks = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    exam_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    grading_rules = models.JSONField(default=list, blank=True)
    instructions = models.TextField(blank=True, default='')
    status = models.CharField(max_length=25, choices=EXAM_STATUSES, default='DRAFT')
    coordinator = models.ForeignKey('school_class_teacher.teacherProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-exam_date', '-id']
        indexes = [
            models.Index(fields=['school', 'academic_year', 'status'], name='cexam_school_year_status_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['school', 'academic_year', 'exam_master', 'exam_title'], name='uniq_cexam_year_title'),
        ]

    def __str__(self):
        return self.exam_title


class CompetitiveExamPaper(models.Model):
    """A paper (subject) of a competitive examination."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    competitive_exam = models.ForeignKey('competitive_exam.CompetitiveExam', on_delete=models.PROTECT, related_name='papers')
    paper_name = models.CharField(max_length=200)
    subject_name = models.CharField(max_length=200, blank=True, default='')
    paper_date = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    total_marks = models.DecimalField(max_digits=8, decimal_places=2)
    qualifying_marks = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    negative_marking = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    instructions = models.TextField(blank=True, default='')
    sequence = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'competitive_exam__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['sequence', 'id']
        constraints = [
            models.UniqueConstraint(fields=['competitive_exam', 'paper_name'], name='uniq_cexam_paper_name'),
        ]


class CompetitiveExamRegistration(models.Model):
    """A student's registration for a competitive examination (snapshots kept)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    competitive_exam = models.ForeignKey('competitive_exam.CompetitiveExam', on_delete=models.PROTECT, related_name='registrations')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    student_enrollment = models.ForeignKey('student_profile.StudentEnrollment', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    registration_number = models.CharField(max_length=50)
    registration_date = models.DateField()
    roll_number = models.CharField(max_length=30, blank=True, default='')
    seat_number = models.CharField(max_length=30, blank=True, default='')
    standard_snapshot = models.CharField(max_length=50, blank=True, default='')
    division_snapshot = models.CharField(max_length=50, blank=True, default='')
    student_name_snapshot = models.CharField(max_length=255, blank=True, default='')
    fee_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=15, choices=PAYMENT_STATUSES, default='NOT_REQUIRED')
    payment_reference = models.CharField(max_length=100, blank=True, default='')
    payment_date = models.DateField(null=True, blank=True)
    payment_recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    registration_status = models.CharField(max_length=15, choices=REGISTRATION_STATUSES, default='PENDING')
    hall_ticket_number = models.CharField(max_length=60, blank=True, default='')
    hall_ticket_generated_at = models.DateTimeField(null=True, blank=True)
    hall_ticket_file = models.FileField(upload_to='competitive_exam/hall_tickets/', null=True, blank=True, max_length=255)
    remarks = models.TextField(blank=True, default='')
    registered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['competitive_exam', 'registration_number']
        indexes = [
            models.Index(fields=['school', 'academic_year', 'registration_status'], name='cexreg_school_year_status_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['competitive_exam', 'student'], name='uniq_cexam_reg_student'),
            models.UniqueConstraint(fields=['competitive_exam', 'registration_number'], name='uniq_cexam_reg_number'),
        ]


class CompetitiveExamPaperResult(models.Model):
    """Marks of one registration in one paper."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    registration = models.ForeignKey('competitive_exam.CompetitiveExamRegistration', on_delete=models.PROTECT, related_name='paper_results')
    paper = models.ForeignKey('competitive_exam.CompetitiveExamPaper', on_delete=models.PROTECT, related_name='+')
    marks_obtained = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    is_absent = models.BooleanField(default=False)
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'registration__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['registration', 'paper']
        constraints = [
            models.UniqueConstraint(fields=['registration', 'paper'], name='uniq_cexam_paper_result'),
        ]


class CompetitiveExamResult(models.Model):
    """Consolidated result of one registration (totals, ranks, qualification)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    competitive_exam = models.ForeignKey('competitive_exam.CompetitiveExam', on_delete=models.PROTECT, related_name='results')
    registration = models.OneToOneField('competitive_exam.CompetitiveExamRegistration', on_delete=models.PROTECT, related_name='result')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    total_marks = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    obtained_marks = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    percentage = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    grade = models.CharField(max_length=10, blank=True, default='')
    school_rank = models.PositiveIntegerField(null=True, blank=True)
    taluka_rank = models.PositiveIntegerField(null=True, blank=True)
    district_rank = models.PositiveIntegerField(null=True, blank=True)
    division_rank = models.PositiveIntegerField(null=True, blank=True)
    state_rank = models.PositiveIntegerField(null=True, blank=True)
    national_rank = models.PositiveIntegerField(null=True, blank=True)
    external_rank_source = models.CharField(max_length=255, blank=True, default='')
    external_result_reference = models.CharField(max_length=255, blank=True, default='')
    qualification_status = models.CharField(max_length=15, choices=QUALIFICATION_STATUSES, default='PENDING')
    merit_status = models.CharField(max_length=50, blank=True, default='')
    result_status = models.CharField(max_length=12, choices=RESULT_STATUSES, default='DRAFT')
    source = models.CharField(max_length=10, choices=RESULT_SOURCES, default='COMPUTED')
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    verified_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    published_at = models.DateTimeField(null=True, blank=True)
    result_document = models.FileField(upload_to='competitive_exam/results/', null=True, blank=True, max_length=255)
    remarks = models.TextField(blank=True, default='')
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['competitive_exam', 'school_rank', 'id']
        indexes = [
            models.Index(fields=['competitive_exam', 'result_status'], name='cexres_exam_status_idx'),
        ]


class CompetitiveExamResultRevision(models.Model):
    """The previous version of a corrected (published) result. Never changed."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    result = models.ForeignKey('competitive_exam.CompetitiveExamResult', on_delete=models.PROTECT, related_name='revisions')
    version = models.PositiveIntegerField(default=1)
    previous_snapshot = models.JSONField(default=dict, blank=True)
    changed_fields = models.JSONField(default=list, blank=True)
    reason = models.TextField(blank=True, default='')
    corrected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    _year_path = 'result__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-created_at', '-id']


class CompetitiveExamAchievement(models.Model):
    """Certificate / scholarship / merit award of a student."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    competitive_exam = models.ForeignKey('competitive_exam.CompetitiveExam', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    result = models.ForeignKey('competitive_exam.CompetitiveExamResult', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    achievement_type = models.CharField(max_length=15, choices=ACHIEVEMENT_TYPES, default='PARTICIPATION')
    award_name = models.CharField(max_length=255)
    award_level = models.CharField(max_length=20, choices=LEVELS, default='SCHOOL')
    rank = models.PositiveIntegerField(null=True, blank=True)
    scholarship_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    certificate_number = models.CharField(max_length=100, blank=True, default='')
    certificate_file = models.FileField(upload_to='competitive_exam/certificates/', null=True, blank=True, max_length=255)
    achievement_date = models.DateField()
    remarks = models.TextField(blank=True, default='')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-achievement_date', '-id']
        indexes = [
            models.Index(fields=['school', 'academic_year', 'achievement_type'], name='cexach_school_year_type_idx'),
        ]
