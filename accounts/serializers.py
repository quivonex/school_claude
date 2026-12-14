from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from .models import AuditLog, ConsentRecord, DataErasureRequest, User
from .utils import (AccountError, create_account, get_profile_model, update_account, username_taken,
                    validate_admin_password)


class UserSerializer(serializers.ModelSerializer):
    profile_id = serializers.SerializerMethodField()
    school_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'role', 'email', 'first_name', 'last_name', 'full_name',
            'contact_number', 'address', 'school', 'school_name', 'profile_id',
            'is_active', 'flag', 'last_login', 'created_at', 'updated_at',
        ]
        read_only_fields = fields

    def get_profile_id(self, obj):
        return getattr(obj.profile, 'pk', None)

    def get_school_name(self, obj):
        return obj.school.school_name if obj.school_id else None


class RegisterSerializer(serializers.ModelSerializer):
    """
    Creates a login account. Who may create which role is checked in
    RegisterAPIView; this serializer only validates the data.

    For TEACHER / STUDENT / STAFF / DRIVER pass `profile_id` of an existing
    profile that has no login yet (e.g. a driver created without credentials).
    """
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    profile_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ['id', 'username', 'password', 'role', 'email', 'first_name', 'last_name',
                  'full_name', 'contact_number', 'address', 'school', 'profile_id']
        extra_kwargs = {'role': {'required': True}}

    def validate_username(self, value):
        if username_taken(value):
            raise serializers.ValidationError('A user with this username already exists.')
        return value.strip()

    def validate(self, attrs):
        role = attrs['role']
        if role in (User.Role.ADMIN, User.Role.SUPERADMIN):  # batch 5: admin password rule
            try:
                validate_admin_password(attrs.get('password'))
            except DjangoValidationError as exc:
                raise serializers.ValidationError({'password': exc.messages})
        if role == User.Role.ADMIN and not attrs.get('school'):
            raise serializers.ValidationError({'school': ['School is required for an ADMIN.']})

        if role in User.PROFILE_ROLES:
            profile_id = attrs.get('profile_id')
            if not profile_id:
                raise serializers.ValidationError(
                    {'profile_id': [f'profile_id of an existing {role.lower()} profile is required.']})
            profile = get_profile_model(role).objects.filter(pk=profile_id).first()
            if profile is None:
                raise serializers.ValidationError({'profile_id': ['Profile not found.']})
            if profile.user_id:
                raise serializers.ValidationError({'profile_id': ['This profile already has a login.']})
            attrs['profile'] = profile
            attrs['school'] = getattr(profile, 'school', None)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop('profile_id', None)
        profile = validated_data.pop('profile', None)
        try:
            user = create_account(**validated_data)
        except AccountError as exc:
            raise serializers.ValidationError(exc.errors)
        if user.role == User.Role.SUPERADMIN:
            user.is_staff = True  # Django admin site access
            user.save(update_fields=['is_staff'])
        if profile is not None:
            profile.user = user
            profile.save(update_fields=['user'])
        return user


class LoginSerializer(serializers.Serializer):

    username = serializers.CharField(
        required=True,
        error_messages={
            "required": "Username is required.",
            "blank": "Please enter your username."
        }
    )

    password = serializers.CharField(
        required=True,
        trim_whitespace=False,
        write_only=True,
        error_messages={
            "required": "Password is required.",
            "blank": "Please enter your password."
        }
    )

    role = serializers.ChoiceField(
        choices=User.Role.choices,
        required=True,
        allow_blank=False,
        allow_null=False,
        error_messages={
            "required": "Please select your role.",
            "blank": "Please select your role.",
            "null": "Please select your role.",
            "invalid_choice": "Please select a valid role."
        }
    )


class RefreshSerializer(serializers.Serializer):
    refresh_token = serializers.CharField(required=False)
    refresh = serializers.CharField(required=False)  # SimpleJWT's own key name

    def validate(self, attrs):
        token = attrs.get('refresh_token') or attrs.get('refresh')
        if not token:
            raise serializers.ValidationError({'refresh_token': ['This field is required.']})
        attrs['token'] = token
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)


class AccountProfileSerializerMixin(serializers.Serializer):
    """
    Mix into the teacher/student/staff/driver ModelSerializers.
    Requests keep sending `username` + `password` as before, but they are stored
    on accounts.User. `username` is returned in responses, `password` never is.
    """
    account_role = None
    account_required = True                     # username/password required on create
    account_field_map = {'first_name': 'first_name', 'last_name': 'last_name'}  # profile -> user

    username = serializers.CharField(max_length=150, required=False, allow_blank=True, allow_null=True)
    password = serializers.CharField(write_only=True, required=False, allow_blank=True,
                                     allow_null=True, trim_whitespace=False)
    user = serializers.PrimaryKeyRelatedField(read_only=True)

    def _current_user_id(self):
        return getattr(self.instance, 'user_id', None) if self.instance is not None else None

    def validate_username(self, value):
        value = (value or '').strip()
        if value and username_taken(value, exclude_user_id=self._current_user_id()):
            raise serializers.ValidationError('A user with this username already exists.')
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        username, password = attrs.get('username') or '', attrs.get('password') or ''
        if self.instance is None and self.account_required:
            errors = {}
            if not username:
                errors['username'] = ['This field is required.']
            if not password:
                errors['password'] = ['This field is required.']
            if errors:
                raise serializers.ValidationError(errors)
        if not self._current_user_id() and bool(username) != bool(password):
            missing = 'password' if username else 'username'
            raise serializers.ValidationError(
                {missing: ['username and password must be provided together to create a login.']})
        return attrs

    def _account_fields(self, source):
        fields = {}
        for profile_field, user_field in self.account_field_map.items():
            value = source.get(profile_field) if isinstance(source, dict) else getattr(source, profile_field, None)
            if value is not None:
                fields[user_field] = str(value)[:150]
        return fields

    def _raise(self, exc):
        if isinstance(exc, AccountError):
            raise serializers.ValidationError(exc.errors)
        raise serializers.ValidationError(getattr(exc, 'message_dict', {'non_field_errors': exc.messages}))

    def create(self, validated_data):
        username = validated_data.pop('username', None) or ''
        password = validated_data.pop('password', None) or ''
        with transaction.atomic():
            if username and password:
                try:
                    validated_data['user'] = create_account(
                        role=self.account_role, username=username, password=password,
                        school=validated_data.get('school'), **self._account_fields(validated_data))
                except (AccountError, DjangoValidationError) as exc:
                    self._raise(exc)
            return super().create(validated_data)

    def update(self, instance, validated_data):
        username = validated_data.pop('username', None) or None
        password = validated_data.pop('password', None) or None
        with transaction.atomic():
            instance = super().update(instance, validated_data)
            school = getattr(instance, 'school', None)
            try:
                if instance.user_id:
                    update_account(instance.user, username=username, password=password,
                                   school=school, **self._account_fields(instance))
                elif username and password:
                    instance.user = create_account(role=self.account_role, username=username,
                                                   password=password, school=school,
                                                   **self._account_fields(instance))
                    instance.save(update_fields=['user'])
            except (AccountError, DjangoValidationError) as exc:
                self._raise(exc)
        return instance


# ---------------------------------------------------------------------------
# Batch 7: audit log + DPDP
# ---------------------------------------------------------------------------
class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = '__all__'


class ConsentRecordSerializer(serializers.ModelSerializer):
    """POST /auth/consent/: purpose, granted, given_by (SELF / PARENT / GUARDIAN), guardian_name."""

    class Meta:
        model = ConsentRecord
        fields = ['id', 'purpose', 'granted', 'given_by', 'guardian_name', 'policy_version', 'created_at']
        read_only_fields = ['id', 'policy_version', 'created_at']

    def validate(self, attrs):
        user = self.context['request'].user
        given_by = attrs.get('given_by', ConsentRecord.GivenBy.SELF)
        if user.role == User.Role.STUDENT and given_by == ConsentRecord.GivenBy.SELF:
            raise serializers.ValidationError(
                {'given_by': ['For a student, consent must be given by a PARENT or GUARDIAN.']})
        if given_by != ConsentRecord.GivenBy.SELF and not (attrs.get('guardian_name') or '').strip():
            raise serializers.ValidationError({'guardian_name': ['Name of the parent / guardian is required.']})
        return attrs


class DataErasureRequestSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    role = serializers.CharField(source='user.role', read_only=True)

    class Meta:
        model = DataErasureRequest
        fields = ['id', 'user', 'username', 'role', 'school', 'reason', 'status', 'processed_by', 'processed_at',
                  'note', 'created_at']
        read_only_fields = ['id', 'user', 'school', 'status', 'processed_by', 'processed_at', 'note', 'created_at']
