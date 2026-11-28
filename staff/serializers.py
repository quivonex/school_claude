from rest_framework import serializers

from accounts.models import User
from accounts.serializers import AccountProfileSerializerMixin
from .models import SchoolStaffProfile


class SchoolStaffProfileSerializer(AccountProfileSerializerMixin, serializers.ModelSerializer):
    account_role = User.Role.STAFF
    account_required = True

    class Meta:
        model = SchoolStaffProfile
        fields = '__all__'  # You can also list specific fields if needed
