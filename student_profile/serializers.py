from rest_framework import serializers
from accounts.models import User
from accounts.serializers import AccountProfileSerializerMixin
from bus.serializers import BusSerializer
from .models import StudentProfile,BonafideEntry,FormerStudentBonafide


class StudentAccountMixin(AccountProfileSerializerMixin):
    account_role = User.Role.STUDENT
    account_required = True

    def validate(self, attrs):
        """
        Batch 6 uniqueness:
          - Aadhaar and register no.: unique within the SCHOOL (a student who moves
            schools is not blocked by the old school's record)
          - APAAR ID and PEN: national ids, unique across all schools
          - roll no.: unique within the classroom (active students)
        """
        attrs = super().validate(attrs)
        instance = self.instance

        def current(field):
            return attrs[field] if field in attrs else getattr(instance, field, None)

        school, classroom = current('school'), current('classroom')
        others = StudentProfile.all_objects.exclude(pk=instance.pk) if instance is not None else StudentProfile.all_objects
        errors = {}
        if classroom is not None and school is not None:
            if classroom.school_id != school.pk:
                errors['classroom'] = ['Classroom must belong to the selected school.']
            else:
                attrs.update(standard=classroom.standard, division=classroom.division, academic_year=classroom.academic_year)
        for field, label in (('aadhar_card_number', 'Aadhaar number'), ('register_no', 'register number')):
            value = (current(field) or '').strip() if isinstance(current(field), str) else current(field)
            if field in attrs and value and school is not None and others.filter(school=school, **{field: value}).exists():
                errors[field] = [f'A student with this {label} already exists in this school.']
        for field, label in (('appar_id', 'APAAR ID'), ('PEN_no', 'PEN')):
            value = attrs.get(field)
            if value and others.filter(**{field: value}).exists():
                errors[field] = [f'A student with this {label} already exists.']
        roll = attrs.get('roll_number')
        if roll and classroom is not None and others.filter(classroom=classroom, roll_number=roll, is_active=True).exists():
            errors['roll_number'] = ['This roll number is already used in this class.']
        if errors:
            raise serializers.ValidationError(errors)
        return attrs



class StudentProfileSerializerU(StudentAccountMixin, serializers.ModelSerializer):
    standard = serializers.CharField(source="classroom.standard", read_only=True)
    division = serializers.CharField(source="classroom.division", read_only=True)
    
    student_photo = serializers.ImageField(use_url=True, required=False, allow_null=True)
    birth_certificate = serializers.FileField(use_url=True, required=False, allow_null=True)
    medical_certificate = serializers.FileField(use_url=True, required=False, allow_null=True)
    qr_code = serializers.ImageField(use_url=True, required=False, allow_null=True)

    roll_number_type = serializers.CharField(
        required=False, allow_blank=True,
        help_text="Choose roll number type: 'surname', 'mother_first_name', or 'student_first_name'"
    )
    roll_number = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = StudentProfile
        fields = '__all__'


class StudentProfileSerializer(StudentAccountMixin, serializers.ModelSerializer):
    standard = serializers.CharField(source="classroom.standard", read_only=True)
    division = serializers.CharField(source="classroom.division", read_only=True)
    student_photo = serializers.ImageField(use_url=True, required=False, allow_null=True)
    birth_certificate = serializers.FileField(use_url=True, required=False, allow_null=True)
    medical_certificate = serializers.FileField(use_url=True, required=False, allow_null=True)
    qr_code = serializers.ImageField(use_url=True, required=False, allow_null=True)

    roll_number_type = serializers.CharField(
        required=False, allow_blank=True,
        help_text="Choose roll number type: 'surname', 'mother_first_name', or 'student_first_name'"
    )
    roll_number = serializers.CharField(required=False, allow_blank=True,)
    class Meta:
        model = StudentProfile
        fields = '__all__'



class StudentProfileSerializer2(StudentAccountMixin, serializers.ModelSerializer):
    standard = serializers.CharField(source="classroom.standard", read_only=True)
    division = serializers.CharField(source="classroom.division", read_only=True)
    bus=BusSerializer(read_only=True)
    
    roll_number_type = serializers.CharField(
        required=False, allow_blank=True,
        help_text="Choose roll number type: 'surname', 'mother_first_name', or 'student_first_name'"
    )
    roll_number = serializers.CharField(required=False, allow_blank=True,)
    class Meta:
        model = StudentProfile
        fields = '__all__'


class BonafiedSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = BonafideEntry
        fields = '__all__'




class FormerStudentBonafideSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = FormerStudentBonafide
        fields = '__all__'


from rest_framework import serializers
from .models import FoodLog

class FoodLogSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = FoodLog
        fields = '__all__'
  


# Batch 4: class history
from .models import StudentEnrollment


class StudentEnrollmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudentEnrollment
        fields = '__all__'



# ///////////////////////////////////////////////////////////////////////////
# Batch 8: enrollment + promotion (plain Serializers; the writes are in the service modules)

ENROLLMENT_STATUSES = ['ENROLLED', 'PROMOTED', 'REPEATED', 'TRANSFERRED', 'LEFT', 'COMPLETED']
PROMOTION_TYPES = ['PROMOTE', 'REPEAT', 'TRANSFER', 'COMPLETE', 'LEAVE']
DECISION_BASES = ['RESULTS_VERIFIED', 'AUTHORIZED_DECISION']
ROLL_NUMBER_TYPES = ['surname', 'first_name', 'mother_first_name']


class EnrollmentCreateSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    academic_year_id = serializers.IntegerField(min_value=1)
    classroom_id = serializers.IntegerField(min_value=1)
    roll_number = serializers.CharField(required=False, allow_blank=True, max_length=10)
    enrollment_date = serializers.DateField(required=False, allow_null=True)
    enrollment_status = serializers.ChoiceField(choices=ENROLLMENT_STATUSES, required=False)
    previous_enrollment_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class EnrollmentUpdateSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    roll_number = serializers.CharField(required=False, allow_blank=True, max_length=10)
    enrollment_date = serializers.DateField(required=False, allow_null=True)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class EnrollmentBulkCreateSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    classroom_id = serializers.IntegerField(min_value=1)
    student_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1, max_length=500)
    enrollment_date = serializers.DateField(required=False, allow_null=True)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate_student_ids(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError('A student id appears more than once.')
        return value


class TransferDivisionSerializer(serializers.Serializer):
    enrollment_id = serializers.IntegerField(required=False, min_value=1)
    student_id = serializers.IntegerField(required=False, min_value=1)
    academic_year_id = serializers.IntegerField(required=False, min_value=1)
    to_classroom_id = serializers.IntegerField(min_value=1)
    roll_number = serializers.CharField(required=False, allow_blank=True, max_length=10)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate(self, attrs):
        if not attrs.get('enrollment_id') and not (attrs.get('student_id') and attrs.get('academic_year_id')):
            raise serializers.ValidationError(
                {'enrollment_id': ['Send enrollment_id, or student_id with academic_year_id.']})
        return attrs


class StudentYearSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class EnrollmentOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    student = serializers.IntegerField(source='student_id')
    student_name = serializers.SerializerMethodField()
    register_no = serializers.CharField(source='student.register_no', allow_null=True)
    academic_year = serializers.CharField()
    academic_year_id = serializers.IntegerField(source='academic_year_ref_id', allow_null=True)
    classroom = serializers.IntegerField(source='classroom_id', allow_null=True)
    standard = serializers.CharField()
    division = serializers.CharField()
    roll_number = serializers.CharField()
    enrollment_status = serializers.SerializerMethodField()
    status = serializers.CharField()  # stored value (batch 4 apps read "status")
    enrollment_date = serializers.DateField(allow_null=True)
    previous_enrollment = serializers.IntegerField(source='previous_enrollment_id', allow_null=True)
    remarks = serializers.CharField()
    is_active = serializers.BooleanField()
    created_by = serializers.IntegerField(source='created_by_id', allow_null=True)
    updated_by = serializers.IntegerField(source='updated_by_id', allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()

    def get_student_name(self, obj):
        student = obj.student
        return ' '.join(p for p in (student.first_name, student.last_name) if p).strip()

    def get_enrollment_status(self, obj):
        """Batch 4 values in batch 8 terms: STUDYING -> ENROLLED, DETAINED -> REPEATED."""
        return {'STUDYING': 'ENROLLED', 'DETAINED': 'REPEATED'}.get(obj.status, obj.status)


class EnrollmentListSerializer(serializers.Serializer):
    school_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    student_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    standard = serializers.CharField(required=False, allow_blank=True)
    division = serializers.CharField(required=False, allow_blank=True)
    enrollment_status = serializers.ChoiceField(choices=ENROLLMENT_STATUSES, required=False, allow_blank=True)
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=500)


class PromotionItemSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    promotion_type = serializers.ChoiceField(choices=PROMOTION_TYPES, required=False)
    to_classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    from_classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    decision_basis = serializers.ChoiceField(choices=DECISION_BASES, required=False)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class PromotionCreateSerializer(PromotionItemSerializer):
    from_academic_year_id = serializers.IntegerField(min_value=1)
    to_academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    promotion_type = serializers.ChoiceField(choices=PROMOTION_TYPES)
    promotion_date = serializers.DateField(required=False, allow_null=True)


class PromotionBulkSerializer(serializers.Serializer):
    from_academic_year_id = serializers.IntegerField(min_value=1)
    to_academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    promotion_type = serializers.ChoiceField(choices=PROMOTION_TYPES, required=False)  # default for every student
    to_classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)  # default target
    decision_basis = serializers.ChoiceField(choices=DECISION_BASES, required=False)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    roll_number_type = serializers.ChoiceField(choices=ROLL_NUMBER_TYPES, required=False)
    promotion_date = serializers.DateField(required=False, allow_null=True)
    students = PromotionItemSerializer(many=True, allow_empty=False)

    def validate_students(self, value):
        if len(value) > 500:
            raise serializers.ValidationError('At most 500 students per request.')
        ids = [item['student_id'] for item in value]
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError('A student appears more than once.')
        return value


class PromotionClassroomSerializer(serializers.Serializer):
    from_classroom_id = serializers.IntegerField(min_value=1)
    to_classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    to_academic_year_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    repeat_student_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)
    repeat_to_classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    transfer_student_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)
    leave_student_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)
    complete_student_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False)
    complete_all = serializers.BooleanField(required=False, default=False)  # final standard: everyone completes
    decision_basis = serializers.ChoiceField(choices=DECISION_BASES, required=False)
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    roll_number_type = serializers.ChoiceField(choices=ROLL_NUMBER_TYPES, required=False)
    promotion_date = serializers.DateField(required=False, allow_null=True)

    def validate(self, attrs):
        groups = [set(attrs.get(k) or []) for k in ('repeat_student_ids', 'transfer_student_ids',
                                                    'leave_student_ids', 'complete_student_ids')]
        seen = set()
        for group in groups:
            if seen & group:
                raise serializers.ValidationError(
                    {'students': [f'Student(s) {sorted(seen & group)} appear in more than one list.']})
            seen |= group
        if not attrs.get('complete_all') and not attrs.get('to_classroom_id'):
            raise serializers.ValidationError(
                {'to_classroom_id': ['to_classroom_id is required (or complete_all for the final standard).']})
        return attrs


class EligibleStudentsSerializer(serializers.Serializer):
    from_academic_year_id = serializers.IntegerField(min_value=1)
    from_classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    standard = serializers.CharField(required=False, allow_blank=True)
    division = serializers.CharField(required=False, allow_blank=True)
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=500)


class PromotionHistoryOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    student = serializers.IntegerField(source='student_id')
    student_name = serializers.SerializerMethodField()
    promotion_type = serializers.CharField()
    decision_basis = serializers.CharField()
    from_academic_year_id = serializers.IntegerField()
    from_academic_year = serializers.CharField(source='from_academic_year.year_range')
    to_academic_year_id = serializers.IntegerField(allow_null=True)
    to_academic_year = serializers.SerializerMethodField()
    from_classroom_id = serializers.IntegerField(allow_null=True)
    from_class = serializers.SerializerMethodField()
    to_classroom_id = serializers.IntegerField(allow_null=True)
    to_class = serializers.SerializerMethodField()
    source_enrollment_id = serializers.IntegerField(allow_null=True)
    target_enrollment_id = serializers.IntegerField(allow_null=True)
    promotion_date = serializers.DateField()
    remarks = serializers.CharField()
    promoted_by = serializers.IntegerField(source='promoted_by_id', allow_null=True)
    created_at = serializers.DateTimeField()

    def get_student_name(self, obj):
        return ' '.join(p for p in (obj.student.first_name, obj.student.last_name) if p).strip()

    def get_to_academic_year(self, obj):
        return obj.to_academic_year.year_range if obj.to_academic_year_id else None

    @staticmethod
    def _label(room):
        return f'{room.standard} {room.division}'.strip() if room is not None else None

    def get_from_class(self, obj):
        return self._label(obj.from_classroom)

    def get_to_class(self, obj):
        return self._label(obj.to_classroom)
