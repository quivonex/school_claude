from school_attendance.academic_year import current_class_values
from school_attendance.utils import debug_log, safe_error  # batch 5
from school_attendance.academic_year import find_classroom, get_classroom
from accounts.utils import is_admin, own_profile_id
from django.forms import ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

from school_profile.filters import apply_filters
from school_classroom.models import Classroom
from .models import teacher_leave_appDetails
from school_class_teacher.models import teacherProfile
from .serializers import teacher_leave_appDetailsSerializer


# class teacher_leave_appCreateView(APIView):
#     parser_classes = (MultiPartParser, FormParser, JSONParser)

#     def post(self, request):
#         serializer = teacher_leave_appDetailsSerializer(data=request.data, context={'request': request})
#         if serializer.is_valid():
#             serializer.save()
#             return Response(
#                 {
#                     'msg': 'teacher_leave created successfully.',
#                     'status': 'success',
#                     'data': [serializer.data],
#                 },
#                 status=status.HTTP_201_CREATED,
#             )
#         return Response(
#             {
#                 'msg': 'Failed to create teacher_leave_app.',
#                 'status': 'error',
#                 'errors': [serializer.errors],
#             },
#             status=status.HTTP_400_BAD_REQUEST,
#         )
from datetime import datetime, timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .models import teacher_leave_appDetails

from .serializers import teacher_leave_appDetailsSerializer

class teacher_leave_appCreateView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        data = request.data.copy()
        if own_profile_id(request, 'TEACHER'):  # batch 2: a teacher applies for themselves
            data['user'] = own_profile_id(request, 'TEACHER')
        serializer = teacher_leave_appDetailsSerializer(data=data, context={'request': request})
        if serializer.is_valid():
            leave_type = serializer.validated_data['leave_type']
            teacher = serializer.validated_data['user']  # ForeignKey to teacherProfile
            start_date = serializer.validated_data['start_date']
            end_date = serializer.validated_data['end_date']

            # Calculate number of leave days
            total_leave_days = (end_date - start_date).days + 1  # Inclusive of start and end date

            # Deduct leave based on type
            if leave_type == "Casual":
                if teacher.no_casual_leave >= total_leave_days:
                    teacher.no_casual_leave -= total_leave_days
                else:
                    return Response(
                        {'msg': f'Insufficient casual leaves. Available: {teacher.no_casual_leave}', 'status': 'error'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            elif leave_type == "Sick":
                if teacher.no_sick_leave >= total_leave_days:
                    teacher.no_sick_leave -= total_leave_days
                else:
                    return Response(
                        {'msg': f'Insufficient sick leaves. Available: {teacher.no_sick_leave}', 'status': 'error'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            elif leave_type == "Paid":
                if teacher.no_paid_leave >= total_leave_days:
                    teacher.no_paid_leave -= total_leave_days
                else:
                    return Response(
                        {'msg': f'Insufficient paid leaves. Available: {teacher.no_paid_leave}', 'status': 'error'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            teacher.save()  # Save updated leave count
            serializer.save()  # Save the leave request

            return Response(
                {
                    'msg': f'Leave created successfully. {total_leave_days} days deducted.',
                    'status': 'success',
                    'data': serializer.data,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            {
                'msg': 'Failed to create leave request.',
                'status': 'error',
                'errors': serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )



class TeacherLeaveAppRetrieveView(APIView):
    def post(self, request):
        try:
            user_id = own_profile_id(request, "TEACHER") or request.data.get("user_id")  # batch 2: teacher = self

            if not user_id:
                return Response(
                    {"msg": "User ID is required.", "status": "error"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Fetch all leave applications for the given user_id
            teacher_leave_apps = teacher_leave_appDetails.objects.filter(user_id=user_id)

            if not teacher_leave_apps.exists():
                return Response(
                    {"msg": "No leave applications found for this user.", "status": "error"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            serializer = teacher_leave_appDetailsSerializer(teacher_leave_apps, many=True, context={'request': request})
            
            return Response(
                {
                    "msg": "Leave applications retrieved successfully.",
                    "status": "success",
                    "data": serializer.data,
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"msg": safe_error(e), "status": "error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    

class teacher_leave_appUpdateView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        try:
            id = request.data.get("id")
            teacher_leave_app = teacher_leave_appDetails.objects.get(id=id)
        except teacher_leave_appDetails.DoesNotExist:
            return Response(
                {
                    'msg': 'teacher_leave_app not found.',
                    'status': 'error',
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = teacher_leave_appDetailsSerializer(teacher_leave_app, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'msg': 'teacher_leave_app updated successfully.',
                    'status': 'success',
                    'data': [serializer.data],
                },
                status=status.HTTP_200_OK,
            )
        return Response(
            {
                'msg': 'Failed to update teacher_leave_app.',
                'status': 'error',
                'errors': [serializer.errors],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    
    from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import teacher_leave_appDetails
from .serializers import teacher_leave_appDetailsSerializer

class PendingLeaveRequestsView(APIView):  # ✅ Make sure this is at the top level
    def post(self, request):
        pending_leaves = teacher_leave_appDetails.objects.filter(status="Pending")
        if not pending_leaves.exists():
            return Response(
                {
                    'msg': 'No pending leave requests.',
                    'status': 'success',
                    'data': [],
                },
                status=status.HTTP_200_OK,
            )

        serializer = teacher_leave_appDetailsSerializer(pending_leaves, many=True, context={'request': request})
        return Response(
            {
                'msg': 'Pending leave requests retrieved successfully.',
                'status': 'success',
                'data': serializer.data,
            },
            status=status.HTTP_200_OK,
        )
    

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import teacher_leave_appDetails
from .serializers import teacher_leave_appDetailsSerializer
from school_profile.models import AdminProfile, schoolDetails
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

class LeaveApprovalView(APIView):
    """
    API for Admin to Approve or Reject Leave Requests.
    """

    def post(self, request):
        # ✅ Step 1: Check if user is admin
        # if not request.user.is_staff:  # Admin check
        #     return Response(
        #         {"error": "Unauthorized access. Only admin can approve/reject leaves."},
        #         status=status.HTTP_403_FORBIDDEN,
        #     )


        debug_log("🔹 Request received. Checking authentication...")
        debug_log("Request Data:", request.data)  # Print received data
        # Batch 2: the approving admin is the logged-in user (was request.data['username']).
        if not is_admin(request):
            return Response(
                {"error": "Unauthorized access. Only admin can approve/reject leaves."},
                status=status.HTTP_403_FORBIDDEN,
            )


        leave_id = request.data.get("leave_id")
        action = request.data.get("action")  # "approve" or "reject"

        if not leave_id or action not in ["approve", "reject"]:
            return Response(
                {"error": "Invalid request. Provide leave_id and action ('approve' or 'reject')."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            leave_request = teacher_leave_appDetails.objects.get(id=leave_id)

            # ✅ Step 2: Get Teacher Profile (Fix ForeignKey issue)
            teacher = leave_request.user  # ForeignKey se teacherProfile milega
            total_leave_days = (leave_request.end_date - leave_request.start_date).days + 1

            if action == "approve":
                leave_request.status = "Approved"
                leave_request.save()
                return Response({"message": "Leave approved successfully."}, status=status.HTTP_200_OK)

            elif action == "reject":
                # ✅ Step 3: Revert Deducted Leaves
                if leave_request.leave_type == "Casual":
                    teacher.no_casual_leave += total_leave_days
                elif leave_request.leave_type == "Sick":
                    teacher.no_sick_leave += total_leave_days
                elif leave_request.leave_type == "Paid":
                    teacher.no_paid_leave += total_leave_days
                
                teacher.save()  # Save updated leave balance
                leave_request.status = "Rejected"
                leave_request.save()

                return Response({"message": "Leave rejected. Reverted leave balance."}, status=status.HTTP_200_OK)

        except teacher_leave_appDetails.DoesNotExist:
            return Response({"error": "Leave request not found."}, status=status.HTTP_404_NOT_FOUND)





class LeaveListView(APIView):
    """
    API to fetch leave requests based on user ID (if provided), else return all teacher leaves.
    """

    def post(self, request):
        user_id = request.data.get("user_id")  # JSON se user ID fetch karo

        if not user_id:
            return Response({"error": "user_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        leave_requests = teacher_leave_appDetails.objects.filter(user_id=user_id)

        if not leave_requests.exists():
            return Response({"error": "No leave request found for this user."}, status=status.HTTP_404_NOT_FOUND)

        # If no user_id is provided, fetch all leave requests
        else:
            leave_requests = teacher_leave_appDetails.objects.all()

            # If no leave requests available
            if not leave_requests.exists():
                return Response({"leave_requests": []}, status=status.HTTP_200_OK)

        # Prepare the leave requests data
        data = []
        for leave in leave_requests:
            data.append({
                "id": leave.id,
                "teacher_name": leave.user.username,  # Teacher's name
                "leave_type": leave.leave_type,  # Type of leave
                "start_date": str(leave.start_date),
                "end_date": str(leave.end_date),
                "status": leave.status,  # Approved/Pending/Rejected
                "reason": leave.reason,
            })

        # Return leave requests in desired format
        return Response({"leave_requests": data}, status=status.HTTP_200_OK)






#  For Student

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .models import student_leave_appDetails
from student_profile.models import StudentProfile
from .serializers import student_leave_appDetailsSerializer

# ------------------- LEAVE REQUEST CREATION (FOR STUDENTS) -------------------

class student_leave_appCreateView(APIView):
    def post(self, request):
        try:
            school_id=request.data.get('school_id')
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
            student_id = own_profile_id(request, "STUDENT") or request.data.get("student")  # batch 2: student = self
            debug_log("student_id",student_id)
            
            if not student_id:
                return Response(
                    {"msg": "Student ID is required.", "status": "error"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Validate if student exists
            try:
                student = StudentProfile.objects.get(id=student_id, school_id=school_id)
            
                # print("student",student)
            except StudentProfile.DoesNotExist:
                return Response(
                    {"msg": "Student not found.", "status": "error"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Fetch standard and division from StudentProfile
            student_standard, student_division = current_class_values(student)

            # Debugging logs (remove in production)
            debug_log(f"Student Standard: {student_standard}, Division: {student_division}")

            # Get classroom details and find class teacher
            # Batch 4: the student's own classroom (year + school aware fallback)
            classroom = student.classroom or find_classroom(student.school_id, student_standard, student_division)

            if not classroom:
                return Response(
                    {
                        "msg": "Classroom not found for the given standard and division.",
                        "status": "error",
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            class_teacher = classroom.class_teacher
            if not class_teacher:
                return Response(
                    {
                        "msg": "Class teacher not assigned for this classroom.",
                        "status": "error",
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Prepare data for serializer
            data = {
                "leave_type": request.data.get("leave_type"),
                "student": student.id,
                "start_date": request.data.get("start_date"),
                "end_date": request.data.get("end_date"),
                "reason": request.data.get("reason"),
                "status": "Pending",  # Initially pending for class teacher approval
            }

            # Serialize and validate data
            serializer = student_leave_appDetailsSerializer(data=data, context={"request": request})
            if serializer.is_valid():
                leave_request = serializer.save()

                response_data = {
                    "id": leave_request.id,
                    "leave_type": leave_request.leave_type,
                    "start_date": str(leave_request.start_date),
                    "end_date": str(leave_request.end_date),
                    "reason": leave_request.reason,
                    "status": leave_request.status,
                    "student": student.id,
                    "class_teacher": class_teacher.id,
                }
                return Response(
                    {
                        "msg": "Leave created successfully and sent to the class teacher.",
                        "status": "success",
                        "data": response_data,
                    },
                    status=status.HTTP_201_CREATED,
                )

            return Response(
                {
                    "msg": "Failed to create leave request.",
                    "status": "error",
                    "errors": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:
            return Response(
                {
                    "msg": "An unexpected error occurred.",
                    "status": "error",
                    "error_details": safe_error(e),
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# ------------------- LEAVE REQUEST RETRIEVAL (FOR STUDENTS) -------------------
class student_leave_appRetrieveView(APIView):
    def post(self, request):
        try:
            student_id = own_profile_id(request, 'STUDENT') or request.data.get('student')  # batch 2: student = self
            if not student_id:
                return Response({'leave_requests': []}, status=status.HTTP_400_BAD_REQUEST)

            # Validate if the student exists
            try:
                student = StudentProfile.objects.get(id=student_id)
            except StudentProfile.DoesNotExist:
                return Response({'leave_requests': []}, status=status.HTTP_404_NOT_FOUND)

            # Get all leave requests for this student
            leave_requests = student_leave_appDetails.objects.filter(student=student)

            if not leave_requests.exists():
                return Response({'leave_requests': []}, status=status.HTTP_200_OK)

            # Serialize leave requests
            serializer = student_leave_appDetailsSerializer(leave_requests, many=True, context={'request': request})
            return Response({'leave_requests': serializer.data}, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {'msg': 'An unexpected error occurred.', 'status': 'error', 'error_details': safe_error(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# ------------------- LEAVE REQUEST RETRIEVAL (FOR CLASS TEACHER) -------------------

# class TeacherLeaveRequestsView(APIView):
#     def post(self, request):
#         try:
#             teacher_id = request.data.get('teacher')

#             # ✅ Step 1: Validate Teacher ID
#             if not teacher_id:
#                 return Response(
#                     {'msg': 'Teacher ID is required.', 'status': 'error'},
#                     status=status.HTTP_400_BAD_REQUEST,
#                 )

#             # ✅ Step 2: Get the Classroom Assigned to This Teacher
#             classroom = Classroom.objects.filter(class_teacher_id=teacher_id).first()
#             if not classroom:
#                 return Response(
#                     {'msg': 'No classroom assigned to this teacher.', 'status': 'error'},
#                     status=status.HTTP_404_NOT_FOUND,
#                 )

#             # ✅ Step 3: Get Students from This Teacher’s Class
#             students = StudentProfile.objects.filter(classroom_id=classroom.pk, school_id=classroom.school_id, is_active=True)
#             if not students.exists():
#                 return Response(
#                     {'msg': 'No students found in the assigned class.', 'status': 'error'},
#                     status=status.HTTP_404_NOT_FOUND,
#                 )

#             student_ids = students.values_list('id', flat=True)

#             # ✅ Step 4: Get Only "Pending" Leave Requests
#             leave_requests = student_leave_appDetails.objects.filter(
#                 student_id__in=student_ids, 
#                 status='pending'  # Filter only pending leave requests
#             ).select_related('student')

#             if not leave_requests.exists():
#                 return Response(
#                     {'msg': 'No pending leave requests found for this class.', 'status': 'error'},
#                     status=status.HTTP_404_NOT_FOUND,
#                 )

#             # ✅ Step 5: Prepare Response Data with Full Student Name
#             leave_data = [
#                 {
#                     'id': leave.id,
#                     'student_id': leave.student.id,
#                     'student_name': " ".join(
#                         filter(None, [leave.student.first_name, leave.student.middle_name, leave.student.last_name])
#                     ),  # Concatenate first, middle, and last name properly
#                     'reason': leave.reason,
#                     'start_date': leave.start_date,
#                     'end_date': leave.end_date,
#                     'status': leave.status
#                 }
#                 for leave in leave_requests
#             ]

#             return Response(
#                 {'msg': 'Pending leave requests retrieved successfully.', 'status': 'success', 'data': leave_data},
#                 status=status.HTTP_200_OK,
#             )

#         except Exception as e:
#             return Response(
#                 {'msg': 'An unexpected error occurred.', 'status': 'error', 'error_details': str(e)},
#                 status=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             )


from datetime import datetime
from rest_framework.exceptions import ValidationError

class TeacherLeaveRequestsView(APIView):
    def post(self, request):
        try:
            teacher_id = own_profile_id(request, 'TEACHER') or request.data.get('teacher')  # batch 2: teacher = self
            from_date_str = request.data.get('from_date')  # e.g., "2024-05-01"
            to_date_str = request.data.get('to_date')      # e.g., "2024-05-15"

            # ✅ Validate Teacher ID
            if not teacher_id:
                return Response(
                    {'msg': 'Teacher ID is required.', 'status': 'error'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # ✅ Parse and validate dates (optional but recommended)
            from_date = None
            to_date = None
            if from_date_str:
                try:
                    from_date = datetime.strptime(from_date_str, "%Y-%m-%d").date()
                except ValueError:
                    raise ValidationError("Invalid from_date format. Use YYYY-MM-DD.")

            if to_date_str:
                try:
                    to_date = datetime.strptime(to_date_str, "%Y-%m-%d").date()
                except ValueError:
                    raise ValidationError("Invalid to_date format. Use YYYY-MM-DD.")

            # ✅ Get Classroom
            classroom = Classroom.objects.filter(class_teacher_id=teacher_id).first()
            if not classroom:
                return Response(
                    {'msg': 'No classroom assigned to this teacher.', 'status': 'error'},
                    status=status.HTTP_404_NOT_FOUND,
                )

            students = StudentProfile.objects.filter(standard=classroom.standard, division=classroom.division)
            if not students.exists():
                return Response(
                    {'msg': 'No students found in the assigned class.', 'status': 'error'},
                    status=status.HTTP_404_NOT_FOUND,
                )

            student_ids = students.values_list('id', flat=True)

            # ✅ Base query
            leave_requests = student_leave_appDetails.objects.filter(
                student_id__in=student_ids,
                status='pending'
            )

            # ✅ Apply date range filter
            if from_date:
                leave_requests = leave_requests.filter(start_date__gte=from_date)
            if to_date:
                leave_requests = leave_requests.filter(end_date__lte=to_date)

            leave_requests = leave_requests.select_related('student')

            if not leave_requests.exists():
                return Response(
                    {'msg': 'No pending leave requests found for this class in the given date range.', 'status': 'error'},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # ✅ Format response
            leave_data = [
                {
                    'id': leave.id,
                    'student_id': leave.student.id,
                    'student_name': " ".join(
                        filter(None, [leave.student.first_name, leave.student.middle_name, leave.student.last_name])
                    ),
                    'reason': leave.reason,
                    'start_date': leave.start_date,
                    'end_date': leave.end_date,
                    'status': leave.status
                }
                for leave in leave_requests
            ]

            return Response(
                {'msg': 'Pending leave requests retrieved successfully.', 'status': 'success', 'data': leave_data},
                status=status.HTTP_200_OK,
            )

        except ValidationError as ve:
            return Response({'msg': str(ve), 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {'msg': 'An unexpected error occurred.', 'status': 'error', 'error_details': safe_error(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )



class ClassTeacherLeaveApprovalView(APIView):
    def post(self, request):
        try:
            teacher_id = own_profile_id(request, 'TEACHER') or request.data.get('teacher')  # batch 2: teacher = self
            leave_id = request.data.get('id')
            new_status = request.data.get('status')

            # Validate required fields
            if not teacher_id or not leave_id or not new_status:
                return Response(
                    {'msg': 'Teacher ID, Leave ID, and Status are required.', 'status': 'error'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Validate if leave request exists
            try:
                leave_request = student_leave_appDetails.objects.get(id=leave_id)
            except student_leave_appDetails.DoesNotExist:
                return Response(
                    {'msg': 'Leave request not found.', 'status': 'error'},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Validate if student exists
            try:
                student = StudentProfile.objects.get(id=leave_request.student.id)
            except StudentProfile.DoesNotExist:
                return Response(
                    {'msg': 'Student not found.', 'status': 'error'},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Get classroom details
            try:
                classroom = student.classroom or get_classroom(student.school_id, student.standard, student.division)  # batch 4
            except Classroom.DoesNotExist:
                return Response(
                    {'msg': 'Classroom not found for the student.', 'status': 'error'},
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Check if the teacher is the assigned class teacher
            if classroom.class_teacher.id != int(teacher_id):
                return Response(
                    {'msg': 'You are not authorized to approve/reject this leave request.', 'status': 'error'},
                    status=status.HTTP_403_FORBIDDEN,
                )

            # Ensure the new status is valid
            if new_status not in ['Approved', 'Rejected']:
                return Response(
                    {'msg': 'Invalid status. Allowed values: "Approved" or "Rejected".', 'status': 'error'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Update leave status
            leave_request.status = new_status
            leave_request.save()

            return Response(
                {
                    'msg': f'Leave request {new_status.lower()} successfully.',
                    'status': 'success',
                    'data': [{
                        'id': leave_request.id,
                        'student_id': leave_request.student.id,
                        'leave_type': leave_request.leave_type,
                        'start_date': str(leave_request.start_date),
                        'end_date': str(leave_request.end_date),
                        'reason': leave_request.reason,
                        'status': leave_request.status,
                    }],
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {'msg': 'An unexpected error occurred.', 'status': 'error', 'error_details': safe_error(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )




class teacher_leave_FilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(teacher_leave_appDetails, filters)
            

            # Serialize the filtered data
            serializer = teacher_leave_appDetailsSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

# //



class student_leave_FilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(student_leave_appDetails, filters)
            

            # Serialize the filtered data
            serializer = student_leave_appDetailsSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

# //