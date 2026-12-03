from rest_framework import serializers
from .models import ExamMaster,ExamSubject,AcademicYear,MarksEntry,Timetable
from school_classroom.serializers import ClassroomSerializer

class AcademicYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = '__all__'
        # Batch 8: writes go through marksheet/services.py (duplicates are checked there, with
        # field-specific messages); no automatic unique-constraint validators here.
        validators = []

class ExammasterSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExamMaster
        fields = '__all__'

class MarksEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = MarksEntry
        fields = '__all__'


class ExamSubjectSerializer(serializers.ModelSerializer):
    classroom=ClassroomSerializer(read_only=True)  
    class Meta:
        model = ExamSubject
        fields = '__all__'

class ExamSubjectSerializer2(serializers.ModelSerializer):
    class Meta:
        model = ExamSubject
        fields = '__all__'

class TimetableSerializer(serializers.ModelSerializer):
    class Meta:
        model = Timetable
        fields = '__all__'

# class ItemMonthlyStockSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = ItemMonthlyStock
#         fields = '__all__'

# class ItemUsageSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = ItemUsage
#         fields = '__all__'


# ///////////////////////////////////////////////////////////////////////////
# Batch 8: academic-year lifecycle (plain Serializers; the writes are in services.py)

class YearCreateSerializer(serializers.Serializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    school = serializers.IntegerField(required=False, allow_null=True, min_value=1)  # older apps send "school"
    year_range = serializers.CharField(max_length=20)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=255)
    status = serializers.ChoiceField(choices=[AcademicYear.Status.DRAFT, AcademicYear.Status.OPEN], required=False)
    is_current = serializers.BooleanField(required=False)


class YearUpdateSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    year_range = serializers.CharField(max_length=20, required=False)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=255)
    is_active = serializers.BooleanField(required=False)
    is_current = serializers.BooleanField(required=False)
    status = serializers.CharField(required=False, allow_blank=True)
    school = serializers.IntegerField(required=False, allow_null=True)
    school_id = serializers.IntegerField(required=False, allow_null=True)


class YearIdSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1, required=False)
    academic_year_id = serializers.IntegerField(min_value=1, required=False)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate(self, attrs):
        if not attrs.get('id') and not attrs.get('academic_year_id'):
            raise serializers.ValidationError({'id': ['id (the academic year id) is required.']})
        attrs['id'] = attrs.get('id') or attrs.get('academic_year_id')
        return attrs


class YearCloseSerializer(YearIdSerializer):
    confirm = serializers.BooleanField(required=False, default=False)
    acknowledge_pending_exam_records = serializers.BooleanField(required=False, default=False)


class YearReopenSerializer(YearIdSerializer):
    reason = serializers.CharField(max_length=2000, min_length=10)


class YearListSerializer(serializers.Serializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    status = serializers.ChoiceField(choices=AcademicYear.Status.choices, required=False)
    include_inactive = serializers.BooleanField(required=False, default=False)


class YearStatusChangeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    action = serializers.CharField()
    from_status = serializers.CharField()
    to_status = serializers.CharField()
    reason = serializers.CharField()
    changed_by = serializers.IntegerField(source='changed_by_id', allow_null=True)
    created_at = serializers.DateTimeField()
