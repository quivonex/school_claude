from rest_framework import serializers

# from school_attendance.bus.serializers import BusSerializer
from school_profile.models import schoolDetails
from school_class_teacher.serializers import TeacherProfileSerializernew
from .models import SuperAdmin,TeacherReportingRequest, school_Notice

# class SuperAdminSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = SuperAdmin
#         fields = ['id', 'username', 'full_name', 'email', 'contact_number', 'address', 'profile_image', 'is_active', 'created_at', 'updated_at']

from rest_framework import serializers
from .models import SuperAdmin


class SuperAdminSerializer(serializers.ModelSerializer):
    """SuperAdmin is a proxy of accounts.User; the password is hashed via set_password."""
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)

    class Meta:
        model = SuperAdmin
        fields = ['id', 'username', 'full_name', 'email', 'contact_number', 'address',
                  'profile_image', 'password', 'is_active', 'created_at', 'updated_at']
        extra_kwargs = {
            'email': {'required': True, 'allow_null': False, 'allow_blank': False},
        }

    def validate_username(self, value):
        # One username across ALL roles, compared case-insensitively.
        from accounts.utils import username_taken
        if username_taken(value, exclude_user_id=getattr(self.instance, 'pk', None)):
            raise serializers.ValidationError('A user with this username already exists.')
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({'password': ['This field is required.']})
        # Batch 5: admin password rule (skipped when an old client echoes the stored hash back)
        password = attrs.get('password')
        if password and (self.instance is None or password != self.instance.password):
            from django.core.exceptions import ValidationError as DjangoValidationError
            from accounts.utils import validate_admin_password
            try:
                validate_admin_password(password)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({'password': exc.messages})
        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password')
        super_admin = SuperAdmin(**validated_data)
        super_admin.set_password(password)
        super_admin.save()
        return super_admin

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=['password', 'updated_at'])
        return instance


# class TeacherReportingRequestSerializer(serializers.ModelSerializer):
#     teacher_name = serializers.SerializerMethodField()
#     reviewed_by_name = serializers.SerializerMethodField()

#     class Meta:
#         model = TeacherReportingRequest
#         fields = [
#             'id',
#             'teacher',
#             'school',
#             'teacher_name',
#             'status',
#             'requested_at',
#             'reviewed_by',
#             'reviewed_by_name',
#             'reviewed_at',
#             'remarks',
#         ]


from rest_framework import serializers
from .models import TeacherReportingRequest
from rest_framework.relations import StringRelatedField

class TeacherReportingRequestSerializer(serializers.ModelSerializer):
   
    class Meta:
        model = TeacherReportingRequest
        fields = '__all__'



class TeacherReportingRequestSerializer2(serializers.ModelSerializer):
    # teacher=stringRelatedField(read_only=True)  
    teacher = serializers.StringRelatedField()

    class Meta:
        model = TeacherReportingRequest
        fields = '__all__'




# from .models import schoolDetails
class schoolNoticeSerializer(serializers.ModelSerializer):
    school = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=schoolDetails.objects.all()
    )

    class Meta:
        model = school_Notice
        fields = '__all__'

    # def create(self, validated_data):
    #     school_data = validated_data.pop('school', [])
    #     notice = school_Notice.objects.create(**validated_data)
    #     notice.school.set(school_data)
    #     return notice
from rest_framework import serializers
from .models import Cast, Religion, Category


class CastSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cast
        fields = '__all__'


class ReligionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Religion
        fields = '__all__'

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'
