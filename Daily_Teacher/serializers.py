from rest_framework import serializers
from .models import LectureDescription, DailyTeacher

class LectureDescriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = LectureDescription
        fields = '__all__'

# class DailyTeacherSerializer(serializers.ModelSerializer):
#     lec_descriptions = LectureDescriptionSerializer(
#         many=True,readonly=True
#     )

  
#     class Meta:
#         model = DailyTeacher
#         fields = '__all__'


class DailyTeacherSerializer(serializers.ModelSerializer):
    lec_descriptions = LectureDescriptionSerializer(many=True, read_only=True)

    class Meta:
        model = DailyTeacher
        fields = '__all__'
