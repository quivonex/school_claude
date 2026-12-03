"""Batch 9: plain Serializers for historical results, imports, documents and reports."""
from rest_framework import serializers

from .history_models import IMPORT_TYPES, PUBLICATION_STATUSES

RESULT_TYPES = ['EXAM', 'ANNUAL', 'SUPPLEMENTARY']
RESULT_STATUSES = ['PASS', 'FAIL', 'ABSENT', 'WITHHELD', 'PENDING']


class HistoryPageSerializer(serializers.Serializer):
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=500)
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class HistoryIdSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)


# ---- grading -----------------------------------------------------------------------
class GradingSchemeSerializer(serializers.Serializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    name = serializers.CharField(max_length=100)
    passing_percentage = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    rules = serializers.ListField(child=serializers.DictField(), required=False)
    is_default = serializers.BooleanField(required=False, default=False)


class GradingSchemeUpdateSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=100, required=False)
    passing_percentage = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100,
                                                  required=False)
    rules = serializers.ListField(child=serializers.DictField(), required=False)
    is_default = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)


class GradingSchemeOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    name = serializers.CharField()
    passing_percentage = serializers.DecimalField(max_digits=5, decimal_places=2)
    rules = serializers.ListField()
    is_default = serializers.BooleanField()
    is_active = serializers.BooleanField()


# ---- finalization -----------------------------------------------------------------
class FinalizeSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    examination_id = serializers.IntegerField(min_value=1)
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    result_type = serializers.ChoiceField(choices=['EXAM', 'SUPPLEMENTARY'], required=False, default='EXAM')
    grading_scheme_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class FinalizeAnnualSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    exam_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1, max_length=20)
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    grading_scheme_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class SubjectChangeSerializer(serializers.Serializer):
    subject_name = serializers.CharField(max_length=255)
    obtained_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True,
                                              min_value=0)
    maximum_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True,
                                             min_value=0)
    is_absent = serializers.BooleanField(required=False, default=False)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=500)


class SubjectUpdateSerializer(HistoryIdSerializer):
    subjects = SubjectChangeSerializer(many=True, allow_empty=False)


class CorrectionSerializer(HistoryIdSerializer):
    reason = serializers.CharField(min_length=10, max_length=2000)
    subjects = SubjectChangeSerializer(many=True, required=False)
    remarks = serializers.CharField(required=False, allow_blank=True)
    roll_number_snapshot = serializers.CharField(required=False, allow_blank=True, max_length=20)
    student_name_snapshot = serializers.CharField(required=False, max_length=255)


class SelectionSerializer(serializers.Serializer):
    """Which results to verify / publish: explicit ids, or a filter."""
    result_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=5000)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    examination_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    result_type = serializers.ChoiceField(choices=RESULT_TYPES, required=False)
    import_job_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)

    def validate(self, attrs):
        if not attrs.get('result_ids') and not attrs.get('academic_year_id'):
            raise serializers.ValidationError({'result_ids': ['Send result_ids, or academic_year_id with filters.']})
        return attrs


class HistoryWithholdSerializer(HistoryIdSerializer):
    reason = serializers.CharField(min_length=5, max_length=2000)


class HistoryResultListSerializer(HistoryPageSerializer):
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    standard = serializers.CharField(required=False, allow_blank=True, max_length=50)
    division = serializers.CharField(required=False, allow_blank=True, max_length=50)
    examination_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    result_type = serializers.ChoiceField(choices=RESULT_TYPES, required=False)
    publication_status = serializers.ChoiceField(choices=[c for c, _ in PUBLICATION_STATUSES], required=False)
    result_status = serializers.ChoiceField(choices=RESULT_STATUSES, required=False)
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)


class SubjectListSerializer(HistoryResultListSerializer):
    subject_name = serializers.CharField(required=False, allow_blank=True, max_length=255)


class MeritSerializer(HistoryResultListSerializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=1000)


class StudentSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class ResultSubjectOutputSerializer(serializers.Serializer):
    subject_name = serializers.CharField(source='subject_name_snapshot')
    subject_id = serializers.IntegerField(allow_null=True)
    maximum_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    obtained_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    passing_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    grade = serializers.CharField()
    result_status = serializers.CharField()
    is_absent = serializers.BooleanField()
    remarks = serializers.CharField()


class HistoryResultOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    academic_year = serializers.CharField(source='academic_year.year_range')
    student = serializers.IntegerField(source='student_id')
    student_enrollment_id = serializers.IntegerField(allow_null=True)
    examination_id = serializers.IntegerField(allow_null=True)
    examination = serializers.SerializerMethodField()
    classroom_id = serializers.IntegerField(allow_null=True)
    result_type = serializers.CharField()
    standard = serializers.CharField(source='standard_snapshot')
    division = serializers.CharField(source='division_snapshot')
    roll_number = serializers.CharField(source='roll_number_snapshot')
    student_name = serializers.CharField(source='student_name_snapshot')
    admission_number = serializers.CharField(source='admission_number_snapshot')
    total_marks = serializers.DecimalField(max_digits=10, decimal_places=2)
    obtained_marks = serializers.DecimalField(max_digits=10, decimal_places=2)
    percentage = serializers.DecimalField(max_digits=6, decimal_places=2)
    grade = serializers.CharField()
    result_status = serializers.CharField()
    rank = serializers.IntegerField(allow_null=True)
    publication_status = serializers.CharField()
    source = serializers.CharField()
    version = serializers.IntegerField()
    published_at = serializers.DateTimeField()
    remarks = serializers.CharField()

    def get_examination(self, obj):
        return obj.examination.name if obj.examination_id else None


class ResultDetailSerializer(HistoryResultOutputSerializer):
    subjects = ResultSubjectOutputSerializer(many=True)


class HistoryRevisionOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    version = serializers.IntegerField()
    previous_snapshot = serializers.JSONField()
    changed_fields = serializers.JSONField()
    reason = serializers.CharField()
    corrected_by = serializers.IntegerField(source='corrected_by_id', allow_null=True)
    created_at = serializers.DateTimeField()


# ---- documents ---------------------------------------------------------------------
class DocumentUploadSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    student_id = serializers.IntegerField(min_value=1)
    final_result_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class DocumentListSerializer(HistoryPageSerializer):
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    current_only = serializers.BooleanField(required=False, default=False)


class DocumentOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    student = serializers.IntegerField(source='student_id')
    final_result_id = serializers.IntegerField(allow_null=True)
    document_type = serializers.CharField()
    original_filename = serializers.CharField()
    content_type = serializers.CharField()
    file_size = serializers.IntegerField()
    version = serializers.IntegerField()
    is_current = serializers.BooleanField()
    remarks = serializers.CharField()
    uploaded_by = serializers.IntegerField(source='uploaded_by_id', allow_null=True)
    created_at = serializers.DateTimeField()


# ---- alumni -------------------------------------------------------------------------
class AlumniSearchSerializer(HistoryPageSerializer):
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    gr_number = serializers.CharField(required=False, allow_blank=True, max_length=50)
    admission_number = serializers.CharField(required=False, allow_blank=True, max_length=50)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    standard = serializers.CharField(required=False, allow_blank=True, max_length=50)
    division = serializers.CharField(required=False, allow_blank=True, max_length=50)
    format = serializers.ChoiceField(choices=['csv', 'xlsx', 'pdf'], required=False)


# ---- imports -------------------------------------------------------------------------
class ImportTemplateSerializer(serializers.Serializer):
    import_type = serializers.ChoiceField(choices=[c for c, _ in IMPORT_TYPES])
    format = serializers.ChoiceField(choices=['csv', 'xlsx'], required=False, default='csv')


class ImportUploadSerializer(serializers.Serializer):
    import_type = serializers.ChoiceField(choices=[c for c, _ in IMPORT_TYPES])
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    allow_closed_year = serializers.BooleanField(required=False, default=False)
    override_reason = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ImportConfirmSerializer(HistoryIdSerializer):
    grading_scheme_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class ImportListSerializer(HistoryPageSerializer):
    import_type = serializers.ChoiceField(choices=[c for c, _ in IMPORT_TYPES], required=False)
    status = serializers.CharField(required=False, allow_blank=True, max_length=25)


class ImportJobOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField(allow_null=True)
    import_type = serializers.CharField()
    original_filename = serializers.CharField()
    total_rows = serializers.IntegerField()
    valid_rows = serializers.IntegerField()
    invalid_rows = serializers.IntegerField()
    imported_rows = serializers.IntegerField()
    skipped_rows = serializers.IntegerField()
    status = serializers.CharField()
    allow_closed_year = serializers.BooleanField()
    override_reason = serializers.CharField()
    result_summary = serializers.JSONField()
    imported_by = serializers.IntegerField(source='imported_by_id', allow_null=True)
    created_at = serializers.DateTimeField()
    completed_at = serializers.DateTimeField()


# ---- reports -------------------------------------------------------------------------
class ReportSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    result_type = serializers.ChoiceField(choices=RESULT_TYPES, required=False)
    examination_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    standard = serializers.CharField(required=False, allow_blank=True, max_length=50)
    division = serializers.CharField(required=False, allow_blank=True, max_length=50)
    format = serializers.ChoiceField(choices=['csv', 'xlsx', 'pdf'], required=False)


class ComparisonSerializer(serializers.Serializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    last = serializers.ChoiceField(choices=[5, 10], required=False)
    from_academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    to_academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    result_type = serializers.ChoiceField(choices=RESULT_TYPES, required=False)
    format = serializers.ChoiceField(choices=['csv', 'xlsx', 'pdf'], required=False)


class ExportSerializer(HistoryResultListSerializer):
    format = serializers.ChoiceField(choices=['csv', 'xlsx', 'pdf'])
    include_subjects = serializers.BooleanField(required=False, default=False)
