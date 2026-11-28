from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from bus.models import Driver
from student_profile.models import StudentProfile
from school_class_teacher.models import teacherProfile
from school_profile.models import schoolDetails
from .models import DriverAppUpdate, TeacherAppUpdate
from .serializers import DriverUpdateSerializer, TeacherAppUpdateSerializer


@api_view(['POST'])
def create_app_update(request):
    """
    Create or update a teacher app update entry.
    """
    try:
        school_id = request.data.get('school')

        if not school_id:
            return Response({
                "msg": "School ID is required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Try to get an existing update for this school
        app_update = TeacherAppUpdate.objects.filter(school_id=school_id).last()

        if app_update:
            serializer = TeacherAppUpdateSerializer(app_update, data=request.data, partial=True)
        else:
            serializer = TeacherAppUpdateSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response({
                "msg": "App update saved successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK if app_update else status.HTTP_201_CREATED)

        return Response({
            "msg": "Invalid data.",
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        return Response({
            "msg": str(e),
            "status": "error"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class GetAppUpdateView(APIView):
    """
    Retrieve the latest app update along with the teacher flag and school details.
    """
    def post(self, request):
        try:
            teacher_id = request.data.get("teacher_id")
            school_id = request.data.get("school_id")

            if not teacher_id:
                return Response({
                    "msg": "Teacher ID is required.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_400_BAD_REQUEST)

            if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get the latest app update (assuming version_code is numeric)
            latest_update = TeacherAppUpdate.objects.order_by('-id').first()
            if not latest_update:
                return Response({
                    "msg": "No updates found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Get the teacher flag
            try:
                teacher_profile = teacherProfile.objects.get(id=teacher_id)
                teacher_flag = getattr(teacher_profile, 'flag', None)
                is_active = getattr(teacher_profile, 'is_active', None)               
            except teacherProfile.DoesNotExist:
                return Response({
                    "msg": "Teacher profile not found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Get school details
            try:
                school = schoolDetails.objects.get(id=school_id)
                school_name = getattr(school, 'name', None)
            except schoolDetails.DoesNotExist:
                return Response({
                    "msg": "School not found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Return the response
            return Response({
                "msg": "App update retrieved successfully.",
                "status": "success",
                "data": {
                    "teacher_flag": teacher_flag,
                    "is_active": is_active,
                    "school_name": school_name,
                    "version_code": latest_update.version_code,
                    "is_force_update": latest_update.is_force_update,
                    "clear_cache_version_code": latest_update.clear_cache_version_code,
                    "mandatory_update": latest_update.mandatory_update,
                    "is_under_maintenance": latest_update.is_under_maintenance
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": str(e),
                "status": "error",
                "data": {}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# Student APP

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from student_profile.models import StudentProfile
from school_profile.models import schoolDetails
from .models import StudentAppUpdate
from .serializers import StudentUpdateSerializer


@api_view(['POST'])
def create_student_app_update(request):
    """
    API endpoint to create or update a student app update entry based only on school.
    If an entry with the same school exists, it will be updated.
    """
    school_id = request.data.get("school")

    if not school_id:
        return Response({
            "msg": "School ID is required.",
            "status": "error",
            "data": {}
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        # Find existing entry for the given school only
        existing_entry = StudentAppUpdate.objects.filter(school_id=school_id).first()

        if existing_entry:
            serializer = StudentUpdateSerializer(existing_entry, data=request.data)
        else:
            serializer = StudentUpdateSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response({
                "msg": "Student app update entry saved successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK if existing_entry else status.HTTP_201_CREATED)

        return Response({
            "msg": "Validation failed.",
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        return Response({
            "msg": str(e),
            "status": "error",
            "data": {}
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




class StudentAppUpdateView(APIView):
    """
    Retrieve the latest student app update along with the student flag and school details.
    """
    def post(self, request):
        try:
            student_id = request.data.get("student_id")
            school_id = request.data.get("school_id")

            if not student_id:
                return Response({
                    "msg": "Student ID is required.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_400_BAD_REQUEST)

            if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get the latest app update
            latest_update = StudentAppUpdate.objects.order_by('-id').first()
            if not latest_update:
                return Response({
                    "msg": "No updates found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Get the student flag
            try:
                student_profile = StudentProfile.objects.get(id=student_id)
                student_flag = getattr(student_profile, 'flag', None)
                is_active = getattr(student_profile, 'is_active', None)
            except StudentProfile.DoesNotExist:
                return Response({
                    "msg": "Student profile not found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Get school details
            try:
                school = schoolDetails.objects.get(id=school_id)
                school_name = getattr(school, 'name', None)
            except schoolDetails.DoesNotExist:
                return Response({
                    "msg": "School not found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Return the response
            return Response({
                "msg": "Student app update retrieved successfully.",
                "status": "success",
                "data": {
                    "student_flag": student_flag,
                    "is_active": is_active,
                    "school_name": school_name,
                    "version_code": latest_update.version_code,
                    "is_force_update": latest_update.is_force_update,
                    "clear_cache_version_code": latest_update.clear_cache_version_code,
                    "mandatory_update": latest_update.mandatory_update,
                    "is_under_maintenance": latest_update.is_under_maintenance
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": str(e),
                "status": "error",
                "data": {}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



#  Driver App

@api_view(['POST'])
def create_driver_app_update(request):
    """
    API endpoint to create or update a driver app update entry based only on school.
    If an entry with the same school exists, it will be updated.
    """
    school_id = request.data.get("school")

    if not school_id:
        return Response({
            "msg": "School ID is required.",
            "status": "error",
            "data": {}
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        # Find existing entry for the given school
        existing_entry = DriverAppUpdate.objects.filter(school_id=school_id).first()

        if existing_entry:
            serializer = DriverUpdateSerializer(existing_entry, data=request.data)
        else:
            serializer = DriverUpdateSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response({
                "msg": "Driver app update entry saved successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK if existing_entry else status.HTTP_201_CREATED)

        return Response({
            "msg": "Validation failed.",
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        return Response({
            "msg": str(e),
            "status": "error",
            "data": {}
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class DriverAppUpdateView(APIView):
    """
    Retrieve the latest driver app update along with driver flag and school details.
    """
    def post(self, request):
        try:
            school_id = request.data.get("school_id")
            driver_id = request.data.get("driver_id")  # New field

            if not school_id:
                return Response({
                    "msg": "School ID is required.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_400_BAD_REQUEST)

            if not driver_id:
                return Response({
                    "msg": "Driver ID is required.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get the latest driver app update
            latest_update = DriverAppUpdate.objects.order_by('-id').first()
            if not latest_update:
                return Response({
                    "msg": "No updates found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Get driver flag
            try:
                driver = Driver.objects.get(id=driver_id)
                driver_flag = getattr(driver, 'flag', None)
                is_active = getattr(driver, 'is_active', None)
            except Driver.DoesNotExist:
                return Response({
                    "msg": "Driver not found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Get school details
            try:
                school = schoolDetails.objects.get(id=school_id)
                school_name = getattr(school, 'name', None)
            except schoolDetails.DoesNotExist:
                return Response({
                    "msg": "School not found.",
                    "status": "error",
                    "data": {}
                }, status=status.HTTP_404_NOT_FOUND)

            # Return the response
            return Response({
                "msg": "Driver app update retrieved successfully.",
                "status": "success",
                "data": {
                    "driver_flag": driver_flag,
                    "is_active": is_active,
                    "school_name": school_name,
                    "version_code": latest_update.version_code,
                    "is_force_update": latest_update.is_force_update,
                    "clear_cache_version_code": latest_update.clear_cache_version_code,
                    "mandatory_update": latest_update.mandatory_update,
                    "is_under_maintenance": latest_update.is_under_maintenance
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": str(e),
                "status": "error",
                "data": {}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




# /////////



# views.py
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework.permissions import IsAuthenticated
# from .models import FCMDevice
# from .serializers import FCMDeviceSerializer

# class SaveFCMTokenView(APIView):
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         token = request.data.get('token')
#         if not token:
#             return Response({"msg": "Token is required"}, status=400)

#         # Save or update token
#         FCMDevice.objects.update_or_create(
#             user=request.user,
#             defaults={'token': token}
#         )
#         return Response({"msg": "FCM token saved successfully"})


from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

# Assuming you're using a model named FCMDevice
from .models import FCMDevice  # Replace `your_app` with your actual app name

# @method_decorator(csrf_exempt, name='dispatch')  # Optional: use if you're facing CSRF issues
# class SaveFCMTokenView(APIView):
#     permission_classes = []

#     def post(self, request):
#         try:
#             token = request.data.get('token')
#             if not token:
#                 return Response({"msg": "Token is required"}, status=status.HTTP_400_BAD_REQUEST)

#             FCMDevice.objects.update_or_create(
#                 user=request.user,
#                 defaults={'token': token}
#             )

#             return Response({"msg": "FCM token saved successfully"}, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response(
#                 {"msg": "An error occurred while saving the token", "error": str(e)},
#                 status=status.HTTP_500_INTERNAL_SERVER_ERROR
#             )

@method_decorator(csrf_exempt, name='dispatch')
class SaveFCMTokenView(APIView):
    permission_classes = []  # remove IsAuthenticated if you're not using auth

    def post(self, request):
        try:
            token = request.data.get('token')
            teacher_user_id = request.data.get('teacher_user')
            student_user_id = request.data.get('student_user')

            if not token:
                return Response({"msg": "Token is required"}, status=status.HTTP_400_BAD_REQUEST)

            if teacher_user_id:
                teacher = teacherProfile.objects.get(id=teacher_user_id)
                FCMDevice.objects.update_or_create(
                    teacher_user=teacher,
                    defaults={'token': token}
                )
            elif student_user_id:
                student = StudentProfile.objects.get(id=student_user_id)
                FCMDevice.objects.update_or_create(
                    student_user=student,
                    defaults={'token': token}
                )
            else:
                return Response({"msg": "teacher_user or student_user is required"}, status=status.HTTP_400_BAD_REQUEST)

            return Response({"msg": "FCM token saved successfully"}, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {"msg": "An error occurred while saving the token", "error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

# 