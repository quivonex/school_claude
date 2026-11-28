from rest_framework import serializers
from accounts.models import User
from accounts.serializers import AccountProfileSerializerMixin
from bus.serializers import BusSerializer
from .models import StudentProfile,BonafideEntry,FormerStudentBonafide


class StudentAccountMixin(AccountProfileSerializerMixin):
    account_role = User.Role.STUDENT
    account_required = True


from rest_framework import serializers
from .models import StudentProfile
from rest_framework import serializers
from .models import StudentProfile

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

