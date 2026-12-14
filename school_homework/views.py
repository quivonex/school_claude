from school_attendance.utils import debug_log, safe_error  # batch 5
from school_attendance.academic_year import get_classroom
from django.forms import ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from accounts.models import User
from school_profile.filters import apply_filters
from school_profile.serializers import schoolDetailsSerializer
from .models import SubjectMaster
from .serializers import SubjectMasterSerializer

# 1. Create Subject
class CreateSubjectAPIView(APIView):
    def post(self, request, *args, **kwargs):
        serializer = SubjectMasterSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "Subject created successfully", "data": serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# 2. Retrieve Subject by ID
class RetrieveSubjectAPIView(APIView):
    def post(self, request, *args, **kwargs):
        subject_id = request.data.get("id")
        if not subject_id:
            return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        
        try:
            subject = SubjectMaster.objects.get(id=subject_id)
            serializer = SubjectMasterSerializer(subject)
            return Response({"message": "Subject retrieved successfully", "data": serializer.data}, status=status.HTTP_200_OK)
        except SubjectMaster.DoesNotExist:
            return Response({"error": "Subject not found"}, status=status.HTTP_404_NOT_FOUND)

# 3. Update Subject by ID
class UpdateSubjectAPIView(APIView):
    def post(self, request, *args, **kwargs):
        subject_id = request.data.get("id")
        if not subject_id:
            return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            subject = SubjectMaster.objects.get(id=subject_id)
            serializer = SubjectMasterSerializer(subject, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response({"message": "Subject updated successfully", "data": serializer.data}, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except SubjectMaster.DoesNotExist:
            return Response({"error": "Subject not found"}, status=status.HTTP_404_NOT_FOUND)



class SchoolAdminSubjectListView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        # Allow only school administrators
        if user.role != User.Role.ADMIN and user.role != User.Role.TEACHER and user.role != User.Role.STUDENT:
            return Response({
                "message": "Only school administrators and teachers can access this API.",
                "status": "error",
                "data": []
            }, status=status.HTTP_403_FORBIDDEN)

        # Get school ID from the authenticated user
        school_id = user.school_id

        if not school_id:
            return Response({
                "message": "No school is assigned to this administrator.",
                "status": "error",
                "data": []
            }, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve subjects belonging to the administrator's school
        subjects = SubjectMaster.objects.filter(
            school_id=school_id
        ).order_by("id")

        serializer = SubjectMasterSerializer(
            subjects,
            many=True,
            context={"request": request}
        )

        return Response({
            "message": "Subjects retrieved successfully.",
            "status": "success",
            "school_id": school_id,
            "total_subjects": len(serializer.data),
            "data": serializer.data
        }, status=status.HTTP_200_OK)

class SoftDeleteSubjectAPIView(APIView):
    def post(self, request, *args, **kwargs):
        subject_id = request.data.get("id")  # Get subject ID from request data

        if not subject_id:
            return Response({"error": "Subject ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            subject = SubjectMaster.objects.get(id=subject_id)
            subject.is_active = False  # Soft delete by setting is_active=False
            subject.save()
            return Response({"message": "Subject soft deleted successfully"}, status=status.HTTP_200_OK)
        except SubjectMaster.DoesNotExist:
            return Response({"error": "Subject not found"}, status=status.HTTP_404_NOT_FOUND)


# ////////////////////////////////////////////////////////////////////////////////////////////

from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TeacherTimetable, teacherProfile, schoolDetails, Classroom
from .serializers import TeacherTimetableSerializer

class BulkCreateTeacherTimetableView(APIView):
    def post(self, request):
        data = request.data.get('timetable_entries', [])  # Expecting a list of timetables
        
        if not data:
            return Response({
                "message": "Timetables list cannot be empty.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        timetable_objects = []
        errors = []

        try:
            with transaction.atomic():  # Ensures all or nothing is saved
                for entry in data:
                    debug_log("subject",entry.get('subject'))
                    subject_id = entry.get('subject')
                    try:
                        subject = SubjectMaster.objects.get(id=subject_id)
                    except SubjectMaster.DoesNotExist:
                        errors.append(f"Subject with ID {subject_id} does not exist.")
                        continue  # Skip this entry if subject not found
                    teacher_id = entry.get('class_teacher')
                    school_id = entry.get('school')
                    standard = entry.get('standard')  # Receiving standard
                    division = entry.get('division')  # Receiving division
                    day = entry.get('day_of_week')
                    start_time = entry.get('start_time')

                    # ✅ Validate teacher
                    try:
                        teacher = teacherProfile.objects.get(id=teacher_id)
                    except teacherProfile.DoesNotExist:
                        errors.append(f"Teacher with ID {teacher_id} does not exist.")
                        continue

                    # ✅ Validate school
                    try:
                        school = schoolDetails.objects.get(id=school_id)
                    except schoolDetails.DoesNotExist:
                        errors.append(f"School with ID {school_id} does not exist.")
                        continue

                    # ✅ Retrieve Classroom based on standard & division
                    try:
                        classroom = get_classroom(school, standard, division, entry.get('academic_year'))  # batch 4
                    except Classroom.DoesNotExist:
                        errors.append(f"Classroom not found for Standard {standard}, Division {division} in School ID {school_id}.")
                        continue

                    # ✅ Prevent Overlapping Schedules for the Same Teacher
                    if TeacherTimetable.objects.filter(teacher=teacher, day=day, start_time=start_time).exists():
                        errors.append(f"Timetable conflict for Teacher ID {teacher_id} on {day} at {start_time}.")
                        continue

                    # ✅ Create timetable entry
                    entry_data = {
                        "teacher": teacher,
                        "school": school,
                        "classroom": classroom,
                        "day": day,
                        "subject": subject,
                        "start_time": entry.get('start_time'),
                        "end_time": entry.get('end_time'),
                        "academic_year": entry.get('academic_year'),
                    }
                    timetable_objects.append(TeacherTimetable(**entry_data))

                # ✅ Save all valid timetable entries in bulk
                if timetable_objects:
                    TeacherTimetable.objects.bulk_create(timetable_objects)

            return Response({
                "message": "Timetable(s) created successfully!",
                "status": "success",
                "errors": errors
            }, status=status.HTTP_201_CREATED if not errors else status.HTTP_207_MULTI_STATUS)

        except Exception as e:
            debug_log("error in timetable",str(e))
            return Response({
                "message": "An error occurred while creating timetables.",
                "status": "error",
                "details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class TeacherTimetableRetrieveAllView(APIView):
    """API to retrieve all teacher timetables."""
    
    def post(self, request):
        try:
            # school_id = request.data.get('school_id')
           
            # timetables = TeacherTimetable.objects.all()
            school_id = request.data.get('school_id')

            timetables = TeacherTimetable.objects.filter(school_id=school_id)

            debug_log("timetables",timetables)
            serializer = TeacherTimetableSerializer(timetables, many=True)
            return Response({
                "msg": "Teacher timetables retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TeacherTimetableFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(TeacherTimetable, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = TeacherTimetableSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)



from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from .models import TeacherTimetable
from .serializers import TeacherTimetableSerializer

class TeacherTimetableRetrieveView(APIView):
    """API to retrieve a single teacher timetable using a POST request."""

    def post(self, request):
        try:
            timetable_id = request.data.get("id")  # Get timetable ID from request

            if not timetable_id:
                return Response({
                    "msg": "Timetable ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Retrieve single timetable by ID
            try:
                timetable = TeacherTimetable.objects.get(id=timetable_id)
                serializer = TeacherTimetableSerializer(timetable, context={'request': request})
                return Response({
                    "msg": "Teacher timetable retrieved successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_200_OK)
            except TeacherTimetable.DoesNotExist:
                return Response({
                    "msg": "Teacher timetable not found.",
                    "status": "error",
                    "data": [],
                }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        




from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from .models import TeacherTimetable
from .serializers import TeacherTimetableSerializer,UTeacherTimetableSerializer

class TeacherTimetableUpdateView(APIView):
    """API to update a single teacher timetable using a POST request."""

    def post(self, request):
        try:
            timetable_id = request.data.get("id")  # Get timetable ID from request

            if not timetable_id:
                return Response({
                    "msg": "Timetable ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                timetable = TeacherTimetable.objects.get(id=timetable_id)
            except TeacherTimetable.DoesNotExist:
                return Response({
                    "msg": "Teacher timetable not found.",
                    "status": "error",
                    "data": [],
                }, status=status.HTTP_404_NOT_FOUND)

            serializer = UTeacherTimetableSerializer(timetable, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "Teacher timetable updated successfully.",
                    "status": "success",
                    "data": serializer.data,
                }, status=status.HTTP_200_OK)

            return Response({
                "msg": "Validation failed.",
                "status": "error",
                "errors": serializer.errors,
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TeacherTimetable
from .serializers import TeacherTimetableSerializer,TeacherTimetableSerializer2

# Retrieve Timetable by Teacher
class TeacherTimetableRetrieveByTeacherView(APIView):
    """API to retrieve all timetables for a specific teacher using POST request."""

    def post(self, request):
        try:
            teacher_id = request.data.get("teacher_id")  # Get teacher ID from request

            if not teacher_id:
                return Response({
                    "msg": "Teacher ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Retrieve timetables by teacher ID
            timetables = TeacherTimetable.objects.filter(teacher_id=teacher_id)

            if not timetables.exists():
                return Response({
                    "msg": "No timetables found for this teacher.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

            serializer = TeacherTimetableSerializer2(timetables, many=True, context={'request': request})
            return Response({
                "msg": "Teacher timetables retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Retrieve Timetable by Classroom
class TeacherTimetableRetrieveByClassroomView(APIView):
    """API to retrieve all timetables for a specific classroom using POST request."""

    def post(self, request):
        try:
            school_id = request.data.get("school")  
            standard = request.data.get("standard")  # Get standard from request
            division = request.data.get("division")  # Get division from request
            
            if not standard or not division:
                return Response({
                    "msg": "Both Standard and Division are required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # 🔎 Find the classroom associated with the standard & division
            classrooms = Classroom.objects.get(standard=standard, division=division,school_id=school_id)

            # classroom_id = request.data.get("classroom_id")  # Get classroom ID from request
            classroom_id = classrooms.id
            if not classroom_id:
                return Response({
                    "msg": "Classroom ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            # Retrieve timetables by classroom ID
            timetables = TeacherTimetable.objects.filter(classroom_id=classroom_id,school_id=school_id)

            if not timetables.exists():
                return Response({
                    "msg": "No timetables found for this classroom.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_404_NOT_FOUND)

            serializer = TeacherTimetableSerializer2(timetables, many=True, context={'request': request})
            return Response({
                "msg": "Classroom timetables retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class TimetableFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(TeacherTimetable, filters)

            # Serialize the filtered data
            serializer = TeacherTimetableSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)




class SubjectFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(SubjectMaster, filters)

            # Serialize the filtered data
            serializer = SubjectMasterSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

# /////////////////////////////////////////////////////////////////////////////////////////

from .models import homeworkDetails
from .serializers import HomeworkDetailsSerializer

# class CreateHomeworkView(APIView):
    
#     """API to create homework"""

#     def post(self, request):
#         serializer = HomeworkDetailsSerializer(data=request.data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response({
#                 "msg": "Homework created successfully!",
#                 "status": "success",
#                 "data": serializer.data
#             }, status=status.HTTP_201_CREATED)
        
#         return Response({
#             "msg": "Failed to create homework.",
#             "status": "error",
#             "errors": serializer.errors
#         }, status=status.HTTP_400_BAD_REQUEST)


class CreateHomeworkView(APIView):
    """API to create homework with standard and division lookup."""

    def post(self, request):
        data = request.data

        teacher_id = data.get("teacher")
        school_id = data.get("school")
        standard = data.get("standard")
        division = data.get("division")
        subject_id = data.get("subject")

        # Validate teacher
        try:
            teacher = teacherProfile.objects.get(id=teacher_id)
        except teacherProfile.DoesNotExist:
            return Response({
                "msg": f"Teacher with ID {teacher_id} does not exist.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validate school
        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({
                "msg": f"School with ID {school_id} does not exist.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve classroom based on standard & division
        try:
            classroom = get_classroom(school, standard, division, request.data.get('academic_year'))  # batch 4
        except Classroom.DoesNotExist:
            return Response({
                "msg": f"Classroom not found for Standard {standard}, Division {division} in School ID {school_id}.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validate subject
        try:
            subject = SubjectMaster.objects.get(id=subject_id)
        except SubjectMaster.DoesNotExist:
            return Response({
                "msg": f"Subject with ID {subject_id} does not exist.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Create homework entry
        homework = homeworkDetails.objects.create(
            subject=subject,
            classroom=classroom,
            teacher=teacher,
            assigned_date=data.get("assigned_date"),
            due_date=data.get("due_date"),
            homework_description=data.get("homework_description"),
        )

        return Response({
            "msg": "Homework created successfully!",
            "status": "success",
            "data": {
                "id": homework.id,
                "subject": subject_id,
                "classroom": classroom.id,
                "teacher": teacher_id,
                "assigned_date": homework.assigned_date,
                "due_date": homework.due_date,
                "homework_description": homework.homework_description,
            }
        }, status=status.HTTP_201_CREATED)




class UpdateHomeworkView(APIView):
    """API to update homework by ID"""

    def post(self, request, *args, **kwargs):
        homework_id = request.data.get("id")  # Get homework ID from request
        if not homework_id:
            return Response({
                "msg": "Homework ID is required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            homework = homeworkDetails.objects.get(id=homework_id)
        except homeworkDetails.DoesNotExist:
            return Response({
                "msg": "Homework not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = HomeworkDetailsSerializer(homework, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "msg": "Homework updated successfully!",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        return Response({
            "msg": "Failed to update homework.",
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



class RetrieveHomeworkView(APIView):
    """API to retrieve single homework by ID"""

    def post(self, request):
        homework_id = request.data.get("id")  # Get homework ID from request
        if not homework_id:
            return Response({
                "msg": "Homework ID is required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            homework = homeworkDetails.objects.get(id=homework_id)
            serializer = HomeworkDetailsSerializer(homework)
            return Response({
                "msg": "Homework retrieved successfully!",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        except homeworkDetails.DoesNotExist:
            return Response({
                "msg": "Homework not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)
        

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import homeworkDetails
from .serializers import HomeworkDetailsSerializer

class RetrieveAllHomeworkView(APIView):
    """API to retrieve all homework records"""

    def post(self, request):
        school_id = request.data.get('school_id')

        homeworks = homeworkDetails.objects.filter(school_id=school_id)  # Fetch all homework records
        if not homeworks.exists():
            return Response({
                "msg": "No homework records found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = HomeworkDetailsSerializer(homeworks, many=True)
        return Response({
            "msg": "All homework records retrieved successfully!",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)



class RetrieveHomeworkByTeacherView(APIView):
    """API to retrieve homework records by teacher_id"""

    def post(self, request):
        teacher_id = request.data.get("teacher_id")  # Get teacher_id from request
        
        if not teacher_id:
            return Response({
                "msg": "teacher_id is required.",
                "status": "error",
                "data": []
            }, status=status.HTTP_400_BAD_REQUEST)

        homeworks = homeworkDetails.objects.filter(teacher_id=teacher_id)  # Fetch homework by teacher_id
        
        if not homeworks.exists():
            return Response({
                "msg": "No homework records found for this teacher.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = HomeworkDetailsSerializer(homeworks, many=True)
        return Response({
            "msg": "Homework records retrieved successfully!",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)



from .models import homeworkDetails
from .serializers import HomeworkDetailsSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from student_profile.models import StudentProfile



class RetrieveHomeworkByClassroomView(APIView):
    """Retrieve homework for the logged-in student's classroom."""

    permission_classes = [IsAuthenticated]

    def post(self, request):

        # Get logged-in user
        user = request.user

        # Get student profile
        try:
            student = StudentProfile.objects.get(user=user)

        except StudentProfile.DoesNotExist:
            return Response({
                "msg": "Student profile not found.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        # Get student's assigned classroom
        classroom_id = student.classroom_id
        school_id = student.school_id

        if not classroom_id:
            return Response({
                "msg": "No classroom assigned to this student.",
                "status": "error",
                "data": []
            }, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve homework for student's classroom only
        homeworks = homeworkDetails.objects.filter(
            classroom_id=classroom_id,
            school_id=school_id
        ).order_by("-id")

        if not homeworks.exists():
            return Response({
                "msg": "No homework records found for your classroom.",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = HomeworkDetailsSerializer(
            homeworks,
            many=True
        )

        return Response({
            "msg": "Homework records retrieved successfully!",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


class SchoolhomeworkFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(homeworkDetails, filters)

            # Serialize the filtered data
            serializer = HomeworkDetailsSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)





# ///////////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TeacherSubjectDetails
from .serializers import TeacherSubjectDetailsSerializer




class TeacherSubjectCreateView(APIView):
    # parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        serializer = TeacherSubjectDetailsSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'msg': 'TeacherSubject created successfully.',
                    'status': 'success',
                    'data': [serializer.data],
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(
            {
                'msg': 'Failed to create TeacherSubject.',
                'status': 'error',
                'errors': [serializer.errors],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
  
# class RetrieveAllTeacherSubjectDetailsView(APIView):
#     def post(self, request):
#         try:
#             queryset = TeacherSubjectDetails.objects.filter(is_active=True)
#             serializer = TeacherSubjectDetailsSerializer(queryset, many=True)
#             return Response({'success': True, 'data': serializer.data}, status=status.HTTP_200_OK)
#         except Exception as e:
#             return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# class RetrieveTeacherSubjectDetailsView(APIView):
#     def post(self, request):
#         teacher_id = request.data.get('teacher')
#         subject_id = request.data.get('subject')
#         classroom_id = request.data.get('classroom')

#         if not all([teacher_id, subject_id, classroom_id]):
#             return Response({'success': False, 'message': 'teacher, subject, and classroom fields are required.'},
#                             status=status.HTTP_400_BAD_REQUEST)

#         try:
#             instance = TeacherSubjectDetails.objects.get(
#                 teacher_id=teacher_id, subject_id=subject_id, classroom_id=classroom_id, is_active=True
#             )
#             serializer = TeacherSubjectDetailsSerializer(instance)
#             return Response({'success': True, 'data': serializer.data}, status=status.HTTP_200_OK)
#         except TeacherSubjectDetails.DoesNotExist:
#             return Response({'success': False, 'message': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
#         except Exception as e:
#             return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class UpdateTeacherSubjectDetailsView(APIView):
    def post(self, request):
        id= request.data.get('id')
        teacher_id = request.data.get('teacher')
        subject_id = request.data.get('subject')
        classroom_id = request.data.get('classroom')

        if not all([teacher_id, subject_id, classroom_id]):
            return Response({'success': False, 'message': 'teacher, subject, and classroom fields are required to identify the record.'},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = TeacherSubjectDetails.objects.get( 
               id=id,is_active=True
            )
        except TeacherSubjectDetails.DoesNotExist:
            return Response({'success': False, 'message': 'Record to update not found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = TeacherSubjectDetailsSerializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'success': True, 'message': 'Record updated successfully.', 'data': serializer.data}, status=status.HTTP_200_OK)
        else:
            return Response({'success': False, 'message': 'Validation failed.', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

class RetrieveAllTeacherSubjectDetailsView(APIView):
    def post(self, request):
        try:
            school_id = request.data.get('school')
            if not school_id:
                return Response({'success': False, 'message': 'school field is required.'}, status=status.HTTP_400_BAD_REQUEST)

            queryset = TeacherSubjectDetails.objects.filter(is_active=True, school_id=school_id)
            serializer = TeacherSubjectDetailsSerializer(queryset, many=True)
            return Response({'success': True, 'data': serializer.data}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'success': False, 'message': safe_error(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class RetrieveTeacherSubjectDetailsView(APIView):
    def post(self, request):
        id = request.data.get('id')
        # subject_id = request.data.get('subject')
        # classroom_id = request.data.get('classroom')
        # school_id = request.data.get('school')

        if not id:
            return Response({'success': False, 'message': 'teacher id field is required.'},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = TeacherSubjectDetails.objects.get(
                id=id,
                is_active=True
            )
            serializer = TeacherSubjectDetailsSerializer(instance)
            return Response({'success': True, 'data': serializer.data}, status=status.HTTP_200_OK)
        except TeacherSubjectDetails.DoesNotExist:
            return Response({'success': False, 'message': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'success': False, 'message': safe_error(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class TeacherSubjectClassView(APIView):
    def post(self, request):
        id = request.data.get('id')
        # subject_id = request.data.get('subject')
        classroom_id = request.data.get('classroom')
        # school_id = request.data.get('school')

        if not id:
            return Response({'success': False, 'message': 'teacher id field is required.'},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            instance = TeacherSubjectDetails.objects.filter(
               classroom_id=classroom_id,
                is_active=True
            )
            serializer = TeacherSubjectDetailsSerializer(instance,many=True)
            return Response({'success': True, 'data': serializer.data}, status=status.HTTP_200_OK)
        except TeacherSubjectDetails.DoesNotExist:
            return Response({'success': False, 'message': 'Record not found.'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'success': False, 'message': safe_error(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)





# ////////////////////////////////////////////////////////////////////////////////////////////////////////////

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import TimetableEntry
from .serializers import TimetableEntrySerializer,TimetableEntrySerializer2


# class CreateTimetableEntryView(APIView):
#     def post(self, request):
#         serializer = TimetableEntrySerializer(data=request.data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response({"message": "Timetable entry created successfully.", "data": serializer.data}, status=status.HTTP_201_CREATED)
#         return Response({"error": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

class CreateTimetableEntryView(APIView):
    def post(self, request):
        data = request.data

        classroom = data.get('classroom')
        day = data.get('day')
        period_detail = data.get('period_detail', {})

        period_number = period_detail.get('period_number')

        # Validation for period_number presence
        if not period_number:
            return Response({
                "error": "period_number is required in period_detail."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check if same period already exists for that classroom and day
        if TimetableEntry.objects.filter(
            classroom=classroom,
            day=day,
            period_detail__period_number=period_number
        ).exists():
            return Response({
                "error": f"Period {period_number} already exists for {day} in this classroom."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Proceed to serializer if all checks pass
        serializer = TimetableEntrySerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "message": "Timetable entry created successfully.",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({"error": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class UpdateTimetableEntryView(APIView):
    def post(self, request):
        
        id=request.data.get("id")
    

        if not all([id]):
            return Response(
                {"error": "id is required to update a record."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            instance = TimetableEntry.objects.get(
                id=id,
               
            )
        except TimetableEntry.DoesNotExist:
            return Response({"error": "Matching timetable entry not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = TimetableEntrySerializer(instance, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "Timetable entry updated successfully.", "data": serializer.data}, status=status.HTTP_200_OK)
        return Response({"error": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class RetrieveTimetableEntryView(APIView):
    def post(self, request):
        classroom_id = request.data.get("classroom")
        day = request.data.get("day")
        period_number = request.data.get("period_number")

        if not all([classroom_id, day, period_number]):
            return Response(
                {"error": "classroom, day, and period_number are required to retrieve a record."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            instance = TimetableEntry.objects.get(
                classroom_id=classroom_id,
                day=day,
                period_number=period_number
            )
        except TimetableEntry.DoesNotExist:
            return Response({"error": "Matching timetable entry not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = TimetableEntrySerializer(instance)
        return Response({"message": "Timetable entry retrieved successfully.", "data": serializer.data}, status=status.HTTP_200_OK)


class RetrieveTimetableIdView(APIView):
    def post(self, request):
        id = request.data.get("id")
       

        if not all([id]):
            return Response(
                {"error": "classroom, day, and period_number are required to retrieve a record."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            instance = TimetableEntry.objects.get(
                id=id,
               
            )
        except TimetableEntry.DoesNotExist:
            return Response({"error": "Matching timetable entry not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = TimetableEntrySerializer(instance)
        return Response({"message": "Timetable entry retrieved successfully.", "data": serializer.data}, status=status.HTTP_200_OK)



class ListTimetableEntriesView(APIView):
    def post(self, request):
        standard = request.data.get("standard")
        division = request.data.get("division")

        if not all([standard, division]):
            return Response(
                {"error": "Both 'standard' and 'division' are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            queryset = TimetableEntry.objects.filter(
                classroom__standard=standard,
                classroom__division=division
            )

            if not queryset.exists():
                return Response(
                    {"message": "No timetable entries found for the given standard and division.", "data": []},
                    status=status.HTTP_200_OK
                )

            serializer = TimetableEntrySerializer(queryset, many=True)
            return Response(
                {"message": "Timetable entries retrieved successfully.", "data": serializer.data},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {"error": f"An unexpected error occurred: {safe_error(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ListTimetableEntriesViewApp(APIView):
    def post(self, request):
        standard = request.data.get("standard")
        division = request.data.get("division")

        if not all([standard, division]):
            return Response(
                {"error": "Both 'standard' and 'division' are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            queryset = TimetableEntry.objects.filter(
                classroom__standard=standard,
                classroom__division=division
            )

            if not queryset.exists():
                return Response(
                    {"message": "No timetable entries found for the given standard and division.", "data": []},
                    status=status.HTTP_200_OK
                )

            serializer = TimetableEntrySerializer2(queryset, many=True)
            return Response(
                {"message": "Timetable entries retrieved successfully.", "data": serializer.data},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {"error": f"An unexpected error occurred: {safe_error(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )




from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

class TimetableByTeacherView(APIView):
    def post(self, request):
        teacher_id = request.data.get('teacher_id')

        if not teacher_id:
            return Response({"error": "Teacher ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        teacher_subjects = TeacherSubjectDetails.objects.filter(teacher_id=teacher_id)
        timetable_entries = TimetableEntry.objects.filter(teacher_subject__in=teacher_subjects)

        serializer = TimetableEntrySerializer(timetable_entries, many=True)
        return Response({
            "message": "Timetable entries retrieved successfully",
            "data": serializer.data
        }, status=status.HTTP_200_OK)
