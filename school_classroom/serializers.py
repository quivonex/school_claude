from rest_framework import serializers
from .models import Classroom,teacherProfile

class ClassroomSerializer(serializers.ModelSerializer):
    class_teacher_name = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = ['id', 'school', 'academic_year', 'standard', 'division', 'total_students', 'class_teacher', 'class_teacher_name']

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
