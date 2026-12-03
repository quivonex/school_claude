"""
Batch 9: finalized (historical) academic results, grading, imports and marksheet documents.

Every school-owned model has `objects` (scoped to the request's school) and `all_objects`
(unscoped). Models with `_year_path` are read-only while their academic year is CLOSED /
ARCHIVED (school_attendance/closed_year.py).
"""
from django.conf import settings
from django.db import models

from school_attendance.utils import SchoolScopedManager

FINAL_RESULT_TYPES = [('EXAM', 'Exam'), ('ANNUAL', 'Annual'), ('SUPPLEMENTARY', 'Supplementary')]
FINAL_RESULT_STATUSES = [('PASS', 'Pass'), ('FAIL', 'Fail'), ('ABSENT', 'Absent'), ('WITHHELD', 'Withheld'), ('PENDING', 'Pending')]
PUBLICATION_STATUSES = [('DRAFT', 'Draft'), ('VERIFIED', 'Verified'), ('PUBLISHED', 'Published'), ('CORRECTED', 'Corrected'), ('WITHHELD', 'Withheld')]
SUBJECT_RESULT_STATUSES = [('PASS', 'Pass'), ('FAIL', 'Fail'), ('ABSENT', 'Absent'), ('EXEMPT', 'Exempt'), ('PENDING', 'Pending')]
FINAL_RESULT_SOURCES = [('COMPUTED', 'Computed'), ('IMPORTED', 'Imported')]
IMPORT_TYPES = [('ACADEMIC_RESULTS', 'Academic results'), ('COMPETITIVE_RESULTS', 'Competitive results'), ('SPORTS_WINNERS', 'Sports winners'), ('ENROLLMENT_HISTORY', 'Enrollment history')]
IMPORT_STATUSES = [('UPLOADED', 'Uploaded'), ('VALIDATED', 'Validated'), ('PROCESSING', 'Processing'), ('COMPLETED', 'Completed'), ('PARTIALLY_COMPLETED', 'Partially completed'), ('FAILED', 'Failed')]
DOCUMENT_TYPES = [('UPLOADED', 'Uploaded'), ('GENERATED', 'Generated')]


class GradingScheme(models.Model):
    """Configurable grading: rules = [{"min_percentage": 75, "grade": "A"}, ...]; passing per subject."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    name = models.CharField(max_length=100)
    passing_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=35)
    rules = models.JSONField(default=list, blank=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['name', 'id']
        constraints = [
            models.UniqueConstraint(fields=['school', 'name'], name='uniq_grading_scheme_name'),
        ]


class HistoricalImportJob(models.Model):
    """One uploaded historical import file: validated first, imported only on confirmation."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    import_type = models.CharField(max_length=25, choices=IMPORT_TYPES)
    source_file = models.FileField(upload_to='imports/historical/', null=True, blank=True, max_length=255)
    original_filename = models.CharField(max_length=255, blank=True, default='')
    file_hash = models.CharField(max_length=64, blank=True, default='')
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    invalid_rows = models.PositiveIntegerField(default=0)
    imported_rows = models.PositiveIntegerField(default=0)
    skipped_rows = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=22, choices=IMPORT_STATUSES, default='UPLOADED')
    errors = models.JSONField(default=list, blank=True)
    preview = models.JSONField(default=list, blank=True)
    result_summary = models.JSONField(default=dict, blank=True)
    allow_closed_year = models.BooleanField(default=False)
    override_reason = models.TextField(blank=True, default='')
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['school', 'import_type', 'file_hash'], name='himport_school_hash_idx'),
        ]


class FinalAcademicResult(models.Model):
    """Finalized result of one student for one examination / annual / supplementary result. Class, roll number, name and subject names are snapshots: promotion never changes them."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    student_enrollment = models.ForeignKey('student_profile.StudentEnrollment', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    examination = models.ForeignKey('marksheet.ExamMaster', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    classroom = models.ForeignKey('school_classroom.Classroom', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    grading_scheme = models.ForeignKey('marksheet.GradingScheme', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    result_type = models.CharField(max_length=15, choices=FINAL_RESULT_TYPES, default='EXAM')
    result_key = models.CharField(max_length=40, blank=True, default='')
    standard_snapshot = models.CharField(max_length=50, blank=True, default='')
    division_snapshot = models.CharField(max_length=50, blank=True, default='')
    roll_number_snapshot = models.CharField(max_length=20, blank=True, default='')
    student_name_snapshot = models.CharField(max_length=255, blank=True, default='')
    admission_number_snapshot = models.CharField(max_length=50, blank=True, default='')
    total_marks = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    obtained_marks = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    percentage = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    grade = models.CharField(max_length=10, blank=True, default='')
    result_status = models.CharField(max_length=10, choices=FINAL_RESULT_STATUSES, default='PENDING')
    rank = models.PositiveIntegerField(null=True, blank=True)
    publication_status = models.CharField(max_length=12, choices=PUBLICATION_STATUSES, default='DRAFT')
    source = models.CharField(max_length=10, choices=FINAL_RESULT_SOURCES, default='COMPUTED')
    import_job = models.ForeignKey('marksheet.HistoricalImportJob', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    version = models.PositiveIntegerField(default=1)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    verified_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    published_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _year_path = 'academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['academic_year', 'standard_snapshot', 'division_snapshot', 'rank', 'id']
        indexes = [
            models.Index(fields=['school', 'academic_year', 'publication_status'], name='fres_school_year_pub_idx'),
            models.Index(fields=['academic_year', 'standard_snapshot', 'division_snapshot'], name='fres_year_std_div_idx'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['student', 'academic_year', 'result_key'], name='uniq_final_result_key'),
        ]

    def save(self, *args, **kwargs):
        # one row per student + year + result type + examination (MySQL-safe: no NULL in the key)
        self.result_key = f'{self.result_type}:{self.examination_id or 0}'
        super().save(*args, **kwargs)


class FinalAcademicResultSubject(models.Model):
    """Subject-wise marks of a finalized result."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    final_result = models.ForeignKey('marksheet.FinalAcademicResult', on_delete=models.CASCADE, related_name='subjects')
    subject = models.ForeignKey('school_homework.SubjectMaster', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    subject_name_snapshot = models.CharField(max_length=255)
    maximum_marks = models.DecimalField(max_digits=8, decimal_places=2)
    obtained_marks = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    passing_marks = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    grade = models.CharField(max_length=10, blank=True, default='')
    result_status = models.CharField(max_length=10, choices=SUBJECT_RESULT_STATUSES, default='PENDING')
    is_absent = models.BooleanField(default=False)
    remarks = models.TextField(blank=True, default='')
    sequence = models.PositiveSmallIntegerField(default=0)

    _year_path = 'final_result__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['final_result', 'sequence', 'id']
        constraints = [
            models.UniqueConstraint(fields=['final_result', 'subject_name_snapshot'], name='uniq_final_result_subject'),
        ]


class FinalAcademicResultRevision(models.Model):
    """The previous version of a corrected published result (never changed)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    final_result = models.ForeignKey('marksheet.FinalAcademicResult', on_delete=models.PROTECT, related_name='revisions')
    version = models.PositiveIntegerField(default=1)
    previous_snapshot = models.JSONField(default=dict, blank=True)
    changed_fields = models.JSONField(default=list, blank=True)
    reason = models.TextField(blank=True, default='')
    corrected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    _year_path = 'final_result__academic_year'  # closed academic years are read-only (school_attendance/closed_year.py)
    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-created_at', '-id']


class HistoricalMarksheetDocument(models.Model):
    """An uploaded or generated marksheet PDF (private storage, version history)."""

    school = models.ForeignKey('school_profile.schoolDetails', on_delete=models.CASCADE, related_name='+')
    academic_year = models.ForeignKey('marksheet.AcademicYear', on_delete=models.PROTECT, related_name='+')
    student = models.ForeignKey('student_profile.StudentProfile', on_delete=models.PROTECT, related_name='+')
    final_result = models.ForeignKey('marksheet.FinalAcademicResult', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    document_type = models.CharField(max_length=10, choices=DOCUMENT_TYPES, default='UPLOADED')
    file = models.FileField(upload_to='marksheets/historical/', null=True, blank=True, max_length=255)
    original_filename = models.CharField(max_length=255, blank=True, default='')
    content_type = models.CharField(max_length=100, blank=True, default='')
    file_size = models.PositiveIntegerField(default=0)
    version = models.PositiveIntegerField(default=1)
    is_current = models.BooleanField(default=True)
    remarks = models.TextField(blank=True, default='')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['student', 'academic_year'], name='hmdoc_student_year_idx'),
        ]
