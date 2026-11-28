from school_attendance.utils import debug_log  # batch 5
from accounts.utils import audit_kwargs
from rest_framework.permissions import AllowAny
from accounts.utils import OptionalJWTAuthentication

from rest_framework import generics
from school_profile.models import schoolDetails
from .models import ContactUs
from .serializers import ContactUsSerializer
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status


class ContactUsListCreateAPIView(APIView):

    # parser_classes = [MultiPartParser, FormParser] 

    def post(self, request, *args, **kwargs):
        debug_log("data",request.data)
        school_id = request.data.get('school')  
        if not school_id:
            return Response(
                {"error": "school_id is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response(
                {"error": f"School with school_id '{school_id}' not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # If school exists, proceed with ContactUs creation
        serializer = ContactUsSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(**audit_kwargs(request, 'created_by'))
            return Response({
                "msg": "Contact details created successfully",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ContactUsRetrieveUpdateAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    serializer_class = ContactUsSerializer

    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school_id')  # Ensure school_id is in the request body
        contact_us_id = request.data.get('id')  # Optionally, id in the request body for update
        debug_log("data",request.data)
        if not school_id:
            return Response(
                {"error": "school_id is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # If contact_us_id is provided, handle the update (login required)
        if contact_us_id:
            if not request.user or not request.user.is_authenticated:
                return Response({"detail": "Authentication credentials were not provided."},
                                status=status.HTTP_401_UNAUTHORIZED)
            try:
                contact_us = ContactUs.objects.get(id=contact_us_id, school_id=school_id)
            except ContactUs.DoesNotExist:
                return Response(
                    {"error": f"ContactUs record with id '{contact_us_id}' not found for school_id '{school_id}'."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Proceed to update the ContactUs entry
            serializer = self.serializer_class(contact_us, data=request.data, partial=True, context={'request': request})
            if serializer.is_valid():
                serializer.save(**audit_kwargs(request, 'updated_by'))
                return Response({
                    "msg": "Contact details updated successfully",
                    "status": "success",
                    "data": serializer.data
                }, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve all ContactUs entries related to the school_id (if no id is provided for update)
        contact_us_qs = ContactUs.objects.filter(school_id=school_id)

        if not contact_us_qs.exists():
            return Response(
                {"error": f"No ContactUs records found for school_id '{school_id}'."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Serialize the queryset and return the data
        serializer = self.serializer_class(contact_us_qs, many=True, context={'request': request})
        return Response({
            "msg": "Contact details retrieved successfully",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


class UpdateContactDetailsAPIView(APIView):
    """
    Update contact details by school_id only.
    """

    # parser_classes = [MultiPartParser, FormParser] 
    
    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school_id')  # Ensure school_id is in the request body
        if not school_id:
            return Response(
                {"error": "school_id is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Retrieve the ContactUs record using only school_id
        contact_us_instance = ContactUs.objects.filter(school_id=school_id).first()
        if not contact_us_instance:
            return Response(
                {"error": f"ContactUs with school_id '{school_id}' not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Update the contact_us instance using the provided data
        serializer = ContactUsSerializer(contact_us_instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save(**audit_kwargs(request, 'updated_by'))
            return Response({
                "msg": "Contact details updated successfully",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DeleteContactDetailsAPIView(APIView):
    """
    Delete contact details by school_id only.
    """
    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school_id')  # Ensure school_id is in the request body
        if not school_id:
            return Response(
                {"error": "school_id is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Retrieve the ContactUs record using only school_id
        contact_us_instance = ContactUs.objects.filter(school_id=school_id).first()
        if not contact_us_instance:
            return Response(
                {"error": f"ContactUs with school_id '{school_id}' not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Delete the ContactUs entry
        contact_us_instance.delete()
        return Response({
            "msg": "Contact details deleted successfully",
            "status": "success",
            "data": []
        }, status=status.HTTP_200_OK)
