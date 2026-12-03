from school_attendance.utils import SchoolScopedManager  # batch 6
from django.conf import settings
from django.db import models

from school_profile.models import schoolDetails

class AcademicYear(models.Model):
    """
    One school year of one school, e.g. "2026-2027".

    Batch 8 lifecycle:  DRAFT -> OPEN -> CLOSED -> ARCHIVED
    (CLOSED -> OPEN only through a super admin reopen with a reason).
    Exactly one year per school is the CURRENT one (is_current); only an OPEN year can be
    current. CLOSED / ARCHIVED years are read-only (school_attendance/closed_year.py).
    Existing rows keep their ids; they became OPEN with no dates (dates are never invented).
    """

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        OPEN = 'OPEN', 'Open'
        CLOSED = 'CLOSED', 'Closed'
        ARCHIVED = 'ARCHIVED', 'Archived'

    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    year_range = models.CharField(max_length=9)  # e.g., "2024-2025"
    is_active = models.BooleanField(default=True)
    # Batch 4: exactly one year per school is the CURRENT one (marksheet/year_set_current/)
    is_current = models.BooleanField(default=False)
    # Batch 8: dates, lifecycle and who changed it
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    description = models.CharField(max_length=255, blank=True, default='')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='academic_years_created')
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='academic_years_updated')
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='academic_years_closed')
    closed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    flag = models.BooleanField(default=True)

    class Meta:
        constraints = [  # batch 8: one row per school + year label (migration 0006 checks the data first)
            models.UniqueConstraint(fields=['school', 'year_range'], name='uniq_academic_year_school_range'),
        ]
        indexes = [  # batch 8
            models.Index(fields=['school', 'is_current'], name='acad_year_school_current_idx'),
            models.Index(fields=['school', 'status'], name='acad_year_school_status_idx'),
        ]

    def __str__(self):
        return self.year_range

    @property
    def is_locked(self):
        return self.status in (self.Status.CLOSED, self.Status.ARCHIVED)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class AcademicYearStatusChange(models.Model):
    """Batch 8: audit trail of an academic year's lifecycle (create, open, close, archive, reopen, current)."""

    class Action(models.TextChoices):
        CREATE = 'CREATE', 'Create'
        OPEN = 'OPEN', 'Open'
        CLOSE = 'CLOSE', 'Close'
        ARCHIVE = 'ARCHIVE', 'Archive'
        REOPEN = 'REOPEN', 'Reopen'
        SET_CURRENT = 'SET_CURRENT', 'Set current'

    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,
                               related_name='academic_year_changes')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='status_changes')
    action = models.CharField(max_length=12, choices=Action.choices)
    from_status = models.CharField(max_length=10, blank=True, default='')
    to_status = models.CharField(max_length=10, blank=True, default='')
    reason = models.TextField(blank=True, default='')
    summary = models.JSONField(null=True, blank=True)  # counts at closing time (no personal data)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='academic_year_changes')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SchoolScopedManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.academic_year} {self.action} {self.from_status}->{self.to_status}'


# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

# Create your models here.
class ExamMaster(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    name = models.CharField(max_length=100)  # e.g., Unit Test, Mid Term, Final Exam
    # Batch 8: PROTECT (was CASCADE) - deleting a year must never silently delete its exams and marks
    year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT,null=True, blank=True,)
    start_date = models.DateField()
    end_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)



    def __str__(self):
        return self.name

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

   
# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////


from django.db import models
from  school_homework.models import SubjectMaster
from school_classroom.models import Classroom

class ExamSubject(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    exam = models.ForeignKey(ExamMaster, on_delete=models.CASCADE)
    exam_type = models.CharField(max_length=255,null=True, blank=True,)
    # subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE)
    subjects = models.ManyToManyField(SubjectMaster)  # Changed to ManyToMany
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE,null=True, blank=True,)
    name = models.CharField(max_length=255)
    total_marks = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)


    def __str__(self):
        return f"{self.name} "

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

   
# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////


from student_profile.models import StudentProfile

class MarksEntry(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    exam_subject = models.ForeignKey(ExamSubject, on_delete=models.CASCADE)
    marks_obtained = models.IntegerField()
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE, default=1)  # ID of default subject
    is_active = models.BooleanField(default=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

    class Meta:
        indexes = [  # batch 6
            models.Index(fields=["student", "exam_subject"]),
        ]


# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

class Timetable(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    exam = models.ForeignKey(ExamMaster, on_delete=models.CASCADE)
    subject = models.ForeignKey(SubjectMaster, on_delete=models.CASCADE,null=True)  # ✅ This is important
    exam_subject = models.ForeignKey(ExamSubject, on_delete=models.CASCADE,null=True)  # ✅ This is important
    # classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, null=True, blank=True)
    # ExamSubject
    standard = models.CharField(max_length=50,null=True)  # Add the standard field
    exam_date = models.DateField(null=True,unique=True)  # When the subject exam will be held
    start_time = models.TimeField(null=True)  # Start time of the exam
    end_time = models.TimeField(null=True)    # End time of the exam
    start_date = models.DateField(null=True, blank=True)  # ✅ Add this
    end_date = models.DateField(null=True, blank=True)    # ✅ Add this
    total_marks = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# ///////////////////////////////////////////////////////////////////////////////////////////////////////

# ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////
# Batch 9: finalized / historical results, grading, imports, marksheet documents (marksheet/history_models.py)
from .history_models import (  # noqa: E402,F401
    FinalAcademicResult, FinalAcademicResultRevision, FinalAcademicResultSubject, GradingScheme,
    HistoricalImportJob, HistoricalMarksheetDocument,
)
