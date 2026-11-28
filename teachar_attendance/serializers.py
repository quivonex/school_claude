from rest_framework import serializers
from .models import TeacherAttendance
from datetime import datetime, timedelta
from PIL import Image

class TeacherAttendanceSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = TeacherAttendance
        fields = '__all__'