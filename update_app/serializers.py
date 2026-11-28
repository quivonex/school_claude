from rest_framework import serializers

from bus.models import Driver
from student_profile.models import StudentProfile
from school_class_teacher.models import teacherProfile
from .models import DriverAppUpdate, StudentAppUpdate, TeacherAppUpdate

class TeacherAppUpdateSerializer(serializers.ModelSerializer):
    teacher_flag = serializers.SerializerMethodField()
   

    class Meta:
        model = TeacherAppUpdate
        fields = '__all__'  

    def get_teacher_flag(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            try:
                return teacherProfile.objects.get(user=request.user).flag
            except teacherProfile.DoesNotExist:
                return None
        return None
    


class StudentUpdateSerializer(serializers.ModelSerializer):
    student_flag = serializers.SerializerMethodField()

    class Meta:
        model = StudentAppUpdate
        fields = '__all__'  


    
    def get_student_flag(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            try:
                return StudentProfile.objects.get(user=request.user).flag
            except StudentProfile.DoesNotExist:
                return None
        return None


class DriverUpdateSerializer(serializers.ModelSerializer):
    driver_flag = serializers.SerializerMethodField()

    class Meta:
        model = DriverAppUpdate
        fields = '__all__'

    def get_driver_flag(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            try:
                return Driver.objects.get(user=request.user).flag
            except Driver.DoesNotExist:
                return None
        return None


# serializers.py
from rest_framework import serializers
from .models import FCMDevice

class FCMDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = FCMDevice
        fields = ['token']
