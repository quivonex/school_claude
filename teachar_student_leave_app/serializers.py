from rest_framework import serializers
from .models import student_leave_appDetails, teacher_leave_appDetails


class teacher_leave_appDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model = teacher_leave_appDetails
        fields = '__all__'


#  For Student 


class student_leave_appDetailsSerializer(serializers.ModelSerializer):

    status = serializers.CharField(required=False)  

    class Meta:
        model = student_leave_appDetails
        fields = '__all__'
