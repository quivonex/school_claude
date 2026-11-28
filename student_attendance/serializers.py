from rest_framework import serializers
from .models import StudentAttendance

class StudentAttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    
    class Meta:
        model = StudentAttendance
        fields = ['student', 'student_name', 'in_time', 'out_time', 'date','division','standard']
        read_only_fields = ['student_name', 'day']

    def get_student_name(self, obj):
        return f"{obj.student.first_name} {obj.student.last_name}"


from rest_framework import serializers
from .models import StudentAttendance

class StudentAttendanceSerializer2(serializers.ModelSerializer):
    in_time = serializers.SerializerMethodField()
    out_time = serializers.SerializerMethodField()

    class Meta:
        model = StudentAttendance
        fields = ['id', 'student', 'student_name','date', 'in_time', 'out_time', 'division','standard']

    def get_in_time(self, obj):
        return obj.in_time.strftime("%I:%M:%S %p") if obj.in_time else None

    def get_out_time(self, obj):
        return obj.out_time.strftime("%I:%M:%S %p") if obj.out_time else None
