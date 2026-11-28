from accounts.utils import audit_kwargs
from school_profile.models import schoolDetails
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import PhoneNumber
from .serializers import PhoneNumberSerializer, RetrievePhoneNumberSerializer

class PhoneNumberListCreateAPIView(APIView):
    def post(self, request, *args, **kwargs):
        phone_number = request.data.get('phone_number')
        school_id = request.data.get('school_id')

        if not phone_number:
            return Response(
                {"error": "phone_number is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not school_id:
            return Response(
                {"error": "school_id is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(phone_number, str) or len(phone_number) < 10:
            return Response(
                {"error": "Invalid phone_number format."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response(
                {"error": f"School with school_id '{school_id}' not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if PhoneNumber.objects.filter(phone_number=phone_number, school=school).exists():
            return Response(
                {"error": "This phone number already exists for the given school."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = request.data.copy()
        data["school"] = school.id
        serializer = PhoneNumberSerializer(data=data)

        if serializer.is_valid():
            serializer.save(**audit_kwargs(request, 'created_by'))
            return Response({
                "msg": "Phone number stored successfully",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PhoneNumberRetrieveAPIView(APIView):
    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school_id')

        if not school_id:
            return Response(
                {"msg": "school_id is required in the request body.", "status": "error", "data": None},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response(
                {"msg": f"School with school_id '{school_id}' not found.", "status": "error", "data": None},
                status=status.HTTP_404_NOT_FOUND,
            )

        phone_numbers = PhoneNumber.objects.filter(school=school)
        if not phone_numbers.exists():
            return Response(
                {"msg": "No phone numbers found for this school.", "status": "error", "data": None},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = RetrievePhoneNumberSerializer(phone_numbers, many=True)

        return Response({
            "msg": "Phone numbers retrieved successfully.",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


class PhoneNumberUpdateAPIView(APIView):
    def post(self, request, *args, **kwargs):
        phone_id = request.data.get('phone_id')
        phone_number = request.data.get('phone_number')

        if not phone_id:
            return Response(
                {"error": "phone_id is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not phone_number:
            return Response(
                {"error": "phone_number is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(phone_number, str) or len(phone_number) < 10:
            return Response(
                {"error": "Invalid phone_number format."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            phone_record = PhoneNumber.objects.get(id=phone_id)
        except PhoneNumber.DoesNotExist:
            return Response(
                {"error": f"Phone number with id '{phone_id}' not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if PhoneNumber.objects.filter(phone_number=phone_number, school=phone_record.school).exclude(id=phone_id).exists():
            return Response(
                {"error": "This phone number already exists for the given school."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        phone_record.phone_number = phone_number
        for field, user in audit_kwargs(request, 'updated_by').items():
            setattr(phone_record, field, user)
        phone_record.save()
        serializer = PhoneNumberSerializer(phone_record)

        return Response({
            "msg": "Phone number updated successfully",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


class PhoneNumberDeleteAPIView(APIView):
    def post(self, request, *args, **kwargs):
        phone_id = request.data.get('phone_id')

        if not phone_id:
            return Response(
                {"error": "phone_id is required in the request body."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            phone_record = PhoneNumber.objects.get(id=phone_id)
        except PhoneNumber.DoesNotExist:
            return Response(
                {"error": f"Phone number with id '{phone_id}' not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        phone_record.delete()

        return Response({
            "msg": "Phone number deleted successfully",
            "status": "success"
        }, status=status.HTTP_200_OK)