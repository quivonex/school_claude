from rest_framework import serializers
from .models import Classroom,teacherProfile

class ClassroomSerializer(serializers.ModelSerializer):
    class_teacher_name = serializers.SerializerMethodField()
    # Batch 8: the linked marksheet.AcademicYear id (read only; the text `academic_year` still drives it)
    academic_year_id = serializers.IntegerField(source='academic_year_ref_id', read_only=True)

    class Meta:
        model = Classroom
        fields = ['id', 'school', 'academic_year', 'academic_year_id', 'standard', 'division', 'total_students',
                  'class_teacher', 'class_teacher_name']
        # Batch 8: the unique (school, year, standard, division) rule is checked in the views with a
        # clear message; DRF's automatic validator would also make `school` required on updates.
        validators = []

    def get_class_teacher_name(self, obj):
        if obj.class_teacher:
            first = obj.class_teacher.first_name or ""
            middle = obj.class_teacher.middel_name or ""
            last = obj.class_teacher.last_name or ""
            full_name = f"{first} {middle} {last}".strip().replace("  ", " ")
            return full_name
        return None


class StandardSerializer(serializers.ModelSerializer):

    class Meta:
        model = Classroom
        fields = [ 'standard']

class DivisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Classroom
        fields = ['division']


from rest_framework import serializers
from .models import Event, EventImage

class EventImageSerializer(serializers.ModelSerializer):
    """Serializer for event images"""
    
    class Meta:
        model = EventImage
        fields = ["id", "image", "uploaded_at"]


# class EventSerializer(serializers.ModelSerializer):
#     """Serializer for events with multiple images"""
#     gallery_images = EventImageSerializer(many=True, read_only=True)  # Nested serializer to return images

#     class Meta:
#         model = Event
#         fields = ["event_id", "event_name", "event_description", "event_date", "remarks", "gallery_images"]


class EventSerializer(serializers.ModelSerializer):
    """Serializer for events with only active gallery images"""
    gallery_images = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ["event_id", "event_name","school", "event_description", "event_date", "remarks", "gallery_images"]

    def get_gallery_images(self, obj):
        # Only include active images
        active_images = obj.gallery_images.filter(is_active=True)
        return EventImageSerializer(active_images, many=True, context=self.context).data


# ///////////////////////////////////////////////////////////////////////////
# Batch 8: year-wise classrooms (plain Serializers)

class YearClassroomCreateSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    standard = serializers.CharField(max_length=100)
    division = serializers.CharField(max_length=100)
    total_students = serializers.IntegerField(required=False, min_value=0, default=0)
    class_teacher_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)

    def validate_standard(self, value):
        if not value.strip():
            raise serializers.ValidationError('Standard is required.')
        return value.strip()

    def validate_division(self, value):
        if not value.strip():
            raise serializers.ValidationError('Division is required.')
        return value.strip()


class YearClassroomFilterSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    standard = serializers.CharField(required=False, allow_blank=True, max_length=100)
    division = serializers.CharField(required=False, allow_blank=True, max_length=100)


class YearDivisionsSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    standard = serializers.CharField(max_length=100)


class CopyClassroomsSerializer(serializers.Serializer):
    source_academic_year_id = serializers.IntegerField(min_value=1)
    target_academic_year_id = serializers.IntegerField(min_value=1)
    copy_class_teacher = serializers.BooleanField(required=False, default=False)
    standards = serializers.ListField(child=serializers.CharField(max_length=100), required=False,
                                      allow_empty=True)


class StudentCountSerializer(serializers.Serializer):
    academic_year_id = serializers.IntegerField(min_value=1)
    classroom_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class YearClassroomOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    school = serializers.IntegerField(source='school_id')
    academic_year = serializers.CharField()
    academic_year_id = serializers.IntegerField(source='academic_year_ref_id', allow_null=True)
    standard = serializers.CharField()
    division = serializers.CharField()
    total_students = serializers.IntegerField()
    class_teacher = serializers.IntegerField(source='class_teacher_id', allow_null=True)
    class_teacher_name = serializers.SerializerMethodField()
    is_active = serializers.BooleanField()

    def get_class_teacher_name(self, obj):
        teacher = obj.class_teacher
        if teacher is None:
            return None
        return ' '.join(p for p in (teacher.first_name, teacher.middel_name, teacher.last_name) if p).strip()
