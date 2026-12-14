from urllib import response
from django.forms import ValidationError
from rest_framework import serializers

from school_class_teacher.models import teacherProfile
from student_profile.models import StudentProfile
from  school_profile.filters import apply_filters
from .models import AdminProfile, schoolDetails,Notice

# class schoolDetailsSerializer(serializers.ModelSerializer):
#     school_logo_url = serializers.SerializerMethodField()
#     grant_certificate_url = serializers.SerializerMethodField()

#     class Meta:
#         model = schoolDetails
#         fields = "__all__"  # Or explicitly list them
#         # Optionally add: extra_fields = ['school_logo_url', 'grant_certificate_url']

#     def get_school_logo_url(self, obj):
#         # if obj.school_logo:
#         if obj.school_logo and hasattr(obj.school_logo, 'url'):
#             return self.context["request"].build_absolute_uri(obj.school_logo.url)
#         return None

#     def get_grant_certificate_url(self, obj):
#         if obj.grant_certificate:
#             return self.context["request"].build_absolute_uri(obj.grant_certificate.url)
#         return None

from rest_framework import serializers
from .models import schoolDetails
from state.models import LocationMaster
class schoolDetailsSerializer(serializers.ModelSerializer):

    location_id = serializers.PrimaryKeyRelatedField(
        queryset=LocationMaster.objects.filter(
            is_active=True,
            flag=True
        ),
        source="location",
        required=False,
        allow_null=True
    )

    state_name = serializers.CharField(
        source="state.state_name",
        read_only=True,
        allow_null=True
    )

    district_name = serializers.CharField(
        source="district.district_name",
        read_only=True,
        allow_null=True
    )

    taluka_name = serializers.CharField(
        source="taluka.taluka_name",
        read_only=True,
        allow_null=True
    )

    class Meta:
            model = schoolDetails
            fields = "__all__"

            extra_kwargs = {
                "location": {"read_only": True},
                "state": {"read_only": True},
                "district": {"read_only": True},
                "taluka": {"read_only": True},
                "country": {"read_only": True},
                "locality": {"read_only": True},
            }

    def validate(self, attrs):

        instance = self.instance

        # Get selected location
        location = attrs.get(
            "location",
            instance.location if instance else None
        )

        # Get pincode
        pin_code = attrs.get(
            "pin_code",
            instance.pin_code if instance else None
        )

        # Check if pincode has changed
        pincode_changed = (
            instance is not None
            and pin_code != instance.pin_code
        )

        # Require new location when pincode changes
        if pincode_changed and "location" not in attrs:
            raise serializers.ValidationError({
                "location_id": "Select a locality for the new pincode."
            })

        # Locality required during school creation
        if not location and (
            instance is None
            or pincode_changed
            or "location" in attrs
        ):
            raise serializers.ValidationError({
                "location_id": "Please select a locality."
            })

        if location:

            # Check active location
            if not location.is_active or not location.flag:
                raise serializers.ValidationError({
                    "location_id": "Selected location is inactive."
                })

            # Validate pincode and locality mapping
            if str(location.pincode) != str(pin_code):
                raise serializers.ValidationError({
                    "location_id": (
                        "Selected locality does not belong "
                        "to the entered pincode."
                    )
                })

            # Reject inconsistent imported geography rather than saving a wrong hierarchy.
            if (location.district_id and location.district.state_id != location.state_id) or (
                location.taluka_id and (location.taluka.district_id != location.district_id or location.taluka.state_id != location.state_id)
            ):
                raise serializers.ValidationError({"location_id": "Location master has inconsistent geography. Contact the super admin."})

            # Automatically map location fields
            attrs["country"] = location.country
            attrs["state"] = location.state
            attrs["district"] = location.district
            attrs["taluka"] = location.taluka

            attrs["locality"] = (
                location.locality or location.office_name
            )

            # Check whether selected location has changed
            location_changed = (
                instance is None
                or instance.location_id != location.id
            )

            # Set default coordinates only for a new location
            # Preserve manually entered school coordinates
            if location_changed:

                if "latitude" not in attrs:
                    attrs["latitude"] = location.latitude

                if "longitude" not in attrs:
                    attrs["longitude"] = location.longitude

        # Latitude validation
        latitude = attrs.get("latitude")

        if latitude is not None:
            if not -90 <= latitude <= 90:
                raise serializers.ValidationError({
                    "latitude": "Latitude must be between -90 and 90."
                })

        # Longitude validation
        longitude = attrs.get("longitude")

        if longitude is not None:
            if not -180 <= longitude <= 180:
                raise serializers.ValidationError({
                    "longitude": "Longitude must be between -180 and 180."
                })

        return attrs

class AdminProfileSerializer(serializers.ModelSerializer):
    """
    AdminProfile is a proxy of accounts.User. Request/response fields are the
    same as before, except `password` is now write-only and always hashed.
    """
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)

    class Meta:
        model = AdminProfile
        fields = ['id','school', 'first_name', 'last_name', 'username', 'email', 'password']
        extra_kwargs = {
            'school': {'required': True, 'allow_null': False},
            'first_name': {'required': True, 'allow_blank': False},
            'last_name': {'required': True, 'allow_blank': False},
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
        admin = AdminProfile(**validated_data)
        admin.set_password(password)
        admin.save()
        return admin

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        instance = super().update(instance, validated_data)
        # Older clients may echo the stored hash back; only re-hash a real change.
        if password and password != instance.password:
            instance.set_password(password)
            instance.save(update_fields=['password', 'updated_at'])
        return instance

class NoticeSerializer(serializers.ModelSerializer):
    students = serializers.PrimaryKeyRelatedField(
        queryset=StudentProfile.objects.all(), many=True, required=False
    )
    teachers = serializers.PrimaryKeyRelatedField(
        queryset=teacherProfile.objects.all(), many=True, required=False
    )

    class Meta:
        model = Notice
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at']


from rest_framework import serializers
from .models import RoleTabAccess

class RoleTabAccessSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoleTabAccess
        fields = ['id', 'role', 'allowed_tabs']
# serializers.py
from rest_framework import serializers
from .models import Trust

class TrustSerializer(serializers.ModelSerializer):
    class Meta:
        model = Trust
        fields = '__all__'


# /////////////////////////////////////////////////////////


from rest_framework import serializers
from .models import Visitor
from rest_framework.views import APIView

class VisitorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Visitor
        fields = '__all__'


# /////////////////////////////////////////////////////////////

from rest_framework import serializers
from .models import DonationRegister

class DonationRegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = DonationRegister
        fields = '__all__'


# ////////////////////////////////////////////////////////////

from rest_framework import serializers
from .models import StaffTour

class StaffTourSerializer(serializers.ModelSerializer):
    class Meta:
        model = StaffTour
        fields = '__all__'

# ////////////////////////////////////////////////////////////////////


from rest_framework import serializers
from .models import TimeMaster, BreakTime, Period


class BreakTimeSerializer(serializers.ModelSerializer):
    class Meta:
        model = BreakTime
        fields = '__all__'


class PeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = Period
        fields = '__all__'


# class TimeMasterSerializer(serializers.ModelSerializer):
#     weekday_display = serializers.CharField(source='get_weekday_display', read_only=True)
#     breaks = BreakTimeSerializer(many=True, read_only=True)
   
#     class Meta:
#         model = TimeMaster
#         fields = '__all__'


class TimeMasterSerializer(serializers.ModelSerializer):
    weekday_display = serializers.CharField(source='get_weekday_display', read_only=True)
    break_time = BreakTimeSerializer(many=True, read_only=True)
    
    class Meta:
        model = TimeMaster
        fields = '__all__'

    def validate_periods(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Periods must be a list.")
        for period in value:
            if not all(k in period for k in ['period_number', 'start_time', 'end_time']):
                raise serializers.ValidationError("Each period must include 'period_number', 'start_time', and 'end_time'.")
        return value


from rest_framework import serializers
from .models import LeavePolicy

class LeavePolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = LeavePolicy
        fields =  '__all__'
