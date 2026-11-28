from school_attendance.utils import debug_log, safe_error  # batch 5
from accounts.utils import IsSuperAdmin
from django.shortcuts import render

# Create your views here.
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response

from school_class_teacher.models import teacherProfile
from .models import SuperAdmin
from .serializers import SuperAdminSerializer

class SuperAdminCreateAPIView(APIView):
    """
    Create a new SuperAdmin instance.
    """
    permission_classes = [IsSuperAdmin]  # batch 2: super admins only

    def post(self, request, *args, **kwargs):
        serializer = SuperAdminSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()  # Password will be hashed here
            return Response({
                'status': 'success',
                'msg': 'SuperAdmin created successfully.',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        
        return Response({
            'status': 'error',
            'msg': 'Validation failed.',
            'error': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class SuperAdminUpdateAPIView(APIView):
    """
    Update an existing SuperAdmin instance by email (using POST instead of PUT).
    """
    permission_classes = [IsSuperAdmin]  # batch 2: super admins only

    def post(self, request, *args, **kwargs):
        # Get the email from the request data
        email = request.data.get("email")
        
        if not email:
            return Response({
                'status': 'error',
                'msg': 'Email is required to update SuperAdmin.',
                'error': 'Missing email field in the request.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            super_admin = SuperAdmin.objects.get(email=email)
        except SuperAdmin.DoesNotExist:
            return Response({
                'status': 'error',
                'msg': 'SuperAdmin not found.',
                'error': 'No SuperAdmin with this email.'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Partial=True allows updating only the fields provided in the request
        serializer = SuperAdminSerializer(super_admin, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()  # Hashes the password if it's provided in the update data
            return Response({
                'status': 'success',
                'msg': 'SuperAdmin updated successfully.',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        
        return Response({
            'status': 'error',
            'msg': 'Validation failed.',
            'error': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class SuperAdminRetrieveAPIView(APIView):
    """
    Retrieve the details of a SuperAdmin instance by email (using POST instead of GET).
    """
    permission_classes = [IsSuperAdmin]  # batch 2: super admins only

    def post(self, request, *args, **kwargs):
        # Get the email from the request data
        email = request.data.get("email")
        
        if not email:
            return Response({
                'status': 'error',
                'msg': 'Email is required to retrieve SuperAdmin.',
                'error': 'Missing email field in the request.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            super_admin = SuperAdmin.objects.get(email=email)
        except SuperAdmin.DoesNotExist:
            return Response({
                'status': 'error',
                'msg': 'SuperAdmin not found.',
                'error': 'No SuperAdmin with this email.'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = SuperAdminSerializer(super_admin)
        return Response({
            'status': 'success',
            'msg': 'SuperAdmin details retrieved successfully.',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


# ///


# from rest_framework import status
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework_simplejwt.tokens import RefreshToken
# from django.contrib.auth import authenticate
# from .models import SuperAdmin
# from .serializers import SuperAdminSerializer
# from django.contrib.auth.models import User

# class SuperAdminLoginAPIView(APIView):
#     """
#     Login view for SuperAdmin to authenticate and obtain a token.
#     """
#     def post(self, request, *args, **kwargs):
#         # Extract email and password from the request data
#         email = request.data.get("email")
#         password = request.data.get("password")
        
#         if not email or not password:
#             return Response({
#                 'status': 'error',
#                 'msg': 'Email and password are required.',
#                 'error': 'Missing email or password in the request.'
#             }, status=status.HTTP_400_BAD_REQUEST)
        
#         # Try to authenticate the user
#         try:
#             super_admin = SuperAdmin.objects.get(email=email)
#             user = super_admin.user  # Get the associated User object
#         except SuperAdmin.DoesNotExist:
#             return Response({
#                 'status': 'error',
#                 'msg': 'SuperAdmin not found.',
#                 'error': 'No SuperAdmin with this email.'
#             }, status=status.HTTP_404_NOT_FOUND)
        
#         # Use Django's authenticate method to verify password
#         user = authenticate(username=user.username, password=password)
        
#         if user is None:
#             return Response({
#                 'status': 'error',
#                 'msg': 'Invalid credentials.',
#                 'error': 'Incorrect email or password.'
#             }, status=status.HTTP_401_UNAUTHORIZED)

#         # If authentication is successful, generate a token
#         refresh = RefreshToken.for_user(user)
#         access_token = str(refresh.access_token)

#         return Response({
#             'status': 'success',
#             'msg': 'Login successful.',
#             'data': {
#                 'access_token': access_token,
#                 'refresh_token': str(refresh),
#                 'user': SuperAdminSerializer(super_admin).data
#             }
#         }, status=status.HTTP_200_OK)


from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework.response import Response
from accounts.models import User
from accounts.utils import AuthError, SettingsScopedThrottle, authenticate, issue_tokens, locked_response
from .models import SuperAdmin

class SuperAdminLoginAPIView(APIView):
    """
    Login view for SuperAdmin. Authenticates against accounts.User
    (role=SUPERADMIN) and returns a JWT access/refresh pair.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]  # batch 5: 20 login attempts / min per IP
    throttle_scope = 'login'

    def post(self, request, *args, **kwargs):
        username = request.data.get("username")
        password = request.data.get("password")

        try:
            user = authenticate(username, password, role=User.Role.SUPERADMIN)
        except AuthError as exc:
            if exc.code == AuthError.LOCKED:  # batch 5
                return locked_response(exc)
            if exc.code == AuthError.MISSING_CREDENTIALS:
                return Response({
                    'status': 'error',
                    'msg': 'Username and password are required.',
                    'error': 'Missing username or password in the request.'
                }, status=status.HTTP_400_BAD_REQUEST)
            if exc.code == AuthError.USER_NOT_FOUND:
                return Response({
                    'status': 'error',
                    'msg': 'SuperAdmin not found.',
                    'error': 'No SuperAdmin with this username.'
                }, status=status.HTTP_404_NOT_FOUND)
            if exc.code == AuthError.INACTIVE:
                return Response({
                    'status': 'error',
                    'msg': 'Account is disabled.',
                    'error': 'This SuperAdmin account is inactive.'
                }, status=status.HTTP_403_FORBIDDEN)
            return Response({
                'status': 'error',
                'msg': 'Invalid credentials.',
                'error': 'Incorrect username or password.'
            }, status=status.HTTP_401_UNAUTHORIZED)

        super_admin = SuperAdmin.objects.get(pk=user.pk)
        tokens = issue_tokens(super_admin)

        return Response({
            'status': 'success',
            'msg': 'Login successful.',
            'data': {
                'access_token': tokens['access_token'],
                'refresh_token': tokens['refresh_token'],
                'superadmin': {
                    'id': super_admin.id,
                    'role': 'superuser',
                    'username': super_admin.username,
                    'full_name': super_admin.full_name,
                    'email': super_admin.email,
                    'contact_number': super_admin.contact_number,
                    'address': super_admin.address,
                    'profile_image': super_admin.profile_image.url if super_admin.profile_image else None,
                    'is_active': super_admin.is_active,
                    'created_at': super_admin.created_at,
                    'updated_at': super_admin.updated_at
                }
            }
        }, status=status.HTTP_200_OK)


# //


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TeacherReportingRequest
from .serializers import TeacherReportingRequestSerializer


class CreateReportingRequestView(APIView):
    def post(self, request):
        serializer = TeacherReportingRequestSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": True,
                "message": "Reporting request created successfully.",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            "status": False,
            "message": "Validation failed.",
            "data": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class UpdateReportingRequestView(APIView):
    def post(self, request):
        request_id = request.data.get('id')
        try:
            instance = TeacherReportingRequest.objects.get(id=request_id)
        except TeacherReportingRequest.DoesNotExist:
            return Response({
                "status": False,
                "message": "Reporting request not found.",
                "data": None
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = TeacherReportingRequestSerializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": True,
                "message": "Reporting request updated successfully.",
                "data": serializer.data
            })
        return Response({
            "status": False,
            "message": "Validation failed.",
            "data": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class RetrieveReportingRequestView(APIView):
    def post(self, request):
        request_id = request.data.get('id')
        try:
            instance = TeacherReportingRequest.objects.get(id=request_id)
        except TeacherReportingRequest.DoesNotExist:
            return Response({
                "status": False,
                "message": "Reporting request not found.",
                "data": None
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = TeacherReportingRequestSerializer(instance)
        return Response({
            "status": True,
            "message": "Reporting request retrieved successfully.",
            "data": serializer.data
        })


class RetrieveAllReportingRequestsView(APIView):
    def post(self, request):
        queryset = TeacherReportingRequest.objects.all()
        serializer = TeacherReportingRequestSerializer(queryset, many=True)
        return Response({
            "status": True,
            "message": "All reporting requests retrieved successfully.",
            "data": serializer.data
        })



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TeacherReportingRequest
from .serializers import TeacherReportingRequestSerializer,TeacherReportingRequestSerializer2

class TeacherReportingRequestListView(APIView):
    def post(self, request):
        reporting_requests = TeacherReportingRequest.objects.all()
        serializer = TeacherReportingRequestSerializer2(reporting_requests, many=True)
        return Response({
            "status": True,
            "message": "Reporting requests retrieved successfully",
            "data": serializer.data
        }, status=status.HTTP_200_OK)




# //////////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TeacherReportingRequest
from .serializers import TeacherReportingRequestSerializer

class TeacherReportingRequestDetailView(APIView):
    def post(self, request):
        request_id = request.data.get('id')
        if not request_id:
            return Response({
                "status": False,
                "message": "ID is required"
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            reporting_request = TeacherReportingRequest.objects.get(id=request_id)
            serializer = TeacherReportingRequestSerializer(reporting_request)
            return Response({
                "status": True,
                "message": "Reporting request retrieved successfully",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except TeacherReportingRequest.DoesNotExist:
            return Response({
                "status": False,
                "message": "Reporting request not found"
            }, status=status.HTTP_404_NOT_FOUND)




from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TeacherReportingRequest
from .serializers import TeacherReportingRequestSerializer
from django.utils import timezone

class TeacherReportingRequestUpdateView(APIView):
    permission_classes = [IsSuperAdmin]  # batch 2: reviewer is the logged-in super admin

    def post(self, request):
        request_id = request.data.get('id')
        reviewed_by = request.user.id  # was request.data['reviewed_by']
        status_s=request.data.get('status')
        debug_log("status_s",status_s)
        if not request_id:
            return Response({
                "status": False,
                "message": "ID is required"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            reporting_request = TeacherReportingRequest.objects.get(id=request_id)

            reporting_request.reviewed_at = timezone.now()
            if status_s=='Approved':
                teacher=teacherProfile.objects.get(id=reporting_request.teacher_id)
                teacher.reported_by_id=reviewed_by 
                teacher.reporting_completed=True
                teacher.reporting_date= timezone.now()
                teacher.save()
   
        except TeacherReportingRequest.DoesNotExist:
            return Response({
                "status": False,
                "message": "Reporting request not found"
            }, status=status.HTTP_404_NOT_FOUND)

        data = request.data.copy()
        data['reviewed_by'] = request.user.id
        serializer = TeacherReportingRequestSerializer(reporting_request, data=data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": True,
                "message": "Reporting request updated successfully",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            "status": False,
            "message": "Validation failed",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
# /////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import school_Notice
from .serializers import schoolNoticeSerializer
from django.shortcuts import get_object_or_404

class schoolNoticeCreateView(APIView):
    def post(self, request):
        serializer = schoolNoticeSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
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

import logging
logger = logging.getLogger(__name__)

class schoolNoticeUpdateView(APIView):
    def post(self, request):
        debug_log("data super notice",request.data)
        notice_id = request.data.get("id")
        debug_log("notice_id",notice_id)
        if not notice_id:
            return Response({
                "status": False,
                "message": "ID is required",
                "error": {"id": ["This field is required."]}
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            notice = school_Notice.objects.get(id=notice_id, is_active=True)
        # except school_Notice.DoesNotExist:
        #     return Response({
        #         "status": False,
        #         "message": "Notice not found or inactive",
        #         "error": {"id": ["Invalid ID"]}
        #     }, status=status.HTTP_404_NOT_FOUND)
        except school_Notice.DoesNotExist as e:
            logger.error(f"Notice with ID {notice_id} not found: {e}")
            return Response({
                "status": False,
                "message": "Notice not found or inactive",
                "error": {"exception": safe_error(e), "id": ["Invalid ID"]}
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = schoolNoticeSerializer(notice, data=request.data, partial=True, context={'request': request})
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
    


class school_noticeRetrieveView(APIView):
    def post(self, request):
        try:
            school_id = request.data.get("school")
            school_notices = school_Notice.objects.filter(school__id=school_id,flag=True).distinct()
            if not school_notices.exists():
                return Response(
                    {
                        'msg': 'No school notices found for this school_id.',
                        'status': 'error',
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )
        except Exception as e:
            return Response(
                {
                    'msg': f'Error: {safe_error(e)}',
                    'status': 'error',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = schoolNoticeSerializer(school_notices, many=True, context={'request': request})
        return Response(
            {
                'msg': 'school_notice retrieved successfully.',
                'status': 'success',
                'data': serializer.data,
            },
            status=status.HTTP_200_OK,
        )



class school_noticeDeleteView(APIView):
    def post(self, request):
        school_notice_id = request.data.get("id")  # Get ID from request body
        if not school_notice_id:
            return Response(
                {'msg': 'ID is required to delete school_notice.', 'status': 'error'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            school_notice = school_Notice.objects.get(pk=school_notice_id)
            school_notice.flag=False
            school_notice.save()
            return Response(
                {'msg': 'school_notice deleted successfully.', 'status': 'success'},
                status=status.HTTP_200_OK
            )
        except school_Notice.DoesNotExist:
            return Response(
                {'msg': 'school_notice not found.', 'status': 'error'},
                status=status.HTTP_404_NOT_FOUND
            )



class SingleSchoolNoticeAPIView(APIView):
    def post(self, request, *args, **kwargs):
        notice_id = request.data.get('id')
        if not notice_id:
            return Response({'error': 'ID is required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            notice = school_Notice.objects.get(id=notice_id)
            serializer = schoolNoticeSerializer(notice)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except school_Notice.DoesNotExist:
            return Response({'error': 'Notice not found'}, status=status.HTTP_404_NOT_FOUND)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import school_Notice
from .serializers import schoolNoticeSerializer

class AllSchoolNoticesAPIView(APIView):
    def post(self, request, *args, **kwargs):
        try:
            notices = school_Notice.objects.all().order_by('-created_at')
            serializer = schoolNoticeSerializer(notices, many=True, context={'request': request})
            return Response({
                'status': True,
                'message': 'Notices retrieved successfully.',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({
                'status': False,
                'message': 'Failed to retrieve notices.',
                'error': safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# ///////////////////////////////////////////////////////////////////////////



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from .firebase_utils import send_push_notification  # Import Firebase function
from rest_framework.permissions import AllowAny
import json

class SendNotificationView(APIView):
    # Batch 2: login required (was AllowAny, which let anyone send push notifications)

    @method_decorator(csrf_exempt)
    def post(self, request, *args, **kwargs):
        """
        API to send push notification via Firebase Cloud Messaging (FCM)
        """
        try:
            data = request.data  # batch 6: request.body can't be read after DRF parsed it
            token = data.get("token")  # Get device FCM token
            title = data.get("title", "Default Title")  # Notification title
            body = data.get("body", "This is a test notification.")  # Notification message

            if not token:
                return Response({"error": "FCM token is required"}, status=status.HTTP_400_BAD_REQUEST)

            response = send_push_notification(token, title, body)
            return Response({"success": True, "message_id": response}, status=status.HTTP_200_OK)

        except json.JSONDecodeError:
            return Response({"error": "Invalid JSON"}, status=status.HTTP_400_BAD_REQUEST)


# /////////////////////////////   CAST ///////////////////////////////////////

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import Cast, Religion, Category, schoolDetails
from .serializers import CastSerializer, ReligionSerializer, CategorySerializer
from django.shortcuts import get_object_or_404


class CreateCastAPIView(APIView):
    def post(self, request):
        serializer = CastSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Cast created successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class UpdateCastAPIView(APIView):
    def post(self, request):
        id = request.data.get('id')
        cast = get_object_or_404(Cast,id=id)
        serializer = CastSerializer(cast, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Cast updated successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class RetrieveCastByIdAPIView(APIView):
    def post(self, request):
        id = request.data.get('id')
        cast = get_object_or_404(Cast,id=id)
        serializer = CastSerializer(cast)
        return Response({'msg': 'Cast retrieved successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)


class RetrieveAllCastsBySchoolAPIView(APIView):
    def post(self, request):
        school_code = request.data.get('school')
        if not school_code:
            return Response({'msg': 'School id is required', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        school = get_object_or_404(schoolDetails, id=school_code)
        casts = Cast.objects.filter(school=school, is_active=True, flag=True)
        serializer = CastSerializer(casts, many=True)
        return Response({'msg': 'Casts retrieved successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)



# ////
class CreateReligionAPIView(APIView):
    def post(self, request):
        serializer = ReligionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Religion created successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class UpdateReligionAPIView(APIView):
    def post(self, request):
        id = request.data.get('id')
   
        religion = get_object_or_404(Religion, id=id)
        serializer = ReligionSerializer(religion, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Religion updated successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class RetrieveReligionByIdAPIView(APIView):
    def post(self, request):
        id = request.data.get('id')
   
        religion = get_object_or_404(Religion, id=id)
        serializer = ReligionSerializer(religion)
        return Response({'msg': 'Religion retrieved successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)


class RetrieveAllReligionsBySchoolAPIView(APIView):
    def post(self, request):
        school_code = request.data.get('school')
        if not school_code:
            return Response({'msg': 'School id is required', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        school = get_object_or_404(schoolDetails, id=school_code)
        religions = Religion.objects.filter(school=school, is_active=True, flag=True)
        serializer = ReligionSerializer(religions, many=True)
        return Response({'msg': 'Religions retrieved successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)



# ////

class CreateCategoryAPIView(APIView):
    def post(self, request):
        serializer = CategorySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Category created successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class UpdateCategoryAPIView(APIView):
    def post(self, request):
        id = request.data.get('id')
        category = get_object_or_404(Category,id=id)
        serializer = CategorySerializer(category, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'msg': 'Category updated successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response({'msg': 'Validation failed', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class RetrieveCategoryByIdAPIView(APIView):
    def post(self, request):
        id = request.data.get('id')
        category = get_object_or_404(Category,id=id)
        serializer = CategorySerializer(category)
        return Response({'msg': 'Category retrieved successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)


class RetrieveAllCategoriesBySchoolAPIView(APIView):
    def post(self, request):
        school_code = request.data.get('school')
        if not school_code:
            return Response({'msg': 'School id is required', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        school = get_object_or_404(schoolDetails, id=school_code)
        categories = Category.objects.filter(school=school, is_active=True, flag=True)
        serializer = CategorySerializer(categories, many=True)
        return Response({'msg': 'Categories retrieved successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)
