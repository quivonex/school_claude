from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny

from accounts.models import User
from accounts.utils import AuthError, SettingsScopedThrottle, authenticate, issue_tokens, locked_response

from .models import SchoolStaffProfile
from .serializers import SchoolStaffProfileSerializer


# 🔹 Create Staff Profile
class SchoolStaffCreateView(APIView):
    def post(self, request):
        serializer = SchoolStaffProfileSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": True,
                "message": "Staff profile created successfully.",
                "data": serializer.data,
                "error": None
            }, status=status.HTTP_201_CREATED)
        return Response({
            "status": False,
            "message": "Failed to create staff profile.",
            "data": None,
            "error": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


# 🔹 Update Staff Profile
class SchoolStaffUpdateView(APIView):
    def post(self, request):
        staff_id = request.data.get('id')
        if not staff_id:
            return Response({
                "status": False,
                "message": "ID is required for update.",
                "data": None,
                "error": "Missing staff ID."
            }, status=status.HTTP_400_BAD_REQUEST)

        staff = get_object_or_404(SchoolStaffProfile, pk=staff_id)
        serializer = SchoolStaffProfileSerializer(staff, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": True,
                "message": "Staff profile updated successfully.",
                "data": serializer.data,
                "error": None
            }, status=status.HTTP_200_OK)
        return Response({
            "status": False,
            "message": "Failed to update staff profile.",
            "data": None,
            "error": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


# 🔹 Retrieve Single Staff Profile
class SchoolStaffRetrieveOneView(APIView):
    def post(self, request):
        staff_id = request.data.get('id')
        if not staff_id:
            return Response({
                "status": False,
                "message": "ID is required to retrieve staff profile.",
                "data": None,
                "error": "Missing staff ID."
            }, status=status.HTTP_400_BAD_REQUEST)

        staff = get_object_or_404(SchoolStaffProfile, pk=staff_id)
        serializer = SchoolStaffProfileSerializer(staff)
        return Response({
            "status": True,
            "message": "Staff profile retrieved successfully.",
            "data": serializer.data,
            "error": None
        }, status=status.HTTP_200_OK)


# 🔹 Retrieve All Staff Profiles
class SchoolStaffRetrieveAllView(APIView):
    def post(self, request):
        staff_list = SchoolStaffProfile.objects.all()
        serializer = SchoolStaffProfileSerializer(staff_list, many=True)
        return Response({
            "status": True,
            "message": "All staff profiles retrieved successfully.",
            "data": serializer.data,
            "error": None
        }, status=status.HTTP_200_OK)


# 🔹 Staff Login
class SchoolStaffLoginView(APIView):
    """
    Staff login. Authenticates against accounts.User (role=STAFF) and returns
    the same payload as before plus access_token/refresh_token.
    Passwords are now hashed (previously compared as plain text).
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]  # batch 5: 20 login attempts / min per IP
    throttle_scope = 'login'

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response({
                "status": False,
                "message": "Username and password are required.",
                "data": None,
                "error": "Missing credentials."
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = authenticate(username, password, role=User.Role.STAFF)
            staff = SchoolStaffProfile.objects.get(user=user)
        except (AuthError, SchoolStaffProfile.DoesNotExist) as exc:
            if getattr(exc, 'code', None) == AuthError.LOCKED:  # batch 5
                return locked_response(exc)
            code = getattr(exc, 'code', AuthError.USER_NOT_FOUND)
            if code == AuthError.INVALID_PASSWORD:
                return Response({
                    "status": False,
                    "message": "Invalid password.",
                    "data": None,
                    "error": "Incorrect password."
                }, status=status.HTTP_401_UNAUTHORIZED)
            if code == AuthError.INACTIVE:
                return Response({
                    "status": False,
                    "message": "Account is disabled.",
                    "data": None,
                    "error": "Inactive account."
                }, status=status.HTTP_403_FORBIDDEN)
            return Response({
                "status": False,
                "message": "Invalid username.",
                "data": None,
                "error": "Username does not exist."
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = SchoolStaffProfileSerializer(staff)
        tokens = issue_tokens(user)
        return Response({
            "status": True,
            "message": "Login successful.",
            "data": serializer.data,
            "access_token": tokens["access_token"],
            "refresh_token": tokens["refresh_token"],
            "error": None
        }, status=status.HTTP_200_OK)
