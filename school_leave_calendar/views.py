from school_attendance.utils import debug_log, safe_error  # batch 5
from accounts.utils import audit_kwargs
from school_profile.serializers import schoolDetailsSerializer
from school_profile.filters import apply_filters
from school_profile.models import schoolDetails
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import SchoolLeaveCalendar
from .serializers import SchoolLeaveCalendarSerializer


class SchoolLeaveCalendarCreateView(APIView):
    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school_id')  
        
        if not school_id:
            return Response({
                'msg': 'School ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({
                'msg': 'Invalid School ID',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        request.data['school'] = school.id  

        serializer = SchoolLeaveCalendarSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(**audit_kwargs(request, 'created_by'))
            return Response({
                'msg': 'School Leave added successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            'msg': 'Error in creating leave',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class SchoolLeaveCalendarUpdateView(APIView):
    def post(self, request, *args, **kwargs):
        leave_id = request.data.get('id')
        if leave_id is None:
            return Response({
                'msg': 'School Leave ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            leave_app = SchoolLeaveCalendar.objects.get(id=leave_id)
        except SchoolLeaveCalendar.DoesNotExist:
            return Response({
                'msg': 'School Leave not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = SchoolLeaveCalendarSerializer(leave_app, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save(**audit_kwargs(request, 'updated_by'))
            return Response({
                'msg': 'School Leave updated successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_200_OK)

        return Response({
            'msg': 'Error in updating school leave',
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class SchoolLeaveCalendarRetrieveView(APIView):
    def post(self, request, *args, **kwargs):
        leave_id = request.data.get('id')
        if leave_id is None:
            return Response({
                'msg': 'School Leave ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            leave_app = SchoolLeaveCalendar.objects.get(id=leave_id)
            serializer = SchoolLeaveCalendarSerializer(leave_app)
            return Response({
                'msg': 'School Leave retrieved successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_200_OK)
        except SchoolLeaveCalendar.DoesNotExist:
            return Response({
                'msg': 'School Leave not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)


class SchoolLeaveCalendarRetrieveAllView(APIView):
    def post(self, request, *args, **kwargs):
        debug_log("request.data",request.data)
        school_id = request.data.get('school_id')  # Extract school_id from request

        if not school_id:
            return Response({
                'msg': 'School ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        leave_apps = SchoolLeaveCalendar.objects.filter(school_id=school_id,is_active=True)

        if not leave_apps.exists():
            return Response({
                'msg': 'No leave calendar found for this school.',
                'status': 'success',
                'data': []
            }, status=status.HTTP_200_OK)

        serializer = SchoolLeaveCalendarSerializer(leave_apps, many=True)
        return Response({
            'msg': 'Leave calendar retrieved successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


class SchoolLeaveCalendarDeleteView(APIView):
    def post(self, request, *args, **kwargs):
        leave_id = request.data.get('id')
        if leave_id is None:
            return Response({
                'msg': 'School Leave calendar ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            leave_app = SchoolLeaveCalendar.objects.get(id=leave_id)
            if leave_app:
                leave_app.delete()
                return Response({
                    'msg': 'School Leave record deleted successfully',
                    'status': 'success'
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'msg': 'School leave record could not be deleted',
                    'status': 'error'
                }, status=status.HTTP_400_BAD_REQUEST)
        except SchoolLeaveCalendar.DoesNotExist:
            return Response({
                'msg': 'School Leave record not found',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

from django.forms import ValidationError

class SchoolleaveFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(SchoolLeaveCalendar, filters)

            # Serialize the filtered data
            serializer = SchoolLeaveCalendarSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


class SchoolLeaveCalendarSoftDeleteView(APIView):
    def post(self, request, *args, **kwargs):
        school_leave_id = request.data.get('id')
        
        if not school_leave_id:
            return Response(
                {"message": "School Leave Calendar ID is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            leave_calendar = SchoolLeaveCalendar.objects.get(id=school_leave_id)
            leave_calendar.is_active = False  # Soft delete
            leave_calendar.save()

            return Response(
                {
                    "message": "School Leave Calendar successfully marked as inactive.",
                    "status": "success",
                    "data": SchoolLeaveCalendarSerializer(leave_calendar).data
                },
                status=status.HTTP_200_OK
            )

        except SchoolLeaveCalendar.DoesNotExist:
            return Response(
                {"message": "School Leave Calendar not found."},
                status=status.HTTP_404_NOT_FOUND
            )
