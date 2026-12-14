from school_attendance.utils import debug_log, safe_error  # batch 5
from accounts.utils import IsSuperAdmin
from rest_framework.permissions import AllowAny
from accounts.utils import OptionalJWTAuthentication
from django.forms import ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import render
from django.contrib.auth.hashers import check_password,make_password
from rest_framework.permissions import IsAuthenticated
# from student_profile.models import StudentProfile
from student_profile.models import StudentProfile
from superuser.firebase_utils import send_push_notification
from update_app.models import FCMDevice
from school_class_teacher.models import teacherProfile
from school_profile.filters import apply_filters
from .models import AdminProfile, schoolDetails
from rest_framework.permissions import AllowAny
from accounts.models import User
from accounts.utils import AuthError, SettingsScopedThrottle, authenticate, issue_tokens, locked_response 
from .serializers import AdminProfileSerializer, schoolDetailsSerializer, NoticeSerializer
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
# views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Trust
from .serializers import TrustSerializer
from rest_framework.parsers import MultiPartParser, FormParser

class TrustCreateAPIView(APIView):
    # parser_classes = (MultiPartParser, FormParser)

    def post(self, request):
        serializer = TrustSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'Trust created successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            'msg': 'Validation failed',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    

class TrustUpdateAPIView(APIView):
    # parser_classes = (MultiPartParser, FormParser)

    def post(self, request):
        trust_id = request.data.get('id')
        if not trust_id:
            return Response({'msg': 'Trust ID is required', 'status': 'error'}, status=400)

        try:
            trust = Trust.objects.get(pk=trust_id)
        except Trust.DoesNotExist:
            return Response({'msg': 'Trust not found', 'status': 'error'}, status=404)

        serializer = TrustSerializer(trust, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'Trust updated successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            'msg': 'Validation failed',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

class TrustListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        trusts = Trust.objects.filter(
            is_active=True,
            flag=False
        ).order_by('name')

        serializer = TrustSerializer(trusts, many=True)

        return Response({
            'msg': 'Trust list retrieved successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

class TrustRetrieveAPIView(APIView):
    def post(self, request):
        trust_id = request.data.get('id')
        if not trust_id:
            return Response({'msg': 'Trust ID is required', 'status': 'error'}, status=400)

        try:
            trust = Trust.objects.get(pk=trust_id)
            serializer = TrustSerializer(trust, context={'request': request})

            return Response({
                'msg': 'Trust details retrieved successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        except Trust.DoesNotExist:
            return Response({
                'msg': 'Trust not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)



# class schoolMasterCreateAPIView(APIView):
#     # parser_classes = (MultiPartParser, FormParser)
#     def post(self, request):
#         # Check if there's an existing CompanyMaster record
#         school_master = schoolDetails.objects.first()

#         if school_master:
#             # If a record exists, update it
#             serializer = schoolDetailsSerializer(
#                 school_master, data=request.data, partial=True,context={'request': request})
#             if serializer.is_valid():
#                 serializer.save()
#                 response_data = {
#                 'msg': 'school profile Updated successfully',
#                 'status': 'success',
#                 'data':[serializer.data]
#                 }
#                 return Response(response_data, status=status.HTTP_200_OK)
                
#             else:
#                 return Response(
#                     {
#                         'msg': 'Validation failed',
#                         'status': 'error',
#                         'errors': [serializer.errors]
#                     },
#                     status=status.HTTP_400_BAD_REQUEST,
#                 )
#         else:
#             # If no record exists, create a new one
#             serializer = schoolDetailsSerializer(data=request.data, context={'request': request})
#             if serializer.is_valid():
#                 serializer.save()
#                 response_data = {
#                 'msg': 'school profile Created successfully',
#                 'status': 'success',
#                 'data':[serializer.data]
#                 }
#                 return Response(response_data, status=status.HTTP_200_OK)                
#             else:
#                 return Response(
#                     {
#                         'msg': 'Validation failed',
#                         'status': 'error',
#                         'errors': [serializer.errors]
#                     },
#                     status=status.HTTP_400_BAD_REQUEST,
#                 )


class schoolMasterCreateAPIView(APIView):
        # parser_classes = (MultiPartParser, FormParser)
        def post(self, request):
        
            
                # If no record exists, create a new one
                serializer = schoolDetailsSerializer(data=request.data, context={'request': request})
                if serializer.is_valid():
                    serializer.save()
                    response_data = {
                    'msg': 'school profile Created successfully',
                    'status': 'success',
                    'data':[serializer.data]
                    }
                    return Response(response_data, status=status.HTTP_200_OK)                
                else:
                    return Response(
                        {
                            'msg': 'Validation failed',
                            'status': 'error',
                            'errors': [serializer.errors]
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )


class SchoolMasterRetrieveAPIView(APIView):
    def post(self, request, *args, **kwargs):
        school_id = request.data.get('id')
    
        debug_log("data",request.data)
        if not school_id:
            return Response(
                {
                    'msg': 'ID is required',
                    'status': 'error',
                    'errors': ['Please provide the school ID in the request body']
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            school_master = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response(
                {
                    'msg': 'School profile not found',
                    'status': 'error',
                    'errors': ['School profile with the provided ID does not exist']
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Pass the request context to the serializer
        serializer = schoolDetailsSerializer(school_master, context={'request': request})

        response_data = {
            'msg': 'School profile retrieved successfully',
            'status': 'success',
            'data': [serializer.data]
        }

        return Response(response_data, status=status.HTTP_200_OK)
    


class SchoolDetailsUpdateByIdAPIView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        school_id = request.data.get('id')

        if not school_id:
            return Response({
                'msg': 'School ID is required in the request body',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(pk=school_id)
        except schoolDetails.DoesNotExist:
            return Response({
                'msg': 'School not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = schoolDetailsSerializer(
            school, data=request.data, partial=True, context={'request': request}
        )

        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'School profile updated successfully',
                'status': 'success',
                'data': [serializer.data]
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                'msg': 'Validation failed',
                'status': 'error',
                'errors': [serializer.errors]
            }, status=status.HTTP_400_BAD_REQUEST)



class SchoolDetailsListView(APIView):
    def post(self, request):
        schools = schoolDetails.objects.all()
        serializer = schoolDetailsSerializer(schools, many=True)
        return Response({
            "status": True,
            "message": "All schools retrieved successfully",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


    #--------------------------------Admin Profile----------------------------------------------#
     

class CreateAdminProfileView(APIView):
    permission_classes = [IsSuperAdmin]  # batch 2: only super admins create school admins

    def post(self, request):
        # Ensure that the required fields are included in the request data
        serializer = AdminProfileSerializer(data=request.data)

        # Check if the serializer data is valid
        if serializer.is_valid():
            # Save the valid data, which triggers the create method in the serializer
            serializer.save()  # This will invoke the 'create' method from AdminProfileSerializer

            return Response({
                'msg': 'Admin Profile Created successfully',
                'status': 'success',
                'data': serializer.data  # Return the serialized data of the created profile
            }, status=status.HTTP_201_CREATED)  # HTTP status code 201 for successful creation

        # If validation failed, return errors
        return Response({
            'msg': 'Validation failed',
            'status': 'error',
            'errors': serializer.errors  # Include validation errors in the response
        }, status=status.HTTP_400_BAD_REQUEST)  # HTTP status code 400 for bad request

        

class AdminProfileRetrieveAPIView(APIView):
    def post(self, request, *args, **kwargs):
        # Retrieve admin_id and school_id from the request body
        admin_id = request.data.get('id')
        school_id = request.data.get('school_id')

        # Check if both admin_id and school_id are provided
        if not admin_id or not school_id:
            return Response(
                {
                    'msg': 'Admin ID and School ID are required',
                    'status': 'error',
                    'errors': ['Please provide both admin ID and school ID in the request body']
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Retrieve the admin profile based on admin_id
            admin_profile = AdminProfile.objects.get(id=admin_id)

            # Check if the admin's school matches the provided school_id
            if admin_profile.school.id != school_id:
                return Response(
                    {
                        'msg': 'School ID mismatch',
                        'status': 'error',
                        'errors': ['The provided school ID does not match the admin profile']
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        
        except AdminProfile.DoesNotExist:
            return Response(
                {
                    'msg': 'Admin profile not found',
                    'status': 'error',
                    'errors': ['Admin profile with the provided ID does not exist']
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            # General error handling for unexpected issues
            return Response(
                {
                    'msg': 'An unexpected error occurred',
                    'status': 'error',
                    'errors': [safe_error(e)]
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Pass the request context to the serializer
        serializer = AdminProfileSerializer(admin_profile, context={'request': request})

        response_data = {
            'msg': 'Admin profile retrieved successfully',
            'status': 'success',
            'data': [serializer.data]
        }

        return Response(response_data, status=status.HTTP_200_OK)


class LoginView(APIView):
    """
    School admin login. Authenticates against accounts.User (role=ADMIN)
    and returns the same payload as before plus access_token/refresh_token.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]  # batch 5: 20 login attempts / min per IP
    throttle_scope = 'login'

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        # Check if username is provided
        if not username:
            return Response({
                'msg': 'Username is required.',
                'status': 'error',
                'data': []
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check if password is provided
        if not password:
            return Response({
                'msg': 'Password is required.',
                'status': 'error',
                'data': []
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = authenticate(username, password, role=User.Role.ADMIN)
        except AuthError as exc:
            if exc.code == AuthError.LOCKED:  # batch 5
                return locked_response(exc)
            if exc.code == AuthError.USER_NOT_FOUND:
                return Response({
                    'msg': 'Invalid username. Admin profile not found.',
                    'status': 'error',
                    'data': []
                }, status=status.HTTP_404_NOT_FOUND)
            if exc.code == AuthError.INACTIVE:
                return Response({
                    'msg': 'Admin account is disabled.',
                    'status': 'error',
                    'data': []
                }, status=status.HTTP_403_FORBIDDEN)
            return Response({
                'msg': 'Invalid password.',
                'status': 'error',
                'data': []
            }, status=status.HTTP_401_UNAUTHORIZED)

        admin = AdminProfile.objects.select_related('school').get(pk=user.pk)
        tokens = issue_tokens(admin)

        # Access the school related to this admin
        school_id = admin.school.id if admin.school else None
        school_name = admin.school.school_name if admin.school else "No school assigned"

        return Response({
            'msg': 'Login successful.',
            'status': 'success',
            'data': [{
                'id': admin.id,
                'school_id': school_id,
                'school_name': school_name,
                'username': admin.username,
                "role": "Admin",
                'access_token': tokens['access_token'],
                'refresh_token': tokens['refresh_token'],
            }]
        }, status=status.HTTP_200_OK)



class AdminProfileFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(AdminProfile, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = AdminProfileSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import AdminProfile
from .serializers import AdminProfileSerializer

class AdminProfilePostUpdateView(APIView):
    def post(self, request, *args, **kwargs):
        admin_id = request.data.get('id')  # Must send ID in the POST body
        if not admin_id:
            return Response({"error": "Admin ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Batch 2: a super admin may update any admin, an admin only themselves.
        if request.user.role != 'SUPERADMIN' and str(request.user.id) != str(admin_id):
            return Response({"error": "You can only update your own admin profile."},
                            status=status.HTTP_403_FORBIDDEN)

        try:
            admin = AdminProfile.objects.get(id=admin_id)
        except AdminProfile.DoesNotExist:
            return Response({"error": "AdminProfile not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdminProfileSerializer(admin, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "AdminProfile updated successfully", "data": serializer.data}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Notice
from .serializers import NoticeSerializer
from django.shortcuts import get_object_or_404

# class NoticeCreateView(APIView):
#     def post(self, request):
#         print("request.data",request.data)
#         audience=request.data.get('audience')
#         students = request.data.get('students', [])
#         teachers = request.data.get('teachers', [])
#         school_id=request.data.get('school')

#         if(audience=='SelectedTeachers'):
#             if len(teachers) == 0:
#         # handle the case where no teachers are selected
#                 return Response({"msg": "No teachers selected", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)
            
#         if(audience=='SelectedStudents'):
#             if len(students) == 0:
#         # handle the case where no teachers are selected
#                 return Response({"msg": "No students selected", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)
            
#         serializer = NoticeSerializer(data=request.data, context={'request': request})
#         if serializer.is_valid():
#             serializer.save()


#             # ////////////////////   Notification To selected Teachera //////////////
#             # //////////////////////////////////////////////////////////////////////


#             # Assuming `teachers` is a list of teacherProfile instances or IDs
#             teacher_ids = [t.id if hasattr(t, 'id') else t for t in teachers]

#             # Fetch all devices in one query
#             devices = FCMDevice.objects.filter(teacher_user_id__in=teacher_ids)

#             # Create a map for quick lookup
#             device_map = {device.teacher_user_id: device.token for device in devices}

#             for t_id in teacher_ids:
#                 token = device_map.get(t_id)
#                 if token:
#                     title = "New notice"
#                     body = "This is a new notice."
#                     send_push_notification(token, title, body)
#                 else:
#                     print(f"No FCM token found for teacher ID {t_id}")

#             # ////////////////////   Notification To selected Students //////////////
#             # //////////////////////////////////////////////////////////////////////

#             # Assuming `students` is a list of StudentProfile objects or their IDs
#             student_ids = [s.id if hasattr(s, 'id') else s for s in students]
            
#             print("students",student_ids)
#             # Fetch all devices in one query
#             devices = FCMDevice.objects.filter(student_user_id__in=student_ids)
#             devices = FCMDevice.objects.filter(student_user_id__in=student_ids)
#             device_map = {device.student_user_id: device.token for device in devices}

#             # Create a mapping for quick lookup
#             # device_map = {device.student_user: device.token for device in devices}

#             for s_id in student_ids:
#                 token = device_map.get(s_id)
#                 if token:
#                     title = "Hello Student: New notice"
#                     body = "This is a new notice."
#                     send_push_notification(token, title, body)
#                 else:
#                     print(f"No FCM token found for student ID {s_id}")

#   # ////////////////////   Notification To all Teachers //////////////////
#   # //////////////////////////////////////////////////////////////////////

#             Teachers=teacherProfile.objects.filter(school_id=school_id)
#             if audience == 'Teachers' or 'All':
#                 teacher_ids = [t.id for t in Teachers]

#                 # Get all teacher devices in one query
#                 devices = FCMDevice.objects.filter(teacher_user_id__in=teacher_ids)

#                 # Optional: create a map if needed
#                 for device in devices:
#                     token = device.token
#                     title = "Hello Teacher: New Notice"
#                     body = "This is a new notice."
#                     send_push_notification(token, title, body)
        

#   # ////////////////////   Notification To all Students //////////////////
#   # //////////////////////////////////////////////////////////////////////
  

#             Students=StudentProfile.objects.filter(school_id=school_id)       
#             if audience == 'Students' or 'All':
#                 student_ids = [t.id for t in Students]

#                 # Get all teacher devices in one query
#                 devices = FCMDevice.objects.filter(stundent_user_id__in=student_ids)

#                 # Optional: create a map if needed
#                 for device in devices:
#                     token = device.token
#                     title = "Hello Teacher: New Notice"
#                     body = "This is a new notice."
#                     send_push_notification(token, title, body)

#             return Response({
#                 "status": True,
#                 "message": "Notice created successfully",
#                 "data": serializer.data
#             }, status=status.HTTP_201_CREATED)
#         return Response({
#             "status": False,
#             "message": "Validation failed",
#             "error": serializer.errors
#         }, status=status.HTTP_400_BAD_REQUEST)

class NoticeCreateView(APIView):
    def post(self, request):
        debug_log("request.data", request.data)
        audience = request.data.get('audience')
        students = request.data.get('students', [])
        teachers = request.data.get('teachers', [])
        school_id = request.data.get('school')

        # Validate selected audience
        if audience == 'SelectedTeachers' and not teachers:
            return Response({"msg": "No teachers selected", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        if audience == 'SelectedStudents' and not students:
            return Response({"msg": "No students selected", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = NoticeSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()

            # ============================
            # Notify Selected Teachers
            # ============================
            if audience == 'SelectedTeachers':
                # teacher_ids = [t['id'] if isinstance(t, dict) else t for t in teachers]
                teacher_ids = [int(t['id']) if isinstance(t, dict) else int(t) for t in teachers]
                debug_log("teacher_ids",teacher_ids)
                devices = FCMDevice.objects.filter(teacher_user_id__in=teacher_ids)
                device_map = {device.teacher_user_id: device.token for device in devices}

                for t_id in teacher_ids:
                    token = device_map.get(t_id)
                    if token:
                        send_push_notification(token, "New notice", "This is a new notice.")
                    else:
                        debug_log(f"No FCM token found for teacher ID {t_id}")

            # ============================
            # Notify Selected Students
            # ============================
            if audience == 'SelectedStudents':
                student_ids = [s['id'] if isinstance(s, dict) else s for s in students]
                devices = FCMDevice.objects.filter(student_user_id__in=student_ids)
                device_map = {device.student_user_id: device.token for device in devices}

                for s_id in student_ids:
                    token = device_map.get(s_id)
                    if token:
                        send_push_notification(token, "Hello Student: New notice", "This is a new notice.")
                    else:
                        debug_log(f"No FCM token found for student ID {s_id}")

            # ============================
            # Notify All Teachers
            # ============================
            if audience in ['Teachers', 'All']:
                teacher_ids = teacherProfile.objects.filter(school_id=school_id).values_list('id', flat=True)
                devices = FCMDevice.objects.filter(teacher_user_id__in=teacher_ids)

                for device in devices:
                    send_push_notification(device.token, "Hello Teacher: New Notice", "This is a new notice.")

            # ============================
            # Notify All Students
            # ============================
            if audience in ['Students', 'All']:
                student_ids = StudentProfile.objects.filter(school_id=school_id).values_list('id', flat=True)
                devices = FCMDevice.objects.filter(student_user_id__in=student_ids)

                for device in devices:
                    send_push_notification(device.token, "Hello Student: New Notice", "This is a new notice.")

            return Response({
                "status": True,
                "message": "Notice created successfully",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            "status": False,
            "message": "Validation failed",
            "error": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


from django.db import models

class NoticeUpdateView(APIView):
    def post(self, request):
        notice_id = request.data.get("id")
        debug_log("data",request.data)
        audience = request.data.get('audience')
        students = request.data.get('students', [])
        teachers = request.data.get('teachers', [])
        school_id = request.data.get('school')

        # Validate selected audience
        if audience == 'SelectedTeachers' and not teachers:
            return Response({"msg": "No teachers selected", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        if audience == 'SelectedStudents' and not students:
            return Response({"msg": "No students selected", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = NoticeSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()

            # ============================
            # Notify Selected Teachers
            # ============================
            if isinstance(teachers, str):
                # If it’s a comma-separated string like '12,13'
                teachers = teachers.split(',')
            elif not isinstance(teachers, list):
                # Wrap single non-list values in a list
                teachers = [teachers]
            if audience == 'SelectedTeachers':
                # teacher_ids = [t['id'] if isinstance(t, dict) else t for t in teachers]
                teacher_ids = [int(t['id']) if isinstance(t, dict) else int(t) for t in teachers]
                debug_log("teacher_ids",teacher_ids)
                devices = FCMDevice.objects.filter(teacher_user_id__in=teacher_ids)
                device_map = {device.teacher_user_id: device.token for device in devices}

                for t_id in teacher_ids:
                    token = device_map.get(t_id)
                    if token:
                        send_push_notification(token, "New notice", "This is a new notice.")
                    else:
                        debug_log(f"No FCM token found for teacher ID {t_id}")

            # ============================
            # Notify Selected Students
            # ============================
            if isinstance(students, str):
                # If it’s a comma-separated string like '12,13'
                students = students.split(',')
            elif not isinstance(students, list):
                # Wrap single non-list values in a list
                students = [students]
            if audience == 'SelectedStudents':
               
                # student_ids = [s['id'] if isinstance(s, dict) else s for s in students]
                student_ids = [int(s['id']) if isinstance(s, dict) else int(s) for s in students]

                debug_log("students",student_ids)
                
                devices = FCMDevice.objects.filter(student_user_id__in=student_ids)
                device_map = {device.student_user_id: device.token for device in devices}

                for s_id in student_ids:
                    token = device_map.get(s_id)
                    if token:
                        send_push_notification(token, "Hello Student: New notice", "This is a new notice.")
                    else:
                        debug_log(f"No FCM token found for student ID {s_id}")

            # ============================
            # Notify All Teachers
            # ============================
            if audience in ['Teachers', 'All']:
                teacher_ids = teacherProfile.objects.filter(school_id=school_id).values_list('id', flat=True)
                devices = FCMDevice.objects.filter(teacher_user_id__in=teacher_ids)

                for device in devices:
                    send_push_notification(device.token, "Hello Teacher: New Notice", "This is a new notice.")

            # ============================
            # Notify All Students
            # ============================
            if audience in ['Students', 'All']:
                student_ids = StudentProfile.objects.filter(school_id=school_id).values_list('id', flat=True)
                devices = FCMDevice.objects.filter(student_user_id__in=student_ids)

                for device in devices:
                    send_push_notification(device.token, "Hello Student: New Notice", "This is a new notice.")


        if not notice_id:
            return Response({
                "status": False,
                "message": "ID is required",
                "error": {"id": ["This field is required."]}
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            notice = Notice.objects.get(id=notice_id, is_active=True)
        except Notice.DoesNotExist:
            return Response({
                "status": False,
                "message": "Notice not found or inactive",
                "error": {"id": ["Invalid ID"]}
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = NoticeSerializer(notice, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": True,
                "message": "Notice updated successfully",
                "data": serializer.data
            })
        return Response({
            "status": False,
            "message": "Validation failed",
            "error": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class NoticeRetrieveByIdView(APIView):
    def post(self, request):
        notice_id = request.data.get("id")
        if not notice_id:
            return Response({
                "status": False,
                "message": "ID is required",
                "error": {"id": ["This field is required."]}
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            notice = Notice.objects.get(id=notice_id, is_active=True)
        except Notice.DoesNotExist:
            return Response({
                "status": False,
                "message": "Notice not found or inactive",
                "error": {"id": ["Invalid ID"]}
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = NoticeSerializer(notice, context={'request': request})
        return Response({
            "status": True,
            "message": "Notice retrieved successfully",
            "data": serializer.data
        })


class NoticeListView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)
        
        notices = Notice.objects.filter(is_active=True,school_id=school_id).order_by("-created_at")
        serializer = NoticeSerializer(notices, many=True, context={'request': request})
        return Response({
            "status": True,
            "message": "Notice list retrieved successfully",
            "data": serializer.data
        })

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Notice
from .serializers import NoticeSerializer

class NoticeByAudienceView(APIView):
    def post(self, request):
        audience = request.data.get('audience')

        if not audience:
            return Response({
                "status": False,
                "message": "Audience field is required.",
                "data": None,
                "error": "Missing audience"
            }, status=status.HTTP_400_BAD_REQUEST)

        # If 'All', include all notices intended for all + those targeted at the specific audience
        if audience == 'All':
            notices = Notice.objects.filter(audience='All', is_active=True, flag=True)
        else:
            notices = Notice.objects.filter(
                models.Q(audience='All') | models.Q(audience=audience),
                is_active=True,
                flag=True
            ).order_by('-created_at')

        serializer = NoticeSerializer(notices, many=True)
        return Response({
            "status": True,
            "message": f"Notices retrieved for {audience}",
            "data": serializer.data,
            "error": None
        }, status=status.HTTP_200_OK)



class NoticeFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters notice:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Notice, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = NoticeSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q
from .models import Notice
from .serializers import NoticeSerializer

class NoticeByMemberPostView(APIView):
    def post(self, request):
        student_id = request.data.get('student_id')
        teacher_id = request.data.get('teacher_id')

        if student_id:
            notices = Notice.objects.filter(
                is_active=True
            ).filter(
                Q(audience='All') |
                Q(audience='Students') |
                Q(audience='SelectedStudents', students__id=student_id)
            ).distinct()

        elif teacher_id:
            notices = Notice.objects.filter(
                is_active=True
            ).filter(
                Q(audience='All') |
                Q(audience='Teachers') |
                Q(audience='SelectedTeachers', teachers__id=teacher_id)
            ).distinct()
        else:
            return Response(
                {"error": "Either 'student_id' or 'teacher_id' must be provided."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = NoticeSerializer(notices, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from .models import RoleTabAccess
from .serializers import RoleTabAccessSerializer


class RoleTabAccessCreateUpdateView(APIView):
    def post(self, request):
        role = request.data.get('role')
        allowed_tabs = request.data.get('allowed_tabs')

        if not role or not isinstance(allowed_tabs, list):
            return Response({
                "status": False,
                "message": "Role and a list of allowed_tabs are required.",
                "data": None,
                "error": "Invalid input"
            }, status=status.HTTP_400_BAD_REQUEST)

        instance, created = RoleTabAccess.objects.get_or_create(role=role)
        serializer = RoleTabAccessSerializer(instance, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": True,
                "message": "Created successfully" if created else "Updated successfully",
                "data": serializer.data,
                "error": None
            }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

        return Response({
            "status": False,
            "message": "Validation failed",
            "data": None,
            "error": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import RoleTabAccess
from .serializers import RoleTabAccessSerializer

class RoleTabAccessRetrieveView(APIView):
    def post(self, request):
        role = request.data.get('role')

        if not role:
            return Response({
                "status": False,
                "message": "Role is required.",
                "data": None,
                "error": "Missing 'role' in request"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            access = RoleTabAccess.objects.get(role=role)
            serializer = RoleTabAccessSerializer(access)
            return Response({
                "status": True,
                "message": "Role access retrieved successfully.",
                "data": serializer.data,
                "error": None
            }, status=status.HTTP_200_OK)
        except RoleTabAccess.DoesNotExist:
            return Response({
                "status": False,
                "message": "Role not found.",
                "data": None,
                "error": "No data for given role"
            }, status=status.HTTP_404_NOT_FOUND)




class SchoolFilterView(APIView): 
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(schoolDetails, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = schoolDetailsSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)



# ////////////////////////////////////////////////////////////



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Visitor
from .serializers import VisitorSerializer
from datetime import datetime



class VisitorCreateView(APIView):
    def post(self, request):
        debug_log("data visitor",request.data)
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        serializer = VisitorSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'message': 'Visitor created successfully',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            'message': 'Validation failed',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class VisitorUpdateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        visitor_id = request.data.get('id')
        if not visitor_id:
            return Response({
                'message': 'Visitor ID is required for update'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            visitor = Visitor.objects.get(id=visitor_id)
        except Visitor.DoesNotExist:
            return Response({
                'message': 'Visitor not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = VisitorSerializer(visitor, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'message': 'Visitor updated successfully',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            'message': 'Validation failed',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class VisitorRetrieveView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        visitor_id = request.data.get('id')
        if not visitor_id:
            return Response({
                'message': 'Visitor ID is required for retrieval'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            visitor = Visitor.objects.get(id=visitor_id)
        except Visitor.DoesNotExist:
            return Response({
                'message': 'Visitor not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = VisitorSerializer(visitor)
        return Response({
            'message': 'Visitor retrieved successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


class VisitorListView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        # month = request.data.get('month')
        # year = request.data.get('year')

        # if not month or not year:
        #     return Response({
        #         'message': 'Month and Year are required'
        #     }, status=status.HTTP_400_BAD_REQUEST)

        # try:
        #     month = int(month)
        #     year = int(year)
        # except ValueError:
        #     return Response({
        #         'message': 'Month and Year must be integers'
        #     }, status=status.HTTP_400_BAD_REQUEST)

        visitors = Visitor.objects.filter(school_id=school_id,
            # visit_date__year=year,
            # visit_date__month=month
        ).order_by('-visit_date')

        serializer = VisitorSerializer(visitors, many=True)
        return Response({
            'message': 'Visitors retrieved successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    


class VisitorFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Visitor, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = VisitorSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)



#########################################################################

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import StaffTour, schoolDetails
from .serializers import StaffTourSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from school_profile.models import schoolDetails
from school_class_teacher.models import teacherProfile
from .serializers import StaffTourSerializer
from .models import StaffTour


class StaffTourCreateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        teacher_id = request.data.get("teacher")
        if not teacher_id:
            return Response({"error": "Teacher ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            teacher_instance = teacherProfile.objects.get(id=teacher_id)
        except teacherProfile.DoesNotExist:
            return Response({"error": "Invalid Teacher ID"}, status=status.HTTP_404_NOT_FOUND)

        # Replace raw IDs with actual instances
        data = request.data.copy()
        data["school"] = school_instance.id
        data["teacher"] = teacher_instance.id

        serializer = StaffTourSerializer(data=data)
        if serializer.is_valid():
            serializer.save(school=school_instance, teacher=teacher_instance)
            return Response({
                'message': 'Staff tour created successfully',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            'message': 'Validation failed',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

class StaffTourUpdateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        teacher_id = request.data.get("teacher")
        if not teacher_id:
            return Response({"error": "Teacher ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            teacher_instance = teacherProfile.objects.get(id=teacher_id)
        except teacherProfile.DoesNotExist:
            return Response({"error": "Invalid Teacher ID"}, status=status.HTTP_404_NOT_FOUND)

        tour_id = request.data.get('id')
        if not tour_id:
            return Response({
                'message': 'Tour ID is required for update'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            tour = StaffTour.objects.get(id=tour_id)
        except StaffTour.DoesNotExist:
            return Response({
                'message': 'Staff tour not found'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = StaffTourSerializer(tour, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'message': 'Staff tour updated successfully',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            'message': 'Validation failed',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class StaffTourRetrieveView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        # teacher_id = request.data.get("teacher")
        # if not teacher_id:
        #     return Response({"error": "Teacher ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        # try:
        #     teacher_instance = teacherProfile.objects.get(id=teacher_id)
        # except teacherProfile.DoesNotExist:
        #     return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        tour_id = request.data.get('id')
        if not tour_id:
            return Response({
                'message': 'Tour ID is required for retrieval'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            tour = StaffTour.objects.get(id=tour_id)
        except StaffTour.DoesNotExist:
            return Response({
                'message': 'Staff tour not found'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = StaffTourSerializer(tour)
        return Response({
            'message': 'Staff tour retrieved successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


class StaffTourListView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)



        tours = StaffTour.objects.filter(school_id=school_id,
          
        ).order_by('-tour_date')

        serializer = StaffTourSerializer(tours, many=True)
        return Response({
            'message': 'Staff tours retrieved successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

# 


class StaffTourLisByTeachertView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        teacher_id = request.data.get("teacher")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)



        tours = StaffTour.objects.filter(school_id=school_id,
                                         teacher_id=teacher_id
          
        ).order_by('-tour_date')

        serializer = StaffTourSerializer(tours, many=True)
        return Response({
            'message': 'Staff tours retrieved successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)



class TourFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(StaffTour, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = StaffTourSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)






# /////////////////////////////////////////////////////////////////////////////////




from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import DonationRegister, schoolDetails
from .serializers import DonationRegisterSerializer

# Create Donation Entry
class DonationCreateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        serializer = DonationRegisterSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'message': 'Donation entry created successfully',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            'message': 'Validation failed',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

# Update Donation Entry
class DonationUpdateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        donation_id = request.data.get('id')
        if not donation_id:
            return Response({
                'message': 'Donation ID is required for update'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            donation = DonationRegister.objects.get(id=donation_id)
        except DonationRegister.DoesNotExist:
            return Response({
                'message': 'Donation entry not found'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = DonationRegisterSerializer(donation, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'message': 'Donation entry updated successfully',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            'message': 'Validation failed',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

# Retrieve Single Donation Entry
class DonationRetrieveView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        donation_id = request.data.get('id')
        if not donation_id:
            return Response({
                'message': 'Donation ID is required for retrieval'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            donation = DonationRegister.objects.get(id=donation_id)
        except DonationRegister.DoesNotExist:
            return Response({
                'message': 'Donation entry not found'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = DonationRegisterSerializer(donation)
        return Response({
            'message': 'Donation entry retrieved successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

# List All Donations by Month and Year
class DonationListView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        donations = DonationRegister.objects.filter(
            school_id=school_id
        ).order_by('-donation_date')

        serializer = DonationRegisterSerializer(donations, many=True)
        return Response({
            'message': 'Donation records retrieved successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)




# //////////////////////////////////////////////////////////////////////////////////




from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TimeMaster, BreakTime, Period, schoolDetails
from .serializers import TimeMasterSerializer, BreakTimeSerializer, PeriodSerializer


# class TimeMasterCreateView(APIView):
#     def post(self, request):
#         print("data in time master",request.data)
#         school_id = request.data.get("school")
#         if not school_id:
#             return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
#         try:
#             school_instance = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

#         serializer = TimeMasterSerializer(data=request.data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response({'message': 'TimeMaster created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TimeMasterCreateView(APIView):
    def post(self, request):
        debug_log("Data in TimeMaster:", request.data)

        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required."}, status=status.HTTP_400_BAD_REQUEST)

        # Validate school existence
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID."}, status=status.HTTP_404_NOT_FOUND)

        serializer = TimeMasterSerializer(data=request.data)
        if serializer.is_valid():
            # Save with validated school foreign key (optional if passed in request)
            serializer.save(school=school_instance)
            return Response({
                "message": "TimeMaster created successfully.",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({"error": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


        
class BreakTimeCreateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        serializer = BreakTimeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'BreakTime created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PeriodCreateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        serializer = PeriodSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Period created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TimeMaster
from .serializers import TimeMasterSerializer  # You should have a serializer for TimeMaster

class TimeMasterByWeekdayView(APIView):
    def post(self, request):
        try:
            weekday = request.data.get('weekday')
            school_id = request.data.get('school')

            if not weekday:
                return Response({
                    "msg": "weekday is required (e.g., MON, TUE, etc.)",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            if not school_id:
                return Response({
                    "msg": "school_id is required",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            time_masters = TimeMaster.objects.filter(weekday=weekday.upper(), school_id=school_id, is_active=True)
            serializer = TimeMasterSerializer(time_masters, many=True)

            return Response({
                "msg": "TimeMaster records fetched successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An unexpected error occurred.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TimeMaster

class PeriodsByWeekdayView(APIView):
    def post(self, request):
        try:
            weekday = request.data.get('weekday')
            school_id = request.data.get('school')

            if not weekday or not school_id:
                return Response({
                    "msg": "Both 'weekday' and 'school_id' are required.",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            # Retrieve the TimeMaster entry for the given weekday and school
            time_master = TimeMaster.objects.filter(
                weekday=weekday.upper(),
                school_id=school_id,
                is_active=True
            ).first()

            if not time_master:
                return Response({
                    "msg": f"No period data found for {weekday.upper()}",
                    "status": "error"
                }, status=status.HTTP_404_NOT_FOUND)

            return Response({
                "msg": f"Periods for {weekday.upper()} retrieved successfully.",
                "status": "success",
                "periods": time_master.periods  # Only sending the periods dict
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An unexpected error occurred.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class TimeMasterUpdateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        time_master_id = request.data.get('id')
        if not time_master_id:
            return Response({'error': 'TimeMaster ID is required for update.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = TimeMaster.objects.get(id=time_master_id)
        except TimeMaster.DoesNotExist:
            return Response({'error': f'TimeMaster with ID {time_master_id} does not exist.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = TimeMasterSerializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'TimeMaster updated successfully', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class BreakTimeUpdateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        break_id = request.data.get('id')
        if not break_id:
            return Response({'error': 'BreakTime ID is required for update.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = BreakTime.objects.get(id=break_id)
        except BreakTime.DoesNotExist:
            return Response({'error': f'BreakTime with ID {break_id} does not exist.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = BreakTimeSerializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'BreakTime updated successfully', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PeriodUpdateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        period_id = request.data.get('id')
        if not period_id:
            return Response({'error': 'Period ID is required for update.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = Period.objects.get(id=period_id)
        except Period.DoesNotExist:
            return Response({'error': f'Period with ID {period_id} does not exist.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = PeriodSerializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Period updated successfully', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TimeMasterRetrieveView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        id = request.data.get('id')
        if not id:
            return Response({'error': 'id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = TimeMaster.objects.get(id=id)
        except TimeMaster.DoesNotExist:
            return Response({'error': f'TimeMaster for weekday "{id}" does not exist.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = TimeMasterSerializer(instance)
        return Response({'message': 'TimeMaster retrieved successfully', 'data': serializer.data}, status=status.HTTP_200_OK)


class BreakTimeRetrieveView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        break_id = request.data.get('id')
        if not break_id:
            return Response({'error': 'BreakTime ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = BreakTime.objects.get(id=break_id)
        except BreakTime.DoesNotExist:
            return Response({'error': f'BreakTime with ID {break_id} does not exist.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = BreakTimeSerializer(instance)
        return Response({'message': 'BreakTime retrieved successfully', 'data': serializer.data}, status=status.HTTP_200_OK)


class PeriodRetrieveView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        period_id = request.data.get('id')
        if not period_id:
            return Response({'error': 'Period ID is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = Period.objects.get(id=period_id)
        except Period.DoesNotExist:
            return Response({'error': f'Period with ID {period_id} does not exist.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = PeriodSerializer(instance)
        return Response({'message': 'Period retrieved successfully', 'data': serializer.data}, status=status.HTTP_200_OK)


class TimeMasterListView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        queryset = TimeMaster.objects.all()
        if not queryset.exists():
            return Response({'error': 'No TimeMaster records found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = TimeMasterSerializer(queryset, many=True)
        return Response({'message': 'TimeMaster list retrieved successfully', 'data': serializer.data}, status=status.HTTP_200_OK)


class BreakTimeListView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        time_master_id = request.data.get('time_master')
        if time_master_id:
            queryset = BreakTime.objects.filter(time_master_id=time_master_id)
        else:
            queryset = BreakTime.objects.all()

        if not queryset.exists():
            return Response({'error': 'No BreakTime records found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = BreakTimeSerializer(queryset, many=True)
        return Response({'message': 'BreakTime list retrieved successfully', 'data': serializer.data}, status=status.HTTP_200_OK)


class PeriodListView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        time_master_id = request.data.get('time_master')
        if time_master_id:
            queryset = Period.objects.filter(time_master_id=time_master_id)
        else:
            queryset = Period.objects.all()

        if not queryset.exists():
            return Response({'error': 'No Period records found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = PeriodSerializer(queryset, many=True)
        return Response({'message': 'Period list retrieved successfully', 'data': serializer.data}, status=status.HTTP_200_OK)




# //////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import LeavePolicy, schoolDetails
from .serializers import LeavePolicySerializer


class LeavePolicyCreateView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        if not school_id:
            return Response({
                "status": "error",
                "message": "School ID is required",
                "response": None
            }, status=status.HTTP_400_BAD_REQUEST)

        
        # Check if school exists
        school = get_object_or_404(schoolDetails, id=school_id)
        
        serializer = LeavePolicySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(school=school)
            return Response({
                "status": "success",
                "message": "Leave policy created successfully",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            "status": "error",
            "message": "Validation failed",
            "error": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
        # if serializer.is_valid():
        #     serializer.save(school=school)
        #     return Response({'message': 'Leave policy created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        # return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LeavePolicyUpdateView(APIView):
    def post(self, request):
        id = request.data.get('id')
        leave_policy = get_object_or_404(LeavePolicy, id=id)

        school_id = request.data.get('school')
        if school_id:
            school = get_object_or_404(schoolDetails, id=school_id)
            request.data['school'] = school.id  # Overwrite school ID if needed

        serializer = LeavePolicySerializer(leave_policy, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": "success",
                "message": "Leave policy updated successfully",
                "data": serializer.data
            })
        return Response({
            "status": "error",
            "message": "Validation failed",
            "error": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



# class LeavePolicyRetrieveView(APIView):
#     def post(self, request, pk):
#         id = request.data.get('id')
#         leave_policy = get_object_or_404(LeavePolicy, id=id)
#         serializer = LeavePolicySerializer(leave_policy)
#         return Response({'data': serializer.data})



class LeavePolicyRetrieveView(APIView):
    def post(self, request, pk=None):
        id = request.data.get('id')
        if not id:
            return Response({
                "status": "error",
                "message": "Leave policy ID is required",
                "response": None
            }, status=status.HTTP_400_BAD_REQUEST)

        leave_policy = get_object_or_404(LeavePolicy, id=id)
        serializer = LeavePolicySerializer(leave_policy)
        return Response({
            "status": "success",
            "message": "Leave policy retrieved successfully",
            "data": serializer.data
        })



class LeavePolicyRetrieveRoleView(APIView):
    def post(self, request, pk=None):
        role = request.data.get('role')
        school_id = request.data.get('school')
        if not id:
            return Response({
                "status": "error",
                "message": "Leave policy ID is required",
                "response": None
            }, status=status.HTTP_400_BAD_REQUEST)

        leave_policies = LeavePolicy.objects.filter(role=role,school_id=school_id).first()

        if not leave_policies:
            return Response({
                "status": "error",
                "message": "No leave policies found for this role",
                "response": None
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = LeavePolicySerializer(leave_policies)
        return Response({
            "status": "success",
            "message": "Leave policy retrieved successfully",
            "data": serializer.data
        })

class LeavePolicyListView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        if not school_id:
            return Response({
                "status": "error",
                "message": "School ID is required",
                "error": None
            }, status=status.HTTP_400_BAD_REQUEST)


        school = get_object_or_404(schoolDetails, id=school_id)
        leave_policies = LeavePolicy.objects.filter(school=school)
        serializer = LeavePolicySerializer(leave_policies, many=True)
        return Response({
            "status": "success",
            "message": "Leave policies retrieved successfully",
            "data": serializer.data
        })

