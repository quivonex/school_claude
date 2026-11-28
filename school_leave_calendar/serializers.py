from rest_framework import serializers
from school_profile.models import schoolDetails
from .models import SchoolLeaveCalendar


class SchoolLeaveCalendarSerializer(serializers.ModelSerializer):
    school_id = serializers.PrimaryKeyRelatedField(queryset=schoolDetails.objects.all(), source='school')

    class Meta:
        model = SchoolLeaveCalendar
        fields = ['id', 'school_id', 'month', 'from_date','to_date', 'festival', 'paid_holiday']
