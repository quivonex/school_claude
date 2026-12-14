from school_attendance.academic_year import students_for_class, current_class_values
from school_attendance.utils import debug_log, safe_error, today_ist  # batch 5
import io
from school_attendance.storage import read_file_bytes
import cv2
import os
from django.forms import ValidationError
import numpy as np
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.conf import settings
from rest_framework.response import Response
from rest_framework import status, viewsets
from django.utils.timezone import now
from django.shortcuts import get_object_or_404
from school_profile.filters import apply_filters
from school_leave_calendar.models import SchoolLeaveCalendar
from student_profile.models import StudentProfile
from .models import StudentAttendance
from .serializers import StudentAttendanceSerializer
from rest_framework.views import APIView
import face_recognition
from rest_framework.parsers import MultiPartParser, FormParser
import glob
import logging
from datetime import date, datetime, timedelta
import pytz
from django.utils.timezone import make_aware
import cv2
import numpy as np
from pyzbar.pyzbar import decode
from django.utils.timezone import now
from rest_framework.response import Response
from rest_framework import status, viewsets
from student_profile.models import StudentProfile
from .models import StudentAttendance
from .serializers import StudentAttendanceSerializer
from django.utils.timezone import localtime
from django.utils.timezone import now, localtime
import pytz


# class LiveQRCodeAttendanceView(viewsets.ViewSet):
#     def mark_attendance(self, request):
#         # Get QR Code image from request
#         image_file = request.FILES.get("qr_code")
#         if not image_file:
#             return Response(
#                 {
#                     "message": "No QR code provided.",
#                     "status": "error",
#                     "data": None
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         try:
#             # Convert image to array
#             file_bytes = np.asarray(bytearray(image_file.read()), dtype=np.uint8)
#             frame = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
#         except Exception as e:
#             return Response(
#                 {
#                     "message": "Failed to process image.",
#                     "status": "error",
#                     "data": {"details": str(e)}
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         if frame is None:
#             return Response(
#                 {
#                     "message": "Failed to decode image.",
#                     "status": "error",
#                     "data": None
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         # Convert image to grayscale
#         gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
#         decoded_objects = decode(gray)

#         if not decoded_objects:
#             return Response(
#                 {
#                     "message": "QR Code not detected or unreadable.",
#                     "status": "error",
#                     "data": None
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         # Extract QR content
#         decoded_qr_data = decoded_objects[0].data.decode("utf-8").strip()
#         print("Decoded QR Data:", decoded_qr_data)  # Debugging

#         # Extract roll_number, standard, and division from QR content
#         extracted_roll_number = None
#         extracted_standard = None
#         extracted_division = None

#         for line in decoded_qr_data.split("\n"):
#             if "roll_number" in line.lower():
#                 parts = line.split(":")
#                 if len(parts) > 1:
#                     extracted_roll_number = parts[1].strip()
#             if "standard" in line.lower():
#                 parts = line.split(":")
#                 if len(parts) > 1:
#                     extracted_standard = parts[1].strip()
#             if "division" in line.lower():
#                 parts = line.split(":")
#                 if len(parts) > 1:
#                     extracted_division = parts[1].strip()

#         if not extracted_roll_number or not extracted_standard or not extracted_division:
#             return Response(
#                 {
#                     "message": "Invalid QR Code format. Required fields missing.",
#                     "status": "error",
#                     "data": None
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         print(f"Extracted Roll Number: {extracted_roll_number}, Standard: {extracted_standard}, Division: {extracted_division}")

#         # Find student by roll_number, standard, and division (Exact match)
#         student = StudentProfile.objects.filter(
#             roll_number=extracted_roll_number,
#             standard=extracted_standard,
#             division=extracted_division
#         ).first()

#         if not student:
#             return Response(
#                 {
#                     "message": f"No student found with Roll Number: {extracted_roll_number}, Standard: {extracted_standard}, Division: {extracted_division}.",
#                     "status": "error",
#                     "data": None
#                 },
#                 status=status.HTTP_404_NOT_FOUND
#             )

#         # Get current IST time
#         india_tz = pytz.timezone("Asia/Kolkata")
#         current_time = now().astimezone(india_tz)
#         today = current_time.date()

#         # Function to format time for response
#         def format_time(dt):
#             return dt.astimezone(india_tz).strftime("%I:%M %p") if dt else None

#         # Create or update attendance record
#         attendance, created = StudentAttendance.objects.get_or_create(
#             student=student,
#             date=today,
#             defaults={
#                 "student_name": f"{student.first_name} {student.last_name}",
#                 "standard": student.standard,
#                 "division": student.division,
#                 "roll_number": student.roll_number,  # Ensuring consistency
#             }
#         )

#         if created or not attendance.in_time:
#             # If it's a new record or first scan, set in_time
#             attendance.in_time = current_time
#             attendance.save()
#             return Response(
#                 {
#                     "message": "In-Time marked successfully.",
#                     "status": "success",
#                     "data": {
#                         "student_id": student.id,
#                         "student_name": attendance.student_name,
#                         "roll_number": attendance.roll_number,
#                         "standard": attendance.standard,
#                         "division": attendance.division,
#                         "date": str(attendance.date),
#                         "in_time": format_time(attendance.in_time),
#                         "out_time": format_time(attendance.out_time),
#                     }
#                 },
#                 status=status.HTTP_201_CREATED
#             )

#         elif not attendance.out_time:
#             # If in_time exists but out_time is missing, set out_time
#             attendance.out_time = current_time
#             attendance.save()
#             return Response(
#                 {
#                     "message": "Out-Time marked successfully.",
#                     "status": "success",
#                     "data": {
#                         "student_id": student.id,
#                         "student_name": attendance.student_name,
#                         "roll_number": attendance.roll_number,
#                         "standard": attendance.standard,
#                         "division": attendance.division,
#                         "date": str(attendance.date),
#                         "in_time": format_time(attendance.in_time),
#                         "out_time": format_time(attendance.out_time),
#                     }
#                 },
#                 status=status.HTTP_200_OK
#             )

#         else:
#             # If both in_time and out_time exist, return completed message
#             return Response(
#                 {
#                     "message": "Attendance already completed for today.",
#                     "status": "success",
#                     "data": {
#                         "student_id": student.id,
#                         "student_name": attendance.student_name,
#                         "roll_number": attendance.roll_number,
#                         "standard": attendance.standard,
#                         "division": attendance.division,
#                         "date": str(attendance.date),
#                         "in_time": format_time(attendance.in_time),
#                         "out_time": format_time(attendance.out_time),
#                     }
#                 },
#                 status=status.HTTP_200_OK
#             )
        

from datetime import date
import cv2
import numpy as np
import face_recognition
from django.utils.timezone import now, localtime
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from student_profile.models import StudentProfile
from .models import StudentAttendance
import pytz

class LiveGroupPhotoAttendanceView(viewsets.ViewSet):
    parser_classes = (MultiPartParser, FormParser)

    @action(detail=False, methods=['post'], url_path='mark_attendance')
    def mark_attendance(self, request):
        group_photo = request.FILES.get("group_photo")
        school_id = request.data.get("school")

        if not group_photo:
            return Response({
                "message": "group_photo is required.",
                "status": "error"
            }, status=400)

        try:
            np_img = np.frombuffer(group_photo.read(), np.uint8)
            frame = cv2.imdecode(np_img, cv2.IMREAD_COLOR)
        except Exception as e:
            return Response({"message": "Failed to process image.", "error": safe_error(e)}, status=400)

        if frame is None:
            return Response({"message": "Could not decode image."}, status=400)

        face_locations = face_recognition.face_locations(frame)
        face_encodings = face_recognition.face_encodings(frame, face_locations)

        if not face_encodings:
            return Response({"message": "No recognizable faces found in group photo."}, status=400)

        india_tz = pytz.timezone("Asia/Kolkata")
        current_time = localtime(now(), india_tz)
        time_string = current_time.strftime("%Y-%m-%d %H:%M:%S")
        today = current_time.date()
        day_name = current_time.strftime('%A')

        matched_students = []

        all_students = StudentProfile.objects.filter(school_id=school_id)

        for student in all_students:
            if not student.student_photo:
                continue

            try:
                student_img = face_recognition.load_image_file(io.BytesIO(read_file_bytes(student.student_photo)))
                student_encodings = face_recognition.face_encodings(student_img)
                if not student_encodings:
                    continue

                student_encoding = student_encodings[0]
                match_found = any(
                    face_recognition.compare_faces([student_encoding], group_face_encoding, tolerance=0.6)[0]
                    for group_face_encoding in face_encodings
                )

                if match_found:
                    attendance, created = StudentAttendance.objects.get_or_create(
                        student=student,
                        date=today,
                    )

                    if created:
                        # First match today: Set in_time
                        attendance.in_time = time_string
                        attendance.day = day_name
                        attendance.student_name = f"{student.first_name} {student.last_name}"
                        attendance.standard, attendance.division = current_class_values(student)
                        attendance.class_name = f"{attendance.standard} {attendance.division}"
                        attendance.roll_number = student.roll_number
                        attendance.school = student.school
                        attendance.save()
#                     else:
#                         attendance_in_time =attendance.in_time
#                         print("attendance_in_time",attendance_in_time)
#                         # Convert to datetime objects
#                         print("t1 t2")
#                         fmt = "%H:%M"
#                         try:
#                             t1 = datetime.strptime(attendance_in_time, fmt)
#                             t2 = datetime.strptime(time_string, fmt)
#                             print("t1 t2", t1, t2)

#                             diff = abs((t2 - t1).total_seconds()) / 3600
#                             print("diff", diff)

#                             is_more_than_one_minute = diff > (1 / 60)
#                             print("is_more_than_one_minute", is_more_than_one_minute)

#                             if not attendance.out_time or time_string > attendance.out_time:
#                                 attendance.out_time = time_string
#                                 attendance.save()
#                         except ValueError as e:
#                             print("❌ Error parsing time:", e)
#                         # Already marked in_time: update out_time if needed
#                         if not attendance.out_time or time_string > attendance.out_time:
#                             attendance.out_time = time_string
#                             attendance.save()
# # 
                    
                    else:
                        attendance_in_time = attendance.in_time  # this is a string like "2025-05-19 11:34:36"
                        debug_log("attendance_in_time", attendance_in_time)

                        try:
                            # Parse the stored datetime string
                            t1 = datetime.strptime(attendance_in_time, "%Y-%m-%d %H:%M:%S")
                            t2 = datetime.strptime(time_string, "%Y-%m-%d %H:%M:%S")
                            # t1 = datetime.strptime(attendance_in_time, "%Y-%m-%d %H:%M:%S")

                            # Parse time_string (must be in "%H:%M" format)
                            # t2_time = datetime.strptime(time_string, "%H:%M").time()

                            # Combine date from t1 and time from time_string
                            # t2 = datetime.combine(t1.date(), t2_time)

                            debug_log("t1 t2", t1, t2)

                            # Calculate the time difference in hours
                            diff = abs((t2 - t1).total_seconds()) / 3600
                            debug_log("diff", diff)

                            # Check if difference is more than 1 minute
                            is_more_than_one_minute = diff > (1/60 )
                            debug_log("is_more_than_one_minute", is_more_than_one_minute)

                            # Save out_time if needed
                            if not attendance.out_time or time_string > attendance.out_time:
                                if is_more_than_one_minute:

                                    attendance.out_time = time_string
                                    attendance.save()

                        except ValueError as e:
                            debug_log("❌ Error parsing time:", e)



                    matched_students.append({
                        "id": student.id,
                        "name": f"{student.first_name} {student.last_name}",
                        "roll_number": student.roll_number,
                        "in_time": attendance.in_time,
                        "out_time": attendance.out_time,
                    })

            except Exception:
                continue

        return Response({
            "message": "Group photo processed. Present students updated.",
            "status": "success",
            "present_students": matched_students,
            "date": str(today),
        }, status=200)





class StudentAttendanceRetrieveView(APIView):
    def post(self, request):
        student_id = request.data.get("student_id")
        month = request.data.get("month")  # Expected format: 'yyyy-mm'

        # ✅ Validate required fields
        if not student_id or not month:
            return Response(
                {
                    "message": "Both 'student_id' and 'month' (yyyy-mm) are required.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Convert input month to datetime object
            month_date = datetime.strptime(month, "%Y-%m")
        except ValueError:
            return Response(
                {
                    "message": "Invalid month format. Please use 'yyyy-mm'.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # ✅ Fetch attendance for the given student and month
        attendance_records = StudentAttendance.objects.filter(
            student_id=student_id,
            date__year=month_date.year,
            date__month=month_date.month
        )

        if not attendance_records.exists():
            return Response(
                {
                    "message": f"No attendance records found for Student ID '{student_id}' in {month}.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # ✅ Convert UTC time to Indian Time (IST) and format it to 12-hour format (AM/PM)
        india_tz = pytz.timezone("Asia/Kolkata")

        def format_time(utc_time):
            if utc_time:
                return utc_time.astimezone(india_tz).strftime("%I:%M %p")  # Convert to IST and format
            return None

        formatted_data = []
        for record in attendance_records:
            formatted_data.append({
                "student_name": record.student_name,
                "student_id": record.student_id,
                "date": str(record.date),
                "in_time": (record.in_time),
                "out_time": (record.out_time),
            })
        
        
        for entry in formatted_data:
            in_time_obj = datetime.strptime(entry['in_time'], "%Y-%m-%d %H:%M:%S.%f")
            out_time_obj = datetime.strptime(entry['out_time'], "%Y-%m-%d %H:%M:%S.%f")
            entry['in_time'] = in_time_obj.strftime("%I:%M %p")
            entry['out_time'] = out_time_obj.strftime("%I:%M %p")

        debug_log("formatted_data",formatted_data)  
        return Response(
            {
                "message": "Student attendance retrieved successfully.",
                "status": "success",
                "data": formatted_data
            },
            status=status.HTTP_200_OK
        )
    
    
class RetrieveAllStudentAttendanceView(APIView):
    """
    Retrieve student attendance: In-time, Out-time, A, WO, PH. Allows current month till today. Rejects future months.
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

        # ✅ Fetch all PH (Public Holiday) dates from SchoolLeaveCalendar
        # holiday_qs = SchoolLeaveCalendar.objects.filter(
        #     school_id=school_id,
        #     is_active=True,
        #     date__range=(start_date, end_date),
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
        # ✅ Fetch all students
        students = StudentProfile.objects.filter(school_id=school_id)

        attendance_data = []

        for student in students:
            report_start_date = start_date
            total_days = (end_date - report_start_date).days + 1
            all_dates = [report_start_date + timedelta(days=i) for i in range(total_days)]

            student_attendance = StudentAttendance.objects.filter(
                student=student,
                date__range=[report_start_date, end_date]
            )

            attendance_map = {att.date: att for att in student_attendance}
            attendance_details = {}
            present_days = 0
            absent_days = 0
            weekly_offs = 0
            paid_holidays = 0

            india_tz = pytz.timezone("Asia/Kolkata")

            def format_time(utc_time):
                if utc_time:
                    return utc_time.astimezone(india_tz).strftime("%I:%M %p")
                return None

            for date_obj in all_dates:
                day_key = str(date_obj.day)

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
                    attendance_details[day_key] = f"In: {(att.in_time)}, Out: {(att.out_time)}"
                    present_days += 1
                else:
                    attendance_details[day_key] = "A"
                    absent_days += 1

            attendance_data.append({
                "student_id": student.id,
                "student_name": student.first_name,
                "attendance_details": attendance_details,
                "total_days": total_days,
                "present_days": present_days,
                "absent_days": absent_days,
                "total_weekly_offs": weekly_offs,
                "paid_holidays": paid_holidays,
                "current_days": present_days + absent_days
            })

        return Response({
            "msg": "Student attendance records retrieved successfully.",
            "status": "success",
            "data": attendance_data
        }, status=status.HTTP_200_OK)
    

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import StudentAttendance, StudentProfile
from .serializers import StudentAttendanceSerializer,StudentAttendanceSerializer2  # Create this serializer
from datetime import datetime
import calendar

# class StudentAttendanceRetrievebystdView(APIView):
#     def post(self, request, *args, **kwargs):
#         data = request.data
#         standard = data.get("standard")
#         division = data.get("division")
#         month_str = data.get("month")  # Expected format: YYYY-MM

#         if not standard or not division:
#             return Response({"msg": "Standard and division are required", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

#         if not month_str:
#             return Response({"msg": "Month is required (format: YYYY-MM)", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             year, month = map(int, month_str.split("-"))
#         except ValueError:
#             return Response({"msg": "Invalid month format. Use 'YYYY-MM'", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

#         # Get all students matching standard and division
#         students = StudentProfile.objects.filter(standard=standard, division=division, is_active=True)

#         if not students.exists():
#             return Response({"msg": "No students found for this standard and division", "status": "success", "data": []}, status=status.HTTP_200_OK)

#         # Get attendance records for those students within the month
#         attendance_records = StudentAttendance.objects.filter(
#             student__in=students,
#             date__year=year,
#             date__month=month
#         ).order_by('date')

#         if not attendance_records.exists():
#             return Response({"msg": "No attendance records found", "status": "success", "data": []}, status=status.HTTP_200_OK)

#         serializer = StudentAttendanceSerializer2(attendance_records, many=True, context={"request": request})
#         return Response({"msg": "Attendance retrieved", "status": "success", "data": serializer.data}, status=status.HTTP_200_OK)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from datetime import datetime, timedelta, date
# from .models import StudentAttendance, StudentProfile, SchoolLeaveCalendar

class StudentAttendanceRetrievebystdView(APIView):
    """
    Retrieve student attendance by standard/division for a given month or date range.
    """

    def post(self, request, *args, **kwargs):
        data = request.data
        standard = data.get("standard")
        division = data.get("division")
        month_str = data.get("month")
        start_date = data.get("start_date")
        end_date = data.get("end_date")
        today = today_ist()

        if not standard or not division:
            return Response({"msg": "Standard and division are required", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        if not month_str and (not start_date or not end_date):
            return Response({"msg": "Provide either a month or start and end date", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            if start_date and end_date:
                start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
                if start_date > today or end_date > today:
                    return Response({"msg": "Cannot fetch future attendance", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)
            else:
                year, month = map(int, month_str.split("-"))
                start_date = date(year, month, 1)
                end_date = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                if start_date > today.replace(day=1):
                    return Response({"msg": "Cannot fetch future month", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)
                if year == today.year and month == today.month:
                    end_date = today
        except ValueError:
            return Response({"msg": "Invalid date format", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        school_id = data.get('school') or data.get('school_id') or getattr(request.user, 'school_id', None)
        if not school_id:
            return Response({'msg': 'School ID is required.', 'status': 'error'}, status=400)
        students = students_for_class(school_id, standard, division, data.get('academic_year'), active_only=False)

        if not students.exists():
            return Response({"msg": "No students found", "status": "success", "data": []}, status=status.HTTP_200_OK)

        # Get all PHs
                # Query leave records that overlap with the given date range
   

        leave_qs = SchoolLeaveCalendar.objects.filter(
            from_date__lte=end_date,
            to_date__gte=start_date,
            is_active=True,
            paid_holiday=True
        )

                    
        debug_log("Matched leaves:",leave_qs)
        for leave in leave_qs:
            debug_log(f"{leave.festival} from {leave.from_date} to {leave.to_date}")

        holidays = set()
        for leave in leave_qs:
            current = leave.from_date
            while current <= leave.to_date:
                holidays.add(current)
                current += timedelta(days=1)


        # holidays = set(SchoolLeaveCalendar.objects.filter(
        #     date__range=(start_date, end_date),
        #     is_active=True,
        #     paid_holiday=True
        # ).values_list('date', flat=True))

        attendance_data = []

        for student in students:
            join_date = student.admission_date or start_date
            if join_date > end_date:
                continue

            report_start = max(start_date, join_date)
            total_days = (end_date - report_start).days + 1
            all_dates = [report_start + timedelta(days=i) for i in range(total_days)]

            att_qs = StudentAttendance.objects.filter(
                student=student,
                date__range=[report_start, end_date]
            )
            att_map = {a.date: a for a in att_qs}

            daily_status = {}
            present_days = 0
            absent_days = 0
            weekly_offs = 0
            paid_holidays = 0

            for d in all_dates:
                key = str(d.day)
                
               
                debug_log(f"hd: {d}, holidays: {holidays}")

                if d in holidays:
                    daily_status[key] = "PH"
                    paid_holidays += 1
                    continue
                if d.weekday() == 6:
                    daily_status[key] = "WO"
                    weekly_offs += 1
                    continue

                att = att_map.get(d)
                if att and att.in_time and att.out_time:
                    in_time_str = att.in_time.strftime("%I:%M:%S %p") if hasattr(att.in_time, 'strftime') else str(att.in_time)
                    out_time_str = att.out_time.strftime("%I:%M:%S %p") if hasattr(att.out_time, 'strftime') else str(att.out_time)
                    daily_status[key] = f"In: {in_time_str}, Out: {out_time_str}"
                    present_days += 1
                else:
                    daily_status[key] = "A"
                    absent_days += 1

            student_name=student.first_name+ " "+student.middle_name+ " "+student.last_name
            attendance_data.append({
                "student_id": student.id,
                "student_name": student_name,  # Adjust based on your field
                "attendance_details": daily_status,
                "total_days": total_days,
                "present_days": present_days,
                "absent_days": absent_days,
                "weekly_offs": weekly_offs,
                "paid_holidays": paid_holidays,
                "current_days": present_days + absent_days
            })

        return Response({
            "msg": "Student attendance retrieved successfully",
            "status": "success",
            "data": attendance_data
        }, status=status.HTTP_200_OK)




# //////////





class StudentFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(StudentAttendance, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = StudentAttendanceSerializer2(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


# 




#/////////////////////////////////////////////////////////////////////////////////////////////
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from datetime import datetime
from django.utils.timezone import localtime, now
from .models import StudentProfile, StudentAttendance, schoolDetails  # Ensure schoolDetails is imported

class AttendanceSummaryAPIView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        standard = request.data.get("standard")
        division = request.data.get("division")
        date_str = request.data.get("date")  # optional

        if not school_id or not standard or not division:
            return Response({
                "message": "school, standard, and division are required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check if school exists
        if not schoolDetails.objects.filter(id=school_id).exists():
            return Response({
                "message": "Invalid school ID. School not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        # Parse date or use today
        try:
            if date_str:
                query_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            else:
                query_date = localtime(now()).date()
        except Exception:
            return Response({
                "message": "Invalid date format. Use YYYY-MM-DD.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        all_students = students_for_class(school_id, standard, division, request.data.get('academic_year'), active_only=False)

        if not all_students.exists():
            return Response({
                "message": "No students found for given school, standard, and division.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        present_attendance = StudentAttendance.objects.filter(
            school_id=school_id,
            student_id__in=all_students.values('id'),
            date=query_date
        ).select_related('student')

        present_student_ids = set(att.student.id for att in present_attendance)

        result_list = []
        for student in all_students:
            status_str = "present" if student.id in present_student_ids else "absent"
            result_list.append({
                "name": f"{student.first_name} {student.last_name}",
                "roll_number": student.roll_number,
                "status": status_str
            })

        return Response({
            "date": str(query_date),
            "school_id": school_id,
            "standard": standard,
            "division": division,
            "total_students": all_students.count(),
            "present_count": sum(1 for s in result_list if s['status'] == 'present'),
            "absent_count": sum(1 for s in result_list if s['status'] == 'absent'),
            "students": result_list,
            "status": "success"
        }, status=status.HTTP_200_OK)
