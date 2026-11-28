from rest_framework import serializers
from .models import SubjectMaster, TeacherSubjectDetails

class SubjectMasterSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubjectMaster
        fields = '__all__'  # Includes all fields from the model

from rest_framework import serializers
from .models import TeacherTimetable

class UTeacherTimetableSerializer(serializers.ModelSerializer):
    """Serializer for updating a single teacher timetable."""

    class Meta:
        model = TeacherTimetable
        fields = "__all__"


from rest_framework import serializers
from .models import TeacherTimetable, teacherProfile, schoolDetails, Classroom


class TeacherTimetableSerializer2(serializers.ModelSerializer):
    standard = serializers.SerializerMethodField()
    division = serializers.SerializerMethodField()
    subject=serializers.StringRelatedField()
    

    class Meta:
        model = TeacherTimetable
        fields = [
            'id', 'teacher', 'school', 'day', 'subject', 'standard', 'division', 'classroom', 
            'start_time', 'end_time', 'academic_year', 'created_at', 'updated_at'
        ]

    def get_standard(self, obj):
        """
        Retrieve standard from the associated classroom.
        """
        return obj.classroom.standard if obj.classroom else None

    def get_division(self, obj):
        """
        Retrieve division from the associated classroom.
        """
        return obj.classroom.division if obj.classroom else None

        
    def validate(self, data):
        """
        Custom validation to prevent schedule conflicts for the same teacher on the same day & time.
        """
        teacher = data.get('teacher')
        day = data.get('day')
        start_time = data.get('start_time')

        if TeacherTimetable.objects.filter(teacher=teacher, day=day, start_time=start_time).exists():
            raise serializers.ValidationError(
                f"Timetable conflict: Teacher {teacher} already has a class on {day} at {start_time}."
            )

        return data

    def create(self, validated_data):
        """
        Custom create method to handle bulk creation properly.
        """
        return TeacherTimetable.objects.create(**validated_data)


class TeacherTimetableSerializer(serializers.ModelSerializer):
    

    class Meta:
        model = TeacherTimetable
        fields = "__all__"


from rest_framework import serializers
from .models import homeworkDetails

class HomeworkDetailsSerializer(serializers.ModelSerializer):

    subject_name = serializers.CharField(source='subject.name', read_only=True)
    
    class Meta:
        model = homeworkDetails
        fields = "__all__"




# ///////////////////////////////////////////////////////////////////////////////////////

from .models import TeacherSubjectDetails, TimetableEntry 




class TeacherSubjectDetailsSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = TeacherSubjectDetails
        fields = '__all__'


class TimetableEntrySerializer(serializers.ModelSerializer):
   
    class Meta:
        model = TimetableEntry
        fields = '__all__'


class TimetableEntrySerializer2(serializers.ModelSerializer):
    teacher_subject=serializers.StringRelatedField()
    class Meta:
        model = TimetableEntry
        fields = '__all__'



# /////////////////////////////////////////////////////////////////////////////////////////

class TeacherSubjectDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model =TeacherSubjectDetails
        fields = '__all__'       

