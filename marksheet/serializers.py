from rest_framework import serializers
from .models import ExamMaster,ExamSubject,AcademicYear,MarksEntry,Timetable
from school_classroom.serializers import ClassroomSerializer

class AcademicYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = '__all__'

class ExammasterSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExamMaster
        fields = '__all__'

class MarksEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = MarksEntry
        fields = '__all__'


class ExamSubjectSerializer(serializers.ModelSerializer):
    classroom=ClassroomSerializer(read_only=True)  
    class Meta:
        model = ExamSubject
        fields = '__all__'

class ExamSubjectSerializer2(serializers.ModelSerializer):
    class Meta:
        model = ExamSubject
        fields = '__all__'

class TimetableSerializer(serializers.ModelSerializer):
    class Meta:
        model = Timetable
        fields = '__all__'

# class ItemMonthlyStockSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = ItemMonthlyStock
#         fields = '__all__'

# class ItemUsageSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = ItemUsage
#         fields = '__all__'
