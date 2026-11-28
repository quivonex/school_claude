from rest_framework import serializers
from django.core.files.storage import default_storage
from django.conf import settings
from .models import Admission
from rest_framework import serializers
from django.conf import settings
from .models import Admission

class AdmissionFormSerializer(serializers.ModelSerializer):
    marksheet_url = serializers.SerializerMethodField()
    birth_certificate_url = serializers.SerializerMethodField()
    student_photo_url = serializers.SerializerMethodField()
    transfer_certificate_url = serializers.SerializerMethodField()
    rte_document_url = serializers.SerializerMethodField()
    medical_certificate_url = serializers.SerializerMethodField()
    student_aadhar_url = serializers.SerializerMethodField()
    parent_aadhar_url = serializers.SerializerMethodField()
    caste_certificate_url = serializers.SerializerMethodField()
    income_certificate_url = serializers.SerializerMethodField()
    ration_card_url = serializers.SerializerMethodField()
    parent_signature_url = serializers.SerializerMethodField()

    class Meta:
        model = Admission
        fields = '__all__'

    def get_full_url(self, file_field):
        """Generate full URL for a file field"""
        if file_field and hasattr(file_field, 'url'):  # ✅ Check if file exists and has URL
            request = self.context.get('request')
            file_url = file_field.url
            # ✅ Convert FieldFile to URL
            if request:
                return request.build_absolute_uri(file_url)  # ✅ Full URL with domain
            return file_url  # Fallback if no request
        return None

    def get_marksheet_url(self, obj):
        return self.get_full_url(obj.marksheet)

    def get_birth_certificate_url(self, obj):
        return self.get_full_url(obj.birth_certificate)

    def get_student_photo_url(self, obj):
        return self.get_full_url(obj.student_photo)

    def get_transfer_certificate_url(self, obj):
        return self.get_full_url(obj.transfer_certificate)

    def get_rte_document_url(self, obj):
        return self.get_full_url(obj.rte_document)

    def get_medical_certificate_url(self, obj):
        return self.get_full_url(obj.medical_certificate)

    def get_student_aadhar_url(self, obj):
        return self.get_full_url(obj.student_aadhar)

    def get_parent_aadhar_url(self, obj):
        return self.get_full_url(obj.parent_aadhar)

    def get_caste_certificate_url(self, obj):
        return self.get_full_url(obj.caste_certificate)

    def get_income_certificate_url(self, obj):
        return self.get_full_url(obj.income_certificate)

    def get_ration_card_url(self, obj):
        return self.get_full_url(obj.ration_card)

    def get_parent_signature_url(self, obj):
        return self.get_full_url(obj.parent_signature)
