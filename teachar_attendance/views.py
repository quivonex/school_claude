from school_attendance.utils import debug_log, now_ist, safe_error, today_ist  # batch 5
from accounts.utils import own_profile_id
from collections import defaultdict
from sqlite3 import IntegrityError
from django.forms import ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from rest_framework.parsers import MultiPartParser, FormParser
from django.shortcuts import get_object_or_404

from django.template.loader import render_to_string
from django.http import HttpResponse, JsonResponse
from datetime import date, datetime, timedelta
from django.db.models import Q, Count
from django.core.management.base import BaseCommand
from django.views.decorators.csrf import csrf_exempt
from django.db.models.functions import TruncDate
import cv2
from school_attendance.storage import read_image_cv2
from PIL import Image
import numpy as np
from datetime import datetime
from django.utils.timezone import make_aware
from django.db.models import F
from rest_framework.parsers import JSONParser

from school_profile.filters import apply_filters
from school_profile.models import schoolDetails
from school_leave_calendar.models import SchoolLeaveCalendar
from teachar_attendance.serializers import TeacherAttendanceSerializer
from teachar_attendance.utils import compare_faces, detect_and_encode_face
from school_class_teacher.models import teacherProfile
from teachar_attendance.models import TeacherAttendance

class AttendanceCreateView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        user_id = own_profile_id(request, 'TEACHER') or request.data.get('user')  # batch 2: teacher = self
        date = request.data.get('date')
        photo = request.FILES.get('photo')

        school_id=request.data.get('school')
        
        if not date:
            return Response({
                'msg': 'Date is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        if school_id:
            try:
                school_instance = schoolDetails.objects.get(id=school_id)
            except schoolDetails.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid school ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'status': 'error',
                'msg': 'School ID is required.',
            }, status=status.HTTP_400_BAD_REQUEST)


        if not user_id or not photo:
            return Response({'msg': 'User ID and photo are required', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Validate the provided date format
        try:
            provided_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return Response({'msg': 'Invalid date format', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        current_date = now_ist().date()
        current_time = now_ist().strftime('%I:%M:%S %p')  # Get current time in 12-hour format

        # Ensure attendance can only be marked for today
        if provided_date != current_date:
            return Response({'msg': f'Please set today\'s date: {current_date.strftime("%d-%m-%Y")}'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if employee exists
        try:
            user = teacherProfile.objects.get(id=user_id)
        except teacherProfile.DoesNotExist:
            return Response({'msg': 'Employee does not exist', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if attendance already exists
        existing_attendance = TeacherAttendance.objects.filter(user=user, date=current_date).first()

        if existing_attendance:
            previous_time_str = existing_attendance.in_time  # Assuming time is stored as "hh:mm:ss AM/PM"
            
            if previous_time_str:
                # Convert stored time and current time to datetime format for comparison
                previous_time = datetime.strptime(previous_time_str, "%I:%M:%S %p").time()
                current_time_dt = datetime.strptime(current_time, "%I:%M:%S %p").time()

                if current_time_dt < previous_time:
                    return Response({
                        'msg': f'Invalid time! You cannot enter a time before the previous recorded time ({previous_time_str}).',
                        'status': 'error'
                    }, status=status.HTTP_400_BAD_REQUEST)

            return Response({'msg': 'Attendance already recorded', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Ensure user has a profile photo
        if not user.teacher_photo:
            return Response({'msg': 'No profile photo found for this user', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        profile_photo_file = user.teacher_photo  # stored on S3

        try:
            # Convert uploaded photo and profile photo to arrays
            uploaded_image = Image.open(photo).convert('RGB')
            uploaded_image = np.array(uploaded_image)

            profile_image = read_image_cv2(profile_photo_file)
            profile_image = cv2.cvtColor(profile_image, cv2.COLOR_BGR2RGB)

            # Encode faces for comparison
            profile_encoding = detect_and_encode_face(profile_image)
            uploaded_encoding = detect_and_encode_face(uploaded_image)

            if profile_encoding is None or uploaded_encoding is None:
                return Response({'msg': 'No face detected in one or both images', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            # Compare faces
            is_match = compare_faces(profile_encoding, uploaded_encoding, tolerance=0.5)

            if not is_match:
                return Response({'msg': 'Face does not match. Please try again.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            # Save attendance
            data = request.data.copy()
            data.pop('photo', None)
            data['user'] = user.id
            data['date'] = current_date  # Ensure the date is the current date
            data['in_time'] = current_time  # Store the server time

            serializer = TeacherAttendanceSerializer(data=data)
            if serializer.is_valid():
                attendance = serializer.save()
                attendance.photo = photo
                attendance.save()
                return Response({'msg': 'Attendance recorded successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_201_CREATED)
            else:
                return Response({'msg': 'Invalid data', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({'msg': 'Error processing image', 'error': safe_error(e), 'status': 'error'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
class AttendanceUpdateView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        user_id = own_profile_id(request, 'TEACHER') or request.data.get('user')  # batch 2: teacher = self
        date = request.data.get('date')
        out_photo = request.FILES.get('out_photo')
        out_time_str = request.data.get('out_time')  # Extract out_time in 12-hour format

        # Ensure user_id and out_photo are provided
        if not user_id or not out_photo:
            return Response({'msg': 'User ID and out_photo are required', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Convert date string to datetime format
        try:
            provided_date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return Response({'msg': 'Invalid date format', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        current_date = now_ist().date()

        # Ensure attendance can only be marked for today
        if provided_date != current_date:
            return Response({'msg': f'Please set today\'s date: {current_date.strftime("%d-%m-%Y")}'}, status=status.HTTP_400_BAD_REQUEST)

        # Ensure out_time is not in the future
        # if out_time_str:
        #     try:
        #         # Convert provided date and time into a full datetime object
        #         out_datetime = datetime.strptime(f"{date} {out_time_str}", "%Y-%m-%d %I:%M:%S %p")
        #         current_datetime = datetime.now()

        #         if out_datetime > current_datetime:
        #             return Response({'Out time cannot be in the future'}, status=status.HTTP_400_BAD_REQUEST)

        #     except ValueError:
        #         return Response({'msg': 'Invalid time format. Use HH:MM:SS AM/PM.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if employee exists
        try:
            user = teacherProfile.objects.get(id=user_id)
        except teacherProfile.DoesNotExist:
            return Response({'msg': 'Employee does not exist', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if attendance record exists for today for the given user
        attendance = TeacherAttendance.objects.filter(user=user, date=current_date).first()

        if attendance and attendance.out_time:
            return Response({'msg': 'Attendance already marked for today'}, status=status.HTTP_400_BAD_REQUEST)

        # Check if user has a profile photo
        if not user.teacher_photo:
            return Response({'msg': 'No profile photo found for this user', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)
        
        profile_photo_file = user.teacher_photo  # stored on S3

        try:
            # Convert uploaded photo and profile photo to arrays
            uploaded_image = Image.open(out_photo).convert('RGB')
            uploaded_image = np.array(uploaded_image)

            profile_image = read_image_cv2(profile_photo_file)
            profile_image = cv2.cvtColor(profile_image, cv2.COLOR_BGR2RGB)

            # Encode faces for comparison
            profile_encoding = detect_and_encode_face(profile_image)
            uploaded_encoding = detect_and_encode_face(uploaded_image)

            if profile_encoding is None or uploaded_encoding is None:
                return Response({'msg': 'No face detected in one or both images', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            # Compare faces
            is_match = compare_faces(profile_encoding, uploaded_encoding, tolerance=0.5)

            if not is_match:
                return Response({'msg': 'Face does not match. Please try again.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

            # Create new attendance record or update existing record
            data = request.data.copy()
            data.pop('out_photo', None)
            data['user'] = user.id

            # If no attendance record exists, create a new one
            if not attendance:
                serializer = TeacherAttendanceSerializer(data=data)
            else:
                serializer = TeacherAttendanceSerializer(attendance, data=data, partial=True)

            if serializer.is_valid():
                saved_attendance = serializer.save()
                saved_attendance.out_photo = out_photo
                saved_attendance.save()
                return Response({'msg': 'Attendance updated successfully', 'status': 'success', 'data': serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response({'msg': 'Invalid data', 'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({'msg': 'Error processing image', 'error': safe_error(e), 'status': 'error'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AttendanceRetrieveView(APIView):

    def post(self, request, *args, **kwargs):
        data = request.data
        user_id = data.get('user')
        month_str = data.get('month')  # Optional if using date range
        from_date_str = data.get('from_date')  # Optional
        to_date_str = data.get('to_date')      # Optional

        if not user_id:
            return Response({"msg": "User ID is required", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if teacher exists
        try:
            user = teacherProfile.objects.get(id=user_id)
        except teacherProfile.DoesNotExist:
            return Response({"msg": "User does not exist", "status": "error"}, status=status.HTTP_404_NOT_FOUND)

        # Prepare base queryset
        attendance_records = TeacherAttendance.objects.filter(user=user)

        # Apply date filters
        try:
            if from_date_str and to_date_str:
                from_date = datetime.strptime(from_date_str, '%Y-%m-%d').date()
                to_date = datetime.strptime(to_date_str, '%Y-%m-%d').date()
                attendance_records = attendance_records.filter(date__range=(from_date, to_date))
            elif month_str:
                year, month = map(int, month_str.split('-'))
                attendance_records = attendance_records.filter(date__year=year, date__month=month)
            else:
                return Response({"msg": "Either month or from_date & to_date is required", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError:
            return Response({"msg": "Invalid date format. Use YYYY-MM-DD for from_date and to_date", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        attendance_records = attendance_records.order_by('date')

        if not attendance_records.exists():
            return Response({"msg": "No attendance records found", "status": "success", "data": []}, status=status.HTTP_200_OK)

        serializer = TeacherAttendanceSerializer(attendance_records, many=True, context={'request': request})
        return Response({"msg": "Attendance records retrieved", "status": "success", "data": serializer.data}, status=status.HTTP_200_OK)

        

class AttendanceRetrivebydateView(APIView):
    def post(self, request, *args, **kwargs):
        user_id = own_profile_id(request, 'TEACHER') or request.data.get('user')  # batch 2: teacher = self
        attendance_date = request.data.get('date')

        if not user_id:
            return Response({
                'msg': 'User ID is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        if not attendance_date:
            return Response({
                'msg': 'Date is required',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = teacherProfile.objects.get(id=user_id)
        except teacherProfile.DoesNotExist:
            return Response({
                'msg': 'User does not exist',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            attendance_record = TeacherAttendance.objects.get(user=user, date=attendance_date)
        except TeacherAttendance.DoesNotExist:
            return Response({
                'msg': 'No attendance record found for this user on the specified date',
                'status': 'success',
                'data': None
            }, status=status.HTTP_200_OK)

        serializer = TeacherAttendanceSerializer(attendance_record, context={'request': request})

        return Response({
            'msg': 'Attendance record retrieved successfully',
            'status': 'success',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    


# class RetrieveAllTeacherAttendanceView(APIView):
#     """
#     Retrieve teacher attendance: In-time, Out-time, A, WO only. Excludes holidays. Allows current month till today. Rejects future months.
#     """

#     def post(self, request, *args, **kwargs):
#         month = request.data.get('month')
#         start_date = request.data.get('start_date')
#         end_date = request.data.get('end_date')
#         today = date.today()

#         if not month and (not start_date or not end_date):
#             return Response({
#                 'msg': 'Provide either a month (YYYY-MM) or start_date and end_date (YYYY-MM-DD).',
#                 'status': 'error',
#                 'data': []
#             }, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             if start_date and end_date:
#                 start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
#                 end_date = datetime.strptime(end_date, '%Y-%m-%d').date()

               
#                 if start_date > today or end_date > today:
#                     return Response({
#                         'msg': 'You cannot retrieve attendance for future dates.',
#                         'status': 'error',
#                         'data': []
#                     }, status=status.HTTP_400_BAD_REQUEST)

#             else:
#                 start_date = datetime.strptime(month, '%Y-%m').date()
#                 end_date = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)

#                 # ✅ If requested month is future month, return error
#                 if start_date > today.replace(day=1):
#                     return Response({
#                         'msg': 'You cannot retrieve attendance for a future month.',
#                         'status': 'error',
#                         'data': []
#                     }, status=status.HTTP_400_BAD_REQUEST)

#                 # ✅ If current month, adjust end_date to today
#                 if start_date.month == today.month and start_date.year == today.year:
#                     end_date = today

#         except ValueError:
#             return Response({
#                 'msg': 'Invalid date format.',
#                 'status': 'error',
#                 'data': []
#             }, status=status.HTTP_400_BAD_REQUEST)

#         teachers = teacherProfile.objects.all()
#         attendance_data = []

#         for teacher in teachers:
#             join_date = teacher.joining_date
#             if not join_date or join_date > end_date:
#                 continue

#             report_start_date = max(start_date, join_date)
#             total_days = (end_date - report_start_date).days + 1
#             all_dates = [report_start_date + timedelta(days=i) for i in range(total_days)]

#             teacher_attendance = TeacherAttendance.objects.filter(
#                 user=teacher,
#                 date__range=[report_start_date, end_date]
#             )

#             attendance_map = {att.date: att for att in teacher_attendance}
#             attendance_details = {}
#             present_days = 0
#             absent_days = 0
#             weekly_offs = 0

#             for date_obj in all_dates:
#                 day_key = str(date_obj.day)

#                 if date_obj.weekday() == 6:  # Sunday
#                     attendance_details[day_key] = "WO"
#                     weekly_offs += 1
#                     continue

#                 att = attendance_map.get(date_obj)

#                 if att:
#                     if att.in_time and att.out_time:
#                         in_time_str = att.in_time.strftime("%I:%M %p") if hasattr(att.in_time, 'strftime') else str(att.in_time)
#                         out_time_str = att.out_time.strftime("%I:%M %p") if hasattr(att.out_time, 'strftime') else str(att.out_time)
#                         attendance_details[day_key] = f"In: {in_time_str}, Out: {out_time_str}"
#                         present_days += 1
#                     else:
#                         attendance_details[day_key] = "A"
#                         absent_days += 1
#                 else:
#                     attendance_details[day_key] = "A"
#                     absent_days += 1

#             attendance_data.append({
#                 "teacher_id": teacher.id,
#                 "teacher_name": teacher.first_name,
#                 "attendance_details": attendance_details,
#                 "total_days": total_days,
#                 "present_days": present_days,
#                 "absent_days": absent_days,
#                 "total_weekly_offs": weekly_offs,
#                 "current_days": present_days + absent_days
#             })

#         return Response({
#             "msg": "Attendance records retrieved successfully.",
#             "status": "success",
#             "data": attendance_data
#         }, status=status.HTTP_200_OK)

LEAVE_SHORT_CODES = {
    'Sick': 'SL',
    'Casual': 'CL',
    'Paid': 'PL'
}
from teachar_student_leave_app.models import teacher_leave_appDetails

class RetrieveAllTeacherAttendanceView(APIView):
    """
    Retrieve teacher attendance: In-time, Out-time, A, WO, PH. Allows current month till today. Rejects future months.
    """

    def post(self, request, *args, **kwargs):
        month = request.data.get('month')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        school_id = request.data.get('school_id')
        today = today_ist()

        # ✅ Check if school_id is provided
        if not school_id:
            return Response({
                'msg': 'School ID is required.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Check if the school exists
        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({
                'msg': f'School with ID {school_id} does not exist.',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        # ✅ Check if either month or date range is provided
        if not month and (not start_date or not end_date):
            return Response({
                'msg': 'Provide either a month (YYYY-MM) or start_date and end_date (YYYY-MM-DD).',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            if start_date and end_date:
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                end_date = datetime.strptime(end_date, '%Y-%m-%d').date()

                if start_date > today or end_date > today:
                    return Response({
                        'msg': 'You cannot retrieve attendance for future dates.',
                        'status': 'error'
                    }, status=status.HTTP_400_BAD_REQUEST)

            else:
                start_date = datetime.strptime(month, '%Y-%m').date()
                end_date = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)

                if start_date > today.replace(day=1):
                    return Response({
                        'msg': 'You cannot retrieve attendance for a future month.',
                        'status': 'error'
                    }, status=status.HTTP_400_BAD_REQUEST)

                if start_date.month == today.month and start_date.year == today.year:
                    end_date = today

        except ValueError:
            return Response({
                'msg': 'Invalid date format.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Fetch all PH dates from SchoolLeaveCalendar for this school
        # holiday_qs = SchoolLeaveCalendar.objects.filter(
        #     is_active=True,
        #     school_id=school_id,
        #     from_date__lte=end_date,  # starts before the range ends
        #     to_date__gte=start_date,  # ends after the range starts
        #     # date__range=(start_date, end_date),
        #     paid_holiday=True
        # ).values_list('date', flat=True)
        # holiday_dates = set(holiday_qs)

        holiday_qs = SchoolLeaveCalendar.objects.filter(
        is_active=True,
        school_id=school_id,
        from_date__lte=end_date,
        to_date__gte=start_date,
        paid_holiday=True
        ).values_list('from_date', 'to_date')

        holiday_dates = set(holiday_qs)

        # ✅ Fetch all teachers (You can filter by school if teacher model is linked to schoolDetails)
        teachers = teacherProfile.objects.filter(school_id=school_id,is_active=True,flag=True)

        attendance_data = []

        for teacher in teachers:
            # print("teacher",teacher.id)
           # Fetch all leave records for a specific teacher (user)
            teachers_leave = teacher_leave_appDetails.objects.filter(user=teacher.id)
                        # To check the result, you can loop through the queryset
            
                
            join_date = teacher.joining_date
            if not join_date or join_date > end_date:
                continue

            report_start_date = max(start_date, join_date)
            total_days = (end_date - report_start_date).days + 1
            all_dates = [report_start_date + timedelta(days=i) for i in range(total_days)]

            teacher_attendance = TeacherAttendance.objects.filter(
                
                user=teacher,
                school_id=school_id,
                date__range=[report_start_date, end_date]
            )

            attendance_map = {att.date: att for att in teacher_attendance}
            attendance_details = {}
            present_days = 0
            absent_days = 0
            weekly_offs = 0
            paid_holidays = 0

            for date_obj in all_dates:
                day_key = str(date_obj.day)
                found_leave = False
                leave_status=''


                if date_obj in holiday_dates:
                    attendance_details[day_key] = "PH"
                    paid_holidays += 1
                    continue

                if date_obj.weekday() == 6:  # Sunday
                    attendance_details[day_key] = "WO"
                    weekly_offs += 1
                    continue

                att = attendance_map.get(date_obj)
                if att and att.in_time and att.out_time:
                    in_time_str = att.in_time.strftime("%I:%M %p") if hasattr(att.in_time, 'strftime') else str(att.in_time)
                    out_time_str = att.out_time.strftime("%I:%M %p") if hasattr(att.out_time, 'strftime') else str(att.out_time)
                    attendance_details[day_key] = f"In: {in_time_str}, Out: {out_time_str}"
                    present_days += 1
                else:
                    attendance_details[day_key] = "A"
                    absent_days += 1
                
                for leave_record in teachers_leave:
                    
                    # Check if the current date falls within the leave range
                    if leave_record.start_date <= date_obj <= leave_record.end_date:
                        leave_status = leave_record.leave_type  # e.g., 'Sick'
                        short_code = LEAVE_SHORT_CODES.get(leave_status, leave_status)  # fallback to original if not found
                        attendance_details[day_key] = short_code
                        debug_log("attendance_details[day_key]",attendance_details[day_key])
                        found_leave = True
                        

            attendance_data.append({
                "teacher_id": teacher.id,
                "teacher_name": teacher.first_name,
                "attendance_details": attendance_details,
                "total_days": total_days,
                "present_days": present_days,
                "absent_days": absent_days,
                "total_weekly_offs": weekly_offs,
                "paid_holidays": paid_holidays,
                "current_days": present_days + absent_days
            })

        return Response({
            "msg": "Attendance records retrieved successfully.",
            "status": "success",
            "data": attendance_data
        }, status=status.HTTP_200_OK)
    


class TeacherAttendaceFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(TeacherAttendance, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = TeacherAttendanceSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

