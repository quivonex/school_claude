"""Batch 9: plain Serializers (input validation + output) for the competitive exam APIs."""
from rest_framework import serializers

from .models import (ACHIEVEMENT_TYPES, EXAM_CATEGORIES, EXAM_MODES, EXAM_STATUSES, LEVELS, PAYMENT_STATUSES,
                     QUALIFICATION_STATUSES, REGISTRATION_STATUSES, RESULT_STATUSES)


def values(choices):
    return [value for value, _ in choices]


class ExamPageSerializer(serializers.Serializer):
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=500)
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


# ---- exam master ------------------------------------------------------------------
class MasterCreateSerializer(serializers.Serializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    exam_name = serializers.CharField(max_length=200)
    exam_code = serializers.CharField(max_length=50)
    exam_category = serializers.ChoiceField(choices=values(EXAM_CATEGORIES), required=False, default='OTHER')
    organizing_authority = serializers.CharField(required=False, allow_blank=True, max_length=255)
    description = serializers.CharField(required=False, allow_blank=True)
    eligibility_details = serializers.CharField(required=False, allow_blank=True)


class MasterUpdateSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    exam_name = serializers.CharField(max_length=200, required=False)
    exam_code = serializers.CharField(max_length=50, required=False)
    exam_category = serializers.ChoiceField(choices=values(EXAM_CATEGORIES), required=False)
    organizing_authority = serializers.CharField(required=False, allow_blank=True, max_length=255)
    description = serializers.CharField(required=False, allow_blank=True)
    eligibility_details = serializers.CharField(required=False, allow_blank=True)


class ExamActiveSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    is_active = serializers.BooleanField()


class MasterListSerializer(ExamPageSerializer):
    exam_category = serializers.ChoiceField(choices=values(EXAM_CATEGORIES), required=False)
    is_active = serializers.BooleanField(required=False, allow_null=True, default=None)


class MasterOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    exam_name = serializers.CharField()
    exam_code = serializers.CharField()
    exam_category = serializers.CharField()
    organizing_authority = serializers.CharField()
    description = serializers.CharField()
    eligibility_details = serializers.CharField()
    is_active = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


# ---- year-wise exam ---------------------------------------------------------------
class ExamFieldsSerializer(serializers.Serializer):
    exam_title = serializers.CharField(max_length=255)
    exam_level = serializers.ChoiceField(choices=values(LEVELS), required=False, default='SCHOOL')
    exam_date = serializers.DateField(required=False, allow_null=True)
    registration_start_date = serializers.DateField(required=False, allow_null=True)
    registration_end_date = serializers.DateField(required=False, allow_null=True)
    result_date = serializers.DateField(required=False, allow_null=True)
    exam_center = serializers.CharField(required=False, allow_blank=True, max_length=255)
    is_external_center = serializers.BooleanField(required=False)
    examination_mode = serializers.ChoiceField(choices=values(EXAM_MODES), required=False, default='OFFLINE')
    eligible_standards = serializers.ListField(child=serializers.CharField(max_length=50), required=False)
    total_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True,
                                           min_value=0)
    qualifying_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True,
                                                min_value=0)
    exam_fee = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, min_value=0)
    grading_rules = serializers.ListField(child=serializers.DictField(), required=False)
    instructions = serializers.CharField(required=False, allow_blank=True)
    coordinator_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class ExamCreateSerializer(ExamFieldsSerializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    exam_master_id = serializers.IntegerField(min_value=1)


class ExamUpdateSerializer(ExamFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    exam_title = serializers.CharField(max_length=255, required=False)
    exam_level = serializers.ChoiceField(choices=values(LEVELS), required=False)
    examination_mode = serializers.ChoiceField(choices=values(EXAM_MODES), required=False)
    is_active = serializers.BooleanField(required=False)


class ExamStatusSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    status = serializers.ChoiceField(choices=values(EXAM_STATUSES))


class ExamListSerializer(ExamPageSerializer):
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    exam_master_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    exam_level = serializers.ChoiceField(choices=values(LEVELS), required=False)
    status = serializers.ChoiceField(choices=values(EXAM_STATUSES), required=False)


class ExamOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    academic_year = serializers.CharField(source='academic_year.year_range')
    exam_master_id = serializers.IntegerField()
    exam_name = serializers.CharField(source='exam_master.exam_name')
    exam_code = serializers.CharField(source='exam_master.exam_code')
    exam_title = serializers.CharField()
    exam_level = serializers.CharField()
    exam_date = serializers.DateField()
    registration_start_date = serializers.DateField()
    registration_end_date = serializers.DateField()
    result_date = serializers.DateField()
    exam_center = serializers.CharField()
    is_external_center = serializers.BooleanField()
    examination_mode = serializers.CharField()
    eligible_standards = serializers.ListField()
    total_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    qualifying_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    exam_fee = serializers.DecimalField(max_digits=10, decimal_places=2)
    grading_rules = serializers.ListField()
    instructions = serializers.CharField()
    status = serializers.CharField()
    coordinator_id = serializers.IntegerField(allow_null=True)
    is_active = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


# ---- papers -------------------------------------------------------------------------
class PaperFieldsSerializer(serializers.Serializer):
    paper_name = serializers.CharField(max_length=200)
    subject_name = serializers.CharField(required=False, allow_blank=True, max_length=200)
    paper_date = serializers.DateField(required=False, allow_null=True)
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    total_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    qualifying_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True,
                                                min_value=0)
    negative_marking = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, min_value=0)
    instructions = serializers.CharField(required=False, allow_blank=True)
    sequence = serializers.IntegerField(required=False, min_value=1, max_value=100)


class PaperCreateSerializer(PaperFieldsSerializer):
    competitive_exam_id = serializers.IntegerField(min_value=1)


class PaperUpdateSerializer(PaperFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    paper_name = serializers.CharField(max_length=200, required=False)
    total_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False)
    is_active = serializers.BooleanField(required=False)


class PaperOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    competitive_exam_id = serializers.IntegerField()
    paper_name = serializers.CharField()
    subject_name = serializers.CharField()
    paper_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    total_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    qualifying_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    negative_marking = serializers.DecimalField(max_digits=5, decimal_places=2)
    instructions = serializers.CharField()
    sequence = serializers.IntegerField()
    is_active = serializers.BooleanField()


class ExamIdSerializer(serializers.Serializer):
    competitive_exam_id = serializers.IntegerField(min_value=1)


# ---- registrations ----------------------------------------------------------------
class EligibleSerializer(ExamIdSerializer):
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    standard = serializers.CharField(required=False, allow_blank=True)
    division = serializers.CharField(required=False, allow_blank=True)
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=500)


class RegistrationCreateSerializer(ExamIdSerializer):
    student_id = serializers.IntegerField(min_value=1)
    roll_number = serializers.CharField(required=False, allow_blank=True, max_length=30)
    registration_date = serializers.DateField(required=False, allow_null=True)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class RegistrationBulkSerializer(ExamIdSerializer):
    student_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=500)
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate(self, attrs):
        if not attrs.get('student_ids') and not attrs.get('classroom_id'):
            raise serializers.ValidationError({'student_ids': ['Send student_ids or classroom_id.']})
        ids = attrs.get('student_ids') or []
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError({'student_ids': ['A student id appears more than once.']})
        return attrs


class RegistrationListSerializer(ExamPageSerializer):
    competitive_exam_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    registration_status = serializers.ChoiceField(choices=values(REGISTRATION_STATUSES), required=False)
    payment_status = serializers.ChoiceField(choices=values(PAYMENT_STATUSES), required=False)
    standard = serializers.CharField(required=False, allow_blank=True)
    division = serializers.CharField(required=False, allow_blank=True)


class RegistrationDecisionSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    approve = serializers.BooleanField()
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class RegistrationCancelSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    remarks = serializers.CharField(max_length=2000)


class FeeSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    payment_status = serializers.ChoiceField(choices=['PAID', 'WAIVED', 'PENDING', 'NOT_REQUIRED'])
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True, min_value=0)
    payment_reference = serializers.CharField(required=False, allow_blank=True, max_length=100)
    payment_date = serializers.DateField(required=False, allow_null=True)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class AttendanceSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    registration_status = serializers.ChoiceField(choices=['APPEARED', 'ABSENT'])


class RegistrationOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    competitive_exam_id = serializers.IntegerField()
    student = serializers.IntegerField(source='student_id')
    student_name = serializers.CharField(source='student_name_snapshot')
    student_enrollment_id = serializers.IntegerField(allow_null=True)
    registration_number = serializers.CharField()
    registration_date = serializers.DateField()
    roll_number = serializers.CharField()
    seat_number = serializers.CharField()
    standard = serializers.CharField(source='standard_snapshot')
    division = serializers.CharField(source='division_snapshot')
    fee_amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    payment_status = serializers.CharField()
    payment_reference = serializers.CharField()
    payment_date = serializers.DateField()
    registration_status = serializers.CharField()
    hall_ticket_number = serializers.CharField()
    hall_ticket_generated_at = serializers.DateTimeField()
    has_external_hall_ticket = serializers.SerializerMethodField()
    remarks = serializers.CharField()
    created_at = serializers.DateTimeField()

    def get_has_external_hall_ticket(self, obj):
        return bool(obj.hall_ticket_file)


class HallTicketGenerateSerializer(ExamIdSerializer):
    registration_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)


class CexIdSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)


# ---- marks and results ------------------------------------------------------------
class MarkEntrySerializer(serializers.Serializer):
    registration_id = serializers.IntegerField(min_value=1)
    paper_id = serializers.IntegerField(min_value=1)
    marks_obtained = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    is_absent = serializers.BooleanField(required=False, default=False)


class MarksSerializer(ExamIdSerializer):
    entries = MarkEntrySerializer(many=True, allow_empty=False)

    def validate_entries(self, value):
        if len(value) > 2000:
            raise serializers.ValidationError('At most 2000 entries per request.')
        keys = [(e['registration_id'], e['paper_id']) for e in value]
        if len(set(keys)) != len(keys):
            raise serializers.ValidationError('A registration + paper appears more than once.')
        return value


class MarksListSerializer(ExamIdSerializer):
    paper_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class CorrectionPaperMarkSerializer(serializers.Serializer):
    paper_id = serializers.IntegerField(min_value=1)
    marks_obtained = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    is_absent = serializers.BooleanField(required=False, default=False)


class ResultCorrectionSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(min_length=10, max_length=2000)
    paper_marks = CorrectionPaperMarkSerializer(many=True, required=False)
    qualification_status = serializers.ChoiceField(choices=values(QUALIFICATION_STATUSES), required=False)
    merit_status = serializers.CharField(required=False, allow_blank=True, max_length=50)
    grade = serializers.CharField(required=False, allow_blank=True, max_length=10)
    remarks = serializers.CharField(required=False, allow_blank=True)
    taluka_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    district_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    division_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    state_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    national_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    external_result_reference = serializers.CharField(required=False, allow_blank=True, max_length=255)


class ExternalResultSerializer(serializers.Serializer):
    registration_id = serializers.IntegerField(min_value=1)
    external_result_reference = serializers.CharField(max_length=255)
    external_rank_source = serializers.CharField(required=False, allow_blank=True, max_length=255)
    obtained_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    total_marks = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    qualification_status = serializers.ChoiceField(choices=values(QUALIFICATION_STATUSES), required=False)
    merit_status = serializers.CharField(required=False, allow_blank=True, max_length=50)
    grade = serializers.CharField(required=False, allow_blank=True, max_length=10)
    remarks = serializers.CharField(required=False, allow_blank=True)
    taluka_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    district_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    division_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    state_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    national_rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class ExamWithholdSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(min_length=5, max_length=2000)


class ExamResultListSerializer(ExamPageSerializer):
    competitive_exam_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    result_status = serializers.ChoiceField(choices=values(RESULT_STATUSES), required=False)
    qualification_status = serializers.ChoiceField(choices=values(QUALIFICATION_STATUSES), required=False)


class ExamResultOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    competitive_exam_id = serializers.IntegerField()
    registration_id = serializers.IntegerField()
    student = serializers.IntegerField(source='student_id')
    student_name = serializers.CharField(source='registration.student_name_snapshot')
    standard = serializers.CharField(source='registration.standard_snapshot')
    division = serializers.CharField(source='registration.division_snapshot')
    total_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    obtained_marks = serializers.DecimalField(max_digits=8, decimal_places=2)
    percentage = serializers.DecimalField(max_digits=6, decimal_places=2)
    grade = serializers.CharField()
    school_rank = serializers.IntegerField(allow_null=True)
    taluka_rank = serializers.IntegerField(allow_null=True)
    district_rank = serializers.IntegerField(allow_null=True)
    division_rank = serializers.IntegerField(allow_null=True)
    state_rank = serializers.IntegerField(allow_null=True)
    national_rank = serializers.IntegerField(allow_null=True)
    external_rank_source = serializers.CharField()
    external_result_reference = serializers.CharField()
    qualification_status = serializers.CharField()
    merit_status = serializers.CharField()
    result_status = serializers.CharField()
    source = serializers.CharField()
    published_at = serializers.DateTimeField()
    has_result_document = serializers.SerializerMethodField()
    remarks = serializers.CharField()
    version = serializers.IntegerField()

    def get_has_result_document(self, obj):
        return bool(obj.result_document)


class ExamRevisionOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    version = serializers.IntegerField()
    previous_snapshot = serializers.JSONField()
    changed_fields = serializers.JSONField()
    reason = serializers.CharField()
    corrected_by = serializers.IntegerField(source='corrected_by_id', allow_null=True)
    created_at = serializers.DateTimeField()


# ---- achievements ----------------------------------------------------------------------
class ExamAchievementFieldsSerializer(serializers.Serializer):
    achievement_type = serializers.ChoiceField(choices=values(ACHIEVEMENT_TYPES))
    award_name = serializers.CharField(max_length=255)
    award_level = serializers.ChoiceField(choices=values(LEVELS), required=False, default='SCHOOL')
    rank = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    scholarship_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True,
                                                  min_value=0)
    certificate_number = serializers.CharField(required=False, allow_blank=True, max_length=100)
    achievement_date = serializers.DateField()
    remarks = serializers.CharField(required=False, allow_blank=True)
    competitive_exam_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class ExamAchievementCreateSerializer(ExamAchievementFieldsSerializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    student_id = serializers.IntegerField(min_value=1)


class ExamAchievementUpdateSerializer(ExamAchievementFieldsSerializer):
    id = serializers.IntegerField(min_value=1)
    achievement_type = serializers.ChoiceField(choices=values(ACHIEVEMENT_TYPES), required=False)
    award_name = serializers.CharField(max_length=255, required=False)
    award_level = serializers.ChoiceField(choices=values(LEVELS), required=False)
    achievement_date = serializers.DateField(required=False)
    is_active = serializers.BooleanField(required=False)


class ExamAchievementListSerializer(ExamPageSerializer):
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    competitive_exam_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    achievement_type = serializers.ChoiceField(choices=values(ACHIEVEMENT_TYPES), required=False)


class ExamAchievementOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year_id = serializers.IntegerField()
    student = serializers.IntegerField(source='student_id')
    competitive_exam_id = serializers.IntegerField(allow_null=True)
    result_id = serializers.IntegerField(allow_null=True)
    achievement_type = serializers.CharField()
    award_name = serializers.CharField()
    award_level = serializers.CharField()
    rank = serializers.IntegerField(allow_null=True)
    scholarship_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    certificate_number = serializers.CharField()
    has_certificate = serializers.SerializerMethodField()
    achievement_date = serializers.DateField()
    remarks = serializers.CharField()
    is_active = serializers.BooleanField()

    def get_has_certificate(self, obj):
        return bool(obj.certificate_file)


class ExamStudentHistorySerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class ExamYearSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
