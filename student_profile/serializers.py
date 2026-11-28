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

