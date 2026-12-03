from school_attendance.utils import debug_log  # batch 5
from rest_framework.permissions import AllowAny
from accounts.utils import OptionalJWTAuthentication
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Admission
from .serializers import AdmissionFormSerializer
from django.conf import settings

class AdmissionFormCreateView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        serializer = AdmissionFormSerializer(data=request.data)

        if serializer.is_valid():
            admission_form = serializer.save()
            return Response(
                {
                    "message": "Admission form submitted successfully.",
                    "status": "success",
                    "data": [
                        {
                            "form_id": admission_form.id,  # Assuming the form has an ID field
                            "Note": "Use this admission form id to track your application status.",
                            "form_details": serializer.data,  # Full form details
                        }
                    ],
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            {
                "message": "Failed to submit admission form.",
                "status": "error",
                "data": [serializer.errors],  
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    

class AdmissionFormRetrieveView(APIView):
    def post(self, request):
        admission_id = request.data.get("id")

        if not admission_id:
            return Response(
                {
                    "message": "Admission ID is required.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            admission_form = Admission.objects.get(id=admission_id)
            serializer = AdmissionFormSerializer(admission_form, context={'request': request})  # ✅ Pass context

            return Response(
                {
                    "message": "Admission form retrieved successfully.",
                    "status": "success",
                    "data": [serializer.data],  # Wrapping data in an array format
                },
                status=status.HTTP_200_OK,
            )

        except Admission.DoesNotExist:
            return Response(
                {
                    "message": "Admission form not found with the provided ID.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        
        
class AdmissionFormUpdateView(APIView):
    def post(self, request):
        debug_log("data in admission",request.data)
        admission_id = request.data.get("id")

        if not admission_id:
            return Response(
                {
                    "message": "Admission ID is required for updating.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            admission_form = Admission.objects.get(id=admission_id)
            serializer = AdmissionFormSerializer(admission_form, data=request.data, partial=True)

            if serializer.is_valid():
                serializer.save()

                return Response(
                    {
                        "message": "Admission form updated successfully.",
                        "status": "success",
                        "data": [serializer.data],  # Wrapping updated data in an array format
                    },
                    status=status.HTTP_200_OK,
                )

            return Response(
                {
                    "message": "Failed to update admission form.",
                    "status": "error",
                    "data": [serializer.errors],  # Errors in an array format
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Admission.DoesNotExist:
            return Response(
                {
                    "message": "Admission form not found with the provided ID.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        

class AdmissionFormDeleteView(APIView):
    def post(self, request):
        admission_id = request.data.get("id")

        if not admission_id:
            return Response(
                {
                    "message": "Admission ID is required for deletion.",
                    "status": "error",
                    "data": [None]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            admission_form = Admission.objects.get(id=admission_id)
            # Batch 8: deleting an admission would also delete the student made from it (and
            # their class history, marks, attendance and fees). Students are never deleted.
            from student_profile.models import StudentProfile
            if StudentProfile.all_objects.filter(admission_form=admission_form).exists():
                return Response(
                    {
                        "message": ("This admission already has a student profile and cannot be deleted. "
                                    "Mark the student as left instead (student_prof/promotion/create/ with LEAVE)."),
                        "status": "error",
                        "data": [None]
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            admission_form.delete()

            return Response(
                {
                    "message": "Admission form deleted successfully.",
                    "status": "success",
                    "data": [None]
                },
                status=status.HTTP_200_OK,
            )

        except Admission.DoesNotExist:
            return Response(
                {
                    "message": "Admission form not found with the provided ID.",
                    "status": "error",
                    "data": [None]
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        
    @staticmethod
    def build_full_urls(data, request):
        """Convert relative media URLs to full URLs with domain"""
        media_url = request.build_absolute_uri(settings.MEDIA_URL)  
        for field in ['marksheet', 'birth_certificate', 'student_photo', 'transfer_certificate',
                      'rte_document', 'medical_certificate', 'student_aadhar', 'parent_aadhar',
                      'caste_certificate', 'income_certificate', 'ration_card', 'parent_signature']:
            if data.get(field): 
                value = data[field]
                # S3 URLs are already absolute; only prefix relative paths.
                data[field + "_url"] = value if str(value).startswith("http") else media_url + value

        return data
    


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Admission
from .serializers import AdmissionFormSerializer

class AdmissionRetrieveBySchoolView(APIView):
    def post(self, request):
        """Retrieve all admissions for a specific school using POST"""
       
        school_id = request.data.get('school_id')

        admissions = Admission.objects.filter(school_id=school_id) 
        serializer = AdmissionFormSerializer(admissions, many=True)
        
        if not admissions.exists():
            return Response(
                {
                    "message": "No admissions found for this school.",
                    "status": "error",
                    "data": [],
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = AdmissionFormSerializer(admissions, many=True)

        return Response(
            {
                "message": "Admissions retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )
