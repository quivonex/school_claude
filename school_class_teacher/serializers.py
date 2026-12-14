from rest_framework import serializers

from accounts.models import User
from accounts.serializers import AccountProfileSerializerMixin
from .models import teacherProfile,teacherDocuments


class TeacherAccountMixin(AccountProfileSerializerMixin):
    account_role = User.Role.TEACHER
    account_required = True


class TeacherProfileSerializernew(TeacherAccountMixin, serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = teacherProfile
        fields = "__all__" 
        extra_fields = ["full_name"]  

    def get_full_name(self, obj):
        return f"{obj.first_name or ''} {obj.middel_name or ''} {obj.last_name or ''}".strip()
    
class TeacherProfileSerializer(TeacherAccountMixin, serializers.ModelSerializer):
    is_active = serializers.BooleanField(required=True)
    previous_school_release_date = serializers.DateField(format="%Y-%m-%d", required=False, allow_null=True)
    class Meta:
        model = teacherProfile
        fields = '__all__'

    def validate_mobile_number(self, value):
        """ Validate that mobile number is exactly 10 digits. """
        if not value.isdigit() or len(value) != 10:
            raise serializers.ValidationError("Mobile number must be exactly 10 digits.")
        return value

    def validate_alternate_contact_number(self, value):
        """ Validate that alternate contact number is exactly 10 digits. """
        if value and (not value.isdigit() or len(value) != 10):
            raise serializers.ValidationError("Alternate contact number must be exactly 10 digits.")
        return value

    def validate_emergency_contact_number(self, value):
        """ Validate that emergency contact number is exactly 10 digits. """
        if not value.isdigit() or len(value) != 10:
            raise serializers.ValidationError("Emergency contact number must be exactly 10 digits.")
        return value


from rest_framework import serializers
from .models import teacherDocuments

class TeacherDocumentsSerializer(serializers.ModelSerializer):
    aadhar_card = serializers.SerializerMethodField()
    degree_certificate = serializers.SerializerMethodField()
    character_certificate = serializers.SerializerMethodField()
    last_six_months_bank_statements = serializers.SerializerMethodField()
    last_three_months_payment_slips = serializers.SerializerMethodField()

    class Meta:
        model = teacherDocuments
        fields = [
            'id',
            'aadhar_card',
            'degree_certificate',
            'character_certificate',
            'last_six_months_bank_statements',
            'last_three_months_payment_slips'
        ]

    def get_file_url(self, obj, field_name):
        """ Helper function to return the full URL of uploaded files. """
        request = self.context.get('request')
        file_field = getattr(obj, field_name)
        if file_field and request:
            return request.build_absolute_uri(file_field.url)
        return None

    def get_aadhar_card(self, obj):
        return self.get_file_url(obj, 'aadhar_card')

    def get_degree_certificate(self, obj):
        return self.get_file_url(obj, 'degree_certificate')

    def get_character_certificate(self, obj):
        return self.get_file_url(obj, 'character_certificate')

    def get_last_six_months_bank_statements(self, obj):
        return self.get_file_url(obj, 'last_six_months_bank_statements')

    def get_last_three_months_payment_slips(self, obj):
        return self.get_file_url(obj, 'last_three_months_payment_slips')






# //////////////////////////////////////////////////////////////////////////


from rest_framework import serializers
from .models import teacher_paymentDetails


class teacher_paymentDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model =teacher_paymentDetails
        fields = '__all__'

    def validate(self, attrs):
        # Batch 4: one salary record per teacher per year
        teacher = attrs.get('teacher', getattr(self.instance, 'teacher', None))
        year = attrs.get('year', getattr(self.instance, 'year', None))
        if teacher is not None:
            qs = teacher_paymentDetails.objects.filter(teacher=teacher, year=year)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({'year': ['Salary details for this teacher and year already exist.']})
        return attrs



from rest_framework import serializers
from .models import teacher_Payment_report


class teacher_Payment_reportSerializer(serializers.ModelSerializer):
    class Meta:
        model =teacher_Payment_report
        fields = '__all__'


# Batch 4: leave balance per academic year
from .models import TeacherLeaveBalance


class TeacherLeaveBalanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeacherLeaveBalance
        fields = '__all__'

