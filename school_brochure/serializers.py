from rest_framework import serializers
from .models import AdmissionBrochure, BrochureFee

# 🔹 Serializer for Admission Brochure Submission
class AdmissionBrochureSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdmissionBrochure
        fields = '__all__'  # Includes all fields from the model

# 🔹 Serializer for Admin Approving/Rejecting Applications
class AdminApprovalSerializer(serializers.Serializer):
    brochure_id = serializers.IntegerField(required=True)
    action = serializers.ChoiceField(choices=[("approve", "approve"), ("reject", "reject")], required=True)
    rejection_reason = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate(self, data):
        """Ensure rejection reason is provided when rejecting an application"""
        if data["action"] == "reject" and not data.get("rejection_reason"):
            raise serializers.ValidationError({"rejection_reason": "Rejection reason is required when rejecting."})
        return data

# 🔹 Serializer for Parent to Check Application Status
class ParentBrochureStatusSerializer(serializers.ModelSerializer):
    rejection_reason = serializers.SerializerMethodField()

    class Meta:
        model = AdmissionBrochure
        fields = ["id", "status", "rejection_reason"]

    def get_rejection_reason(self, obj):
        """Only return rejection reason if status is 'Rejected'"""
        return obj.rejection_reason if obj.status == "Rejected" else None

    
    def get_document_url(self, obj):
        request = self.context.get('request')  # Get request context
        if obj.uploaded_document:  # Check if a document exists
            return request.build_absolute_uri(obj.uploaded_document.url)  # Generate full URL
        return None
    
# ////////////////////////////////////////////////////////////////////////////////////////////////////////

from rest_framework import serializers
from .models import Payment

class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'  # or list fields explicitly if needed



# ////////////////////////////////////////////////////////////////////////////////////////////////////////

class BrochureFeeSerializer(serializers.ModelSerializer):
   
    class Meta:
        model = BrochureFee
        fields =  '__all__'  # or list fields explicitly if needed

# ///////////////////////////////////////////////////////////////////////////////////////////////////////

from rest_framework import serializers
from .models import pf_deductionDetails


class pf_deductionDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model =pf_deductionDetails
        fields = '__all__'

