from school_attendance.utils import debug_log, now_ist, safe_error  # batch 5
from school_attendance.academic_year import find_classroom
from django.forms import ValidationError
from django.shortcuts import get_object_or_404, render

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from school_profile.filters import apply_filters
from .models import ExamMaster
from .serializers import ExammasterSerializer

class CreateExamMasterView(APIView):
    """API to create a new ExamMaster."""

    def post(self, request):
        try:
            debug_log("data",request.data)
            serializer = ExammasterSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "ExamMaster created successfully.",
                    "status": "success",
                    "data": serializer.data
                }, status=status.HTTP_201_CREATED)
            return Response({
                "msg": "Validation failed.",
                "status": "error",
                "errors": serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                "msg": "An error occurred while creating ExamMaster.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import ExamMaster
from .serializers import ExammasterSerializer

class UpdateExamMasterView(APIView):
    """API to update an existing ExamMaster."""

    def post(self, request):
        try:
            debug_log("data",request.data)
            exam_id = request.data.get("id")
            if not exam_id:
                return Response({
                    "msg": "Exam ID is required.",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                exam = ExamMaster.objects.get(id=exam_id)
            except ExamMaster.DoesNotExist:
                return Response({
                    "msg": "ExamMaster not found.",
                    "status": "error"
                }, status=status.HTTP_404_NOT_FOUND)

            serializer = ExammasterSerializer(exam, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response({
                    "msg": "ExamMaster updated successfully.",
                    "status": "success",
                    "data": serializer.data
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "msg": "Validation failed.",
                    "status": "error",
                    "errors": serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                "msg": "An error occurred while updating ExamMaster.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import ExamMaster
from .serializers import ExammasterSerializer

class ListActiveExamMastersView(APIView):
    """API to list all active ExamMaster records via POST request."""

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
            active_exams = ExamMaster.objects.filter(is_active=True,school_id=school_id)
            serializer = ExammasterSerializer(active_exams, many=True)
            return Response({
                "msg": "Active ExamMasters retrieved successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving active ExamMasters.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import ExamMaster
from .serializers import ExammasterSerializer

class RetrieveExamMasterView(APIView):
    """API to retrieve a single ExamMaster by ID via POST request."""

    def post(self, request):
        exam_id = request.data.get("id")
        if not exam_id:
            return Response({
                "msg": "Exam ID is required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            exam = ExamMaster.objects.get(id=exam_id)
            serializer = ExammasterSerializer(exam)
            return Response({
                "msg": "ExamMaster retrieved successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except ExamMaster.DoesNotExist:
            return Response({
                "msg": "ExamMaster not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving ExamMaster.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




class RetrieveAllExamByYearView(APIView):
    """API to retrieve all ExamMaster records for a specific AcademicYear via POST request."""

    def post(self, request):
        academic_year_id = request.data.get("year")
        school_id=request.data.get('school')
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
        if not academic_year_id:
            return Response({
                "msg": "Academic year ID is required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        exams = ExamMaster.objects.filter(is_active=True, year_id=academic_year_id,school_id=school_id).order_by('-start_date')
        
        if not exams.exists():
            return Response({
                "msg": "No exams found for the selected academic year.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = ExammasterSerializer(exams, many=True)
        return Response({
            "msg": "ExamMasters retrieved successfully.",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)



# ////////////////////////////////////////////////////////////////////////////////

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import ExamSubject, ExamMaster, SubjectMaster
from .serializers import ExamSubjectSerializer,MarksEntrySerializer
from school_classroom.models import Classroom

# class ExamSubjectCreateView(APIView):
#     """Create a new ExamSubject instance."""

#     def post(self, request):
#         exam_id = request.data.get('exam')
#         subject_id = request.data.get('subject')
#         standard = request.data.get('standard')
#         division = request.data.get('division')

#         # Validate foreign keys
#         if not ExamMaster.objects.filter(id=exam_id).exists():
#             return Response({
#                 "msg": "Invalid exam ID.",
#                 "status": "error"
#             }, status=status.HTTP_400_BAD_REQUEST)

#         if not SubjectMaster.objects.filter(id=subject_id).exists():
#             return Response({
#                 "msg": "Invalid subject ID.",
#                 "status": "error"
#             }, status=status.HTTP_400_BAD_REQUEST)
        
#         # Validate standard and division
#         if not standard or not division:
#             return Response({
#                 "msg": "Standard and division are required.",
#                 "status": "error"
#             }, status=status.HTTP_400_BAD_REQUEST)

#          # Get the corresponding classroom
#         classroom = Classroom.objects.filter(standard=standard, division=division).first()
#         if not classroom:
#             return Response({
#                 "msg": "Classroom not found for the given standard and division.",
#                 "status": "error"
#             }, status=status.HTTP_404_NOT_FOUND)

#         # Prepare data with classroom ID
#         data = request.data.copy()
#         data['classroom'] = classroom.id

#         serializer = ExamSubjectSerializer2(data=data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response({
#                 "msg": "ExamSubject created successfully.",
#                 "status": "success",
#                 "data": serializer.data
#             }, status=status.HTTP_201_CREATED)
#         return Response({
#             "msg": "Creation failed.",
#             "status": "error",
#             "errors": serializer.errors
#         }, status=status.HTTP_400_BAD_REQUEST)


class ExamSubjectCreateView(APIView):
    """Create a new ExamSubject instance."""

    def post(self, request):
        exam_id = request.data.get('exam')
        # subject_id = request.data.get('subject')
        standard = request.data.get('standard')
        subject_ids = request.data.get('subjects', [])  # Expecting a list of subject IDs
        division = request.data.get('division')

        # Validate foreign keys
        if not ExamMaster.objects.filter(id=exam_id).exists():
            return Response({
                "msg": "Invalid exam ID.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # if not SubjectMaster.objects.filter(id=subject_id).exists():
        #     return Response({
        #         "msg": "Invalid subject ID.",
        #         "status": "error"
        #     }, status=status.HTTP_400_BAD_REQUEST)

        # Validate subject IDs
        if not isinstance(subject_ids, list) or not subject_ids:
            return Response({
                "msg": "Subjects must be a non-empty list of subject IDs.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        for sid in subject_ids:
            if not SubjectMaster.objects.filter(id=sid).exists():
                return Response({
                    "msg": f"Invalid subject ID: {sid}",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validate standard and division
        if not standard or not division:
            return Response({
                "msg": "Standard and division are required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

         # Get the corresponding classroom (batch 4: the exam's school + academic year)
        classroom = exam_classroom(request, exam_id, standard, division)
        if not classroom:
            return Response({
                "msg": "Classroom not found for the given standard and division.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        # Prepare data with classroom ID
        data = request.data.copy()
        data['classroom'] = classroom.id

        serializer = ExamSubjectSerializer2(data=data)
        if serializer.is_valid():
            exam_subject =serializer.save()

            exam_subject.subjects.set(subject_ids)
            return Response({
                "msg": "ExamSubject created successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({
            "msg": "Creation failed.",
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



# class ExamSubjectUpdateView(APIView):
#     """Update an existing ExamSubject instance."""

#     def post(self, request):
#         exam_subject_id = request.data.get('id')
        
#         if not exam_subject_id:
#             return Response({
#                 "msg": "ID is required for update.",
#                 "status": "error"
#             }, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             exam_subject = ExamSubject.objects.get(id=exam_subject_id)
#         except ExamSubject.DoesNotExist:
#             return Response({
#                 "msg": "ExamSubject not found.",
#                 "status": "error"
#             }, status=status.HTTP_404_NOT_FOUND)

#         exam_id = request.data.get('exam')
#         subject_id = request.data.get('subject')
#         standard = request.data.get('standard')
#         division = request.data.get('division')

#         # Validate foreign keys if they are being updated
#         if exam_id and not ExamMaster.objects.filter(id=exam_id).exists():
#             return Response({
#                 "msg": "Invalid exam ID.",
#                 "status": "error"
#             }, status=status.HTTP_400_BAD_REQUEST)

#         if subject_id and not SubjectMaster.objects.filter(id=subject_id).exists():
#             return Response({
#                 "msg": "Invalid subject ID.",
#                 "status": "error"
#             }, status=status.HTTP_400_BAD_REQUEST)
        

#         data = request.data.copy()
#         if standard and division:
#             classroom = Classroom.objects.filter(standard=standard, division=division).first()
#             if not classroom:
#                 return Response({
#                     "msg": "Classroom not found for the given standard and division.",
#                     "status": "error"
#                 }, status=status.HTTP_404_NOT_FOUND)
#             data['classroom'] = classroom.id

#         serializer = ExamSubjectSerializer2(exam_subject, data=data, partial=True)
#         if serializer.is_valid():
#             serializer.save()
#             return Response({
#                 "msg": "ExamSubject updated successfully.",
#                 "status": "success",
#                 "data": serializer.data
#             }, status=status.HTTP_200_OK)
#         return Response({
#             "msg": "Update failed.",
#             "status": "error",
#             "errors": serializer.errors
#         }, status=status.HTTP_400_BAD_REQUEST)


class ExamSubjectUpdateView(APIView):
    """Update an existing ExamSubject instance."""

    def post(self, request):
        exam_subject_id = request.data.get('id')
        
        if not exam_subject_id:
            return Response({
                "msg": "ID is required for update.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            exam_subject = ExamSubject.objects.get(id=exam_subject_id)
        except ExamSubject.DoesNotExist:
            return Response({
                "msg": "ExamSubject not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

        exam_id = request.data.get('exam')
        # subject_id = request.data.get('subject')
        subject_ids = request.data.get('subjects')  # Expecting list
        standard = request.data.get('standard')
        division = request.data.get('division')

        # Validate foreign keys if they are being updated
        if exam_id and not ExamMaster.objects.filter(id=exam_id).exists():
            return Response({
                "msg": "Invalid exam ID.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        if subject_ids:
            if not isinstance(subject_ids, list) or not subject_ids:
                return Response({
                    "msg": "Subjects must be a non-empty list of subject IDs.",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)
        
        for sid in subject_ids:
                if not SubjectMaster.objects.filter(id=sid).exists():
                    return Response({
                        "msg": f"Invalid subject ID: {sid}",
                        "status": "error"
                    }, status=status.HTTP_400_BAD_REQUEST)


        data = request.data.copy()
        if standard and division:
            classroom = exam_classroom(request, exam_id, standard, division)  # batch 4
            if not classroom:
                return Response({
                    "msg": "Classroom not found for the given standard and division.",
                    "status": "error"
                }, status=status.HTTP_404_NOT_FOUND)
            data['classroom'] = classroom.id

        serializer = ExamSubjectSerializer2(exam_subject, data=data, partial=True)
        if serializer.is_valid():
            updated_exam_subject = serializer.save()

            if subject_ids is not None:
                updated_exam_subject.subjects.set(subject_ids)

            return Response({
                "msg": "ExamSubject updated successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        return Response({
            "msg": "Update failed.",
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


from .serializers import ExamSubjectSerializer2
class ExamSubjectRetrieveByIdView(APIView):
    """Retrieve a single ExamSubject by ID."""

    def post(self, request):
        exam_subject_id = request.data.get('id')
        if not exam_subject_id:
            return Response({
                "msg": "ID is required.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            exam_subject = ExamSubject.objects.get(id=exam_subject_id)
            serializer = ExamSubjectSerializer(exam_subject)
            return Response({
                "msg": "ExamSubject retrieved successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except ExamSubject.DoesNotExist:
            return Response({
                "msg": "ExamSubject not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)

class ExamSubjectRetrieveActiveView(APIView):
    """Retrieve all active ExamSubject instances."""

    def post(self, request):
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
        
        active_exam_subjects = ExamSubject.objects.filter(is_active=True,school_id=school_id)
        serializer = ExamSubjectSerializer(active_exam_subjects, many=True)
        return Response({
            "msg": "Active ExamSubjects retrieved successfully.",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import ExamSubject

class ExamSubjectSoftDeleteView(APIView):
    """Soft delete an ExamSubject instance by setting is_active to False."""

    def post(self, request):
        exam_subject_id = request.data.get('id')
        if not exam_subject_id:
            return Response({
                "msg": "ID is required to perform soft delete.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            exam_subject = ExamSubject.objects.get(id=exam_subject_id)
            if not exam_subject.is_active:
                return Response({
                    "msg": "ExamSubject is already inactive.",
                    "status": "warning"
                }, status=status.HTTP_200_OK)
            exam_subject.is_active = False
            exam_subject.save()
            return Response({
                "msg": "ExamSubject soft deleted successfully.",
                "status": "success"
            }, status=status.HTTP_200_OK)
        except ExamSubject.DoesNotExist:
            return Response({
                "msg": "ExamSubject not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)




# ///////////////////////////////////////////////////////////////////////////
from .serializers import AcademicYearSerializer
from .models import AcademicYear
# Batch 8: academic-year lifecycle
from . import services as year_services
from .serializers import (YearCloseSerializer, YearCreateSerializer, YearIdSerializer, YearListSerializer,
                          YearReopenSerializer, YearStatusChangeSerializer, YearUpdateSerializer)
from school_attendance.api import (ServiceAPIView, ServiceError, field_error, not_found, success,
                                   validated)
class AcademicYearCreateView(ServiceAPIView):
    """
    POST marksheet/year_create/
        {"school_id": 1, "year_range": "2026-2027", "start_date": "2026-06-01",
         "end_date": "2027-05-31", "description": "Academic Year 2026-2027"}
    School admin: own school (school_id may be left out). Super admin: school_id required
    ("school" is accepted for older apps). Optional: "status": "DRAFT" | "OPEN" (default OPEN),
    "is_current": true. Duplicate label for the school -> 409; date problems -> 400 per field.
    """

    def handle(self, request):
        data = validated(YearCreateSerializer, request.data)
        school_id = year_services.resolve_school_id(
            request, {'school_id': data.get('school_id') or data.get('school')})
        if school_id is None:
            raise field_error('school_id', 'school_id is required.')
        year = year_services.create_year(school_id, data, request.user)
        return success('Academic year created successfully.', AcademicYearSerializer(year).data,
                       status.HTTP_201_CREATED)

# ////////////////////////////////////////////////////////////

class AcademicYearUpdateView(ServiceAPIView):
    """
    POST marksheet/year_update/ {"id": 4, "description": "...", "start_date": ..., "end_date": ...}
    Label changes only while the year is unused. Status: year_open / year_close / year_archive;
    current year: year_set_current. Closed / archived years cannot be edited (409).
    """

    def handle(self, request):
        data = validated(YearUpdateSerializer, request.data)
        year = year_services.get_year(request, data['id'], field='id', lock=True)
        for key in ('school', 'school_id'):
            if data.get(key) and data[key] != year.school_id:
                raise field_error(key, 'An academic year cannot be moved to another school.')
        if data.get('status') and data['status'].upper() != year.status:
            raise field_error('status', 'Use year_open, year_close or year_archive to change the status.')
        if data.get('is_current') is False and year.is_current:
            raise field_error('is_current', 'Make another year current with year_set_current instead.')
        changes = {k: v for k, v in data.items() if k not in ('id', 'status', 'school', 'school_id', 'is_current')}
        year = year_services.update_year(year, changes, request.user)
        if data.get('is_current'):
            year = year_services.set_current(year, request.user)
        return success('Academic year updated successfully.', AcademicYearSerializer(year).data)

class AcademicYearRetrieveView(APIView):
    def post(self, request):
        year_id = request.data.get("id")
        try:
            instance = AcademicYear.objects.get(id=year_id)
            serializer = AcademicYearSerializer(instance)
            return Response({
                "msg": "Academic year retrieved successfully.",
                "status": "success",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except AcademicYear.DoesNotExist:
            return Response({
                "msg": "Academic year not found.",
                "status": "error"
            }, status=status.HTTP_404_NOT_FOUND)



class AcademicYearRetrieveAllView(ServiceAPIView):
    """
    POST marksheet/year_retrieveAll/  -> active academic years (newest first), as before.
    Batch 8 optional filters: school_id (super admin), status, include_inactive.
    Opt-in pagination with page / page_size (middleware), as for the other lists.
    """

    def handle(self, request):
        data = validated(YearListSerializer, request.data)
        queryset = AcademicYear.objects.all()
        if not data.get('include_inactive'):
            queryset = queryset.filter(is_active=True)
        if data.get('school_id'):
            queryset = queryset.filter(school_id=data['school_id'])
        if data.get('status'):
            queryset = queryset.filter(status=data['status'])
        serializer = AcademicYearSerializer(queryset.order_by("-created_at"), many=True)
        return success("All academic years retrieved successfully.", serializer.data)

class AcademicYearDeleteView(ServiceAPIView):
    """POST marksheet/year_delete/ {"id": 4} -> soft delete (is_active=False). Rows are never removed."""

    def handle(self, request):
        year = AcademicYear.objects.filter(id=request.data.get("id")).first()
        if year is None:
            raise not_found('Academic year')
        if year.is_current:
            raise ServiceError('The current academic year cannot be deleted.', status_code=status.HTTP_409_CONFLICT)
        year_services.ensure_writable(year, 'details')
        year.is_active = False
        year.updated_by = request.user if request.user.is_authenticated else None
        year.save(update_fields=['is_active', 'updated_by', 'updated_at'])
        return Response({"msg": "Academic year soft deleted (is_active=False).", "status": "success"},
                        status=status.HTTP_200_OK)

# /////////////////////////////////////////////////////////
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
from .models import ExamSubject, MarksEntry

from student_profile.models import StudentProfile


class MarksheetView(APIView):
    def post(self, request):
        try:
            students = StudentProfile.objects.filter(is_active=True)
            exam_subjects = ExamSubject.objects.filter(is_active=True)

            table_data = []

            for student in students:
                row = {
                    "student": student.name,
                }
                for exam_sub in exam_subjects:
                    marks = MarksEntry.objects.filter(student=student, exam_subject=exam_sub).first()
                    row[exam_sub.name] = marks.marks_obtained if marks else "-"
                table_data.append(row)

            return Response({
                "msg": "Marksheet generated successfully.",
                "status": "success",
                "columns": ["student"] + [es.name for es in exam_subjects],
                "data": table_data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "Error generating marksheet.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




# ////////////////////////////////////////////////////////////////////////////////

from student_profile.serializers import StudentProfileSerializer

class MarksheetTableView(APIView):
    def post(self, request):
        try:

            debug_log("data",request.data)
            standard = request.data.get("standard")
            division = request.data.get("division")
            # year=request.data.get("year")
            Subject=request.data.get("Subject")
            Term_Exam=request.data.get("Term_Exam")

            
            debug_log("Subject",Subject)
            marks_entries_data = []
            if not standard or not division:
                return Response({
                    "msg": "Standard and division are required.",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            classroom = exam_classroom(request, Term_Exam, standard, division)  # batch 4
            if not classroom:
                return Response({
                    "msg": "Classroom not found for the given standard and division.",
                    "status": "error"
                }, status=status.HTTP_404_NOT_FOUND)

            students = StudentProfile.objects.filter(is_active=True,classroom_id=classroom.id)
            student_serializer = StudentProfileSerializer(students, many=True)
        
                        
            for student in students:
                debug_log(student.last_name)  # or any other field like student.id, student.roll_no, etc.
                marks_entries = MarksEntry.objects.filter(student=student,subject_id=Subject,is_active=True)
                MarksEntry_serializer = MarksEntrySerializer(marks_entries, many=True)
        
                # MarksEntrySerializer


                
                marks_entries_data.append({
                    "student_id": student.id,
                    "student_name": f"{student.first_name} {student.last_name}",
                    "marks": MarksEntry_serializer.data  # ✅ correct: use `.data`
                })


            # year
            students = StudentProfile.objects.filter(is_active=True,classroom_id=classroom.id)
            student_serializer = StudentProfileSerializer(students, many=True)
            exam_subjects = ExamSubject.objects.filter(is_active=True)
            
            if not  Subject:
                return Response({
                    "msg": "Subject is required.",
                    "status": "error"
                }, status=status.HTTP_400_BAD_REQUEST)

            # year
            Exam = ExamMaster.objects.filter(is_active=True,id=Term_Exam).first()


            
            if not Exam:
                return Response({
                    "msg": "Exam not found .",
                    "status": "error"
                }, status=status.HTTP_404_NOT_FOUND)
            

            # Exam_sub = ExamSubject.objects.filter(is_active=True,exam_id=Exam.id,subject_id=Subject).all()
            Exam_sub = ExamSubject.objects.filter(
                is_active=True,
                exam_id=Exam.id,
                classroom_id=classroom.id,
                subjects__id=Subject
            ).all()

            ExamSub_serializer = ExamSubjectSerializer2(Exam_sub, many=True)

            # table_data.append('ExamSub_data',student_serializer)


            table_data = {
                "student_data": student_serializer.data,
                "exam_subject_data": ExamSub_serializer.data,
                "marks_entries_data":marks_entries_data
            }
            return Response({
                "msg": "Marksheet generated successfully.",
                "status": "success",
                # "columns": ["student"] + [es.name for es in exam_subjects],
                "data": table_data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "Error generating marksheet.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)





# /////////////////////////////////////////////////////////////////////////////////
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

def teacher_marks_denied(teacher, marks_data):
    """
    Batch 3: a teacher may enter marks only as the CLASS teacher of the student's
    classroom or as the SUBJECT teacher of that subject in that classroom
    (school_homework.TeacherSubjectDetails). Returns an error message or None.
    """
    from school_homework.models import TeacherSubjectDetails
    from student_profile.models import StudentProfile

    from .models import ExamSubject

    for entry in marks_data or []:
        student = StudentProfile.objects.filter(id=entry.get("student_id")).select_related("classroom").first()
        if student is None:
            continue  # the normal flow below reports unknown students
        for subject_marks in entry.get("subjects", []):
            # Batch 4: the classroom the EXAM was for (so last year's teacher can still
            # correct last year's marks after promotion); else the student's current class.
            exam_subject = ExamSubject.objects.filter(id=subject_marks.get("exam_subject_id")).first()
            classroom = (exam_subject.classroom if exam_subject and exam_subject.classroom_id else student.classroom)
            if classroom is not None and classroom.class_teacher_id == teacher.id:
                continue
            allowed = TeacherSubjectDetails.objects.filter(
                teacher=teacher, subject_id=subject_marks.get("subject_id"),
                classroom=classroom, is_active=True,
            ).exists()
            if not allowed:
                return (f"Only the class teacher or the subject teacher can enter marks "
                        f"(student {student.id}, subject {subject_marks.get('subject_id')}).")
    return None


class MarksBulkEntryView(APIView):
    def post(self, request):
        try:
            exam_id = request.data.get("exam_id")
            data = request.data.get("marks_data")  # this should be a list of student + subject marks

            if request.user.role == "TEACHER":
                denied = teacher_marks_denied(request.user.profile, data)
                if denied:
                    return Response({"msg": denied, "status": "error"}, status=status.HTTP_403_FORBIDDEN)
            
            debug_log("data",data)
            for entry in data:
                student_id = entry["student_id"]
                for subject_marks in entry["subjects"]:
                    exam_subject_id = subject_marks["exam_subject_id"]
                    subject_id = subject_marks["subject_id"]
                    marks_obtained = subject_marks["marks_obtained"]

                    # Save or update
                    MarksEntry.objects.update_or_create(
                        student_id=student_id,
                        exam_subject_id=exam_subject_id,
                        subject_id=subject_id, 
                        defaults={
                            "marks_obtained": marks_obtained,
                           
                        }
                    )

            return Response({
                "msg": "Marks saved successfully.",
                "status": "success"
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "Something went wrong.",
                "status": "error",
                "error_details": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# /////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.template.loader import render_to_string
from django.http import HttpResponse
from weasyprint import HTML, CSS
from datetime import datetime
from django.conf import settings
import os

from .models import MarksEntry,ExamMaster
from student_profile.models import StudentProfile
from school_profile.models import schoolDetails
from school_homework.models import SubjectMaster
from school_profile.serializers import schoolDetailsSerializer

class StudentMarksheetPdfView(APIView):
    def post(self, request, *args, **kwargs):
        # school = schoolDetails.objects.filter(id=1,flag=True, is_active=True)
       
        student_id = request.data.get('student_id')
        exam_id =request.data.get('exam')

        subjects = SubjectMaster.objects.filter(
            is_active=True
        )
        exam = ExamMaster.objects.get(id=exam_id)

        exam_sub = ExamSubject.objects.filter(
            exam_id=exam_id,
            is_active=True
             # or exam=exam_instance
        ).prefetch_related('subjects')

        if not student_id:
            return Response({
                'msg': 'Student ID is required.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = StudentProfile.objects.get(id=student_id)
            school = schoolDetails.objects.filter(id=student.school_id,flag=True, is_active=True)
            school_serializer = schoolDetailsSerializer(school, context={'request': request})
        except StudentProfile.DoesNotExist:
            return Response({
                'msg': 'Student not found.',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)

        marks = MarksEntry.objects.filter(
            student=student,
            is_active=True,
            exam_subject__exam=exam_id  # or exam=exam_instance
        )

        if not marks.exists():
            return Response({
                'msg': 'No marks found for this student.',
                'status': 'error'
            }, status=status.HTTP_404_NOT_FOUND)


        # marks_matrix = {}

        # for subject in subjects:
        #     marks_matrix[subject.id] = {}
        #     for ex_sub in exam_sub:
        #         if subject in ex_sub.subjects.all():  # Check if subject is part of this ExamSubject
        #             mark_entry = marks.filter(subject=subject, exam_subject=ex_sub).first()
        #             marks_matrix[subject.id][ex_sub.id] = mark_entry.marks_obtained if mark_entry else ''
        #         else:
        #             marks_matrix[subject.id][ex_sub.id] = '-'  # Or leave blank ''

        # marks_by_subject = {}
        # for mark in marks:
        #     if mark.subject not in marks_by_subject:
        #         marks_by_subject[mark.subject] = {}
        #     marks_by_subject[mark.subject][mark.exam_subject] = mark.marks_obtained

        marks_by_subject = {}
        max_Gtotal=0
        for mark in marks:
            subject_id = mark.subject.id
            exam_sub_id = mark.exam_subject.id
            if subject_id not in marks_by_subject:
                marks_by_subject[subject_id] = {}
            marks_by_subject[subject_id][exam_sub_id] = mark.marks_obtained
            max_Gtotal+=mark.exam_subject.total_marks
    #         marks_by_subject[subject_id][exam_sub_id] = {
    #     'obtained': mark.marks_obtained,
    #     'total': mark.exam_subject.total_marks
    # }


        # Calculate subject-wise totals and grand total
        subject_totals = {}
        grand_total = 0

        for subject, marks_dict in marks_by_subject.items():
            total = sum(marks_dict.values())
            subject_totals[subject] = total
            grand_total += total


        # company_logo_url = school_serializer.data.school_logo.url if school and school_serializer else None
        # company_logo_url = school_serializer.data['school_logo'] if school and school_serializer and 'school_logo' in school_serializer.data else None
        company_logo_url = None
        if school and hasattr(school, 'school_logo') and school.school_logo and hasattr(school.school_logo, 'url'):
            try:
                company_logo_url = school.school_logo.url
                company_logo_url = school_serializer.data['school_logo'] if school and school_serializer and 'school_logo' in school_serializer.data else None
            except ValueError:
                company_logo_url = None

        max_grand_total = sum(exam_sub.values_list('total_marks', flat=True))  # or manually set max
       
        percentage = round((grand_total / max_Gtotal) * 100, ) if max_grand_total else 0

        debug_log("student.roll_number",student)
        debug_log("(grand_total / max_Gtotal",grand_total , max_Gtotal)
        debug_log("school logo",company_logo_url)
        debug_log("subject_totals",subject_totals)
        debug_log("marks_by_subject",marks_by_subject)
        
        context = {
            'subject_totals': subject_totals,
            "percentage":percentage,
            'school_logo':company_logo_url if company_logo_url else None,
            "max_Gtotal":max_Gtotal,
            'grand_total': grand_total,
            'school':school,
            'student': student,
            'marks': marks,
            'subjects':subjects,
            'exam':exam,
            'exam_sub':exam_sub,
            # 'marks_matrix': 'marks_matrix',
            'marks_by_subject': marks_by_subject, 
            'generated_date': now_ist().strftime('%d-%m-%Y'),
            'generated_time': now_ist().strftime('%I:%M %p'),
        }

        # Render HTML
        html_string = render_to_string('marksheet.html', context)

        # Load custom font (optional)
        font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')

        css = CSS(string=f"""
            @font-face {{
                font-family: 'Mangal';
                src: url('file://{font_path}');
            }}
            body {{
                font-family: 'Mangal', sans-serif;
                font-size: 12px;
                padding: 20px;
            }}
            h2 {{
                text-align: center;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
            }}
            th, td {{
                border: 1px solid #000;
                padding: 8px;
                text-align: center;
            }}
            th {{
                background-color: #f2f2f2;
            }}
        """)

        # Generate PDF
        pdf = HTML(string=html_string).write_pdf(stylesheets=[css])

        # Return PDF response
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename=marksheet_{student_id}.pdf'
        return response



# //////////////////



from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
import json
from weasyprint import HTML, CSS
from datetime import datetime
from django.shortcuts import get_object_or_404
# from yourapp.models import StudentProfile, schoolDetails, MarksEntry, SubjectMaster, ExamMaster  # adjust imports as needed


class TestGenerateMarksheetPdfView(APIView):
    """Was a function view; now an APIView so JWT auth applies (batch 2)."""

    def post(self, request):
        if request.method == 'POST':
            try:
                data = request.data  # batch 6: request.body can't be read after DRF parsed it

                html_content = data.get('html')
                student_id = data.get('student_id')
                exam_id = data.get('exam')

                if not html_content or not student_id or not exam_id:
                    return JsonResponse({'error': 'Missing HTML, student_id or exam_id'}, status=400)

                # Fetch school, student, and marks
                student = get_object_or_404(StudentProfile, id=student_id)
                # Batch 6: the student's school (was "the" active school -> crashed with 2+ schools)
                school = get_object_or_404(schoolDetails, id=student.school_id, flag=True, is_active=True)
                exam = get_object_or_404(ExamMaster, id=exam_id)

                marks = MarksEntry.objects.filter(
                    student=student,
                    is_active=True,
                    exam_subject__exam=exam
                ).select_related('exam_subject__subject')

                subjects = SubjectMaster.objects.filter(is_active=True)

                # Replace placeholders with actual values (basic ones; expand as needed)
                html_content = html_content.replace('{{ student.name }}', student.first_name)
                html_content = html_content.replace('{{ student.standard }}', str(student.standard))
                html_content = html_content.replace('{{student.division }}', str(student.division))
                html_content = html_content.replace('{{ student.roll_number }}', str(student.roll_number))
                html_content = html_content.replace('{{ exam.name }}', exam.name)
                html_content = html_content.replace('{{ generated_date }}', now_ist().strftime('%d-%m-%Y'))

                # Optionally loop through marks and inject dynamic content
                for mark in marks:
                    sub_name = mark.exam_subject.subject.subject_name
                    html_content = html_content.replace(f'{{{{ marks.{sub_name}.obtained }}}}', str(mark.mark_obtained))
                    html_content = html_content.replace(f'{{{{ marks.{sub_name}.total }}}}', str(mark.total_mark))

                # Basic styling
                css = CSS(string="""
                    body { font-family: sans-serif; font-size: 12px; }
                    table { width: 100%; border-collapse: collapse; margin-top: 10px; }
                    th, td { border: 1px solid black; padding: 5px; text-align: center; }
                    th { background: #eef; }
                """)

                pdf = HTML(string=html_content).write_pdf(stylesheets=[css])

                response = HttpResponse(pdf, content_type='application/pdf')
                response['Content-Disposition'] = f'inline; filename=marksheet_{student_id}.pdf'
                return response

            except json.JSONDecodeError:
                return JsonResponse({'error': 'Invalid JSON'}, status=400)
            except Exception as e:
                return JsonResponse({'error': safe_error(e)}, status=500)

        return JsonResponse({'error': 'Invalid request method'}, status=405)


test_generate_marksheet_pdf = TestGenerateMarksheetPdfView.as_view()  # old name kept for urls.py




# /////////////////////////////////  

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Timetable, ExamMaster, SubjectMaster, ExamSubject
from .serializers import TimetableSerializer

class TimetableCreateAPIView(APIView):
    """
    Create a new Timetable instance.
    """
    def post(self, request, *args, **kwargs):
        # Extract the foreign key fields from the request data
        exam_id = request.data.get('exam')
        school_id = request.data.get('school')
        subject_id = request.data.get('subject')
        exam_subject_id = request.data.get('exam_subject')

        if school_id:
            try:
                school_instance = schoolDetails.objects.get(id=school_id)
            except ExamMaster.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid school ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'status': 'error',
                'msg': 'School ID is required.',
            }, status=status.HTTP_400_BAD_REQUEST)
        # Check if the foreign key fields are valid
        if exam_id:
            try:
                exam_instance = ExamMaster.objects.get(id=exam_id)
            except ExamMaster.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid Exam ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'status': 'error',
                'msg': 'Exam ID is required.',
            }, status=status.HTTP_400_BAD_REQUEST)

        if subject_id:
            try:
                subject_instance = SubjectMaster.objects.get(id=subject_id)
            except SubjectMaster.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid Subject ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            subject_instance = None  # Subject is optional in your model, so allow it to be None

        if exam_subject_id:
            try:
                exam_subject_instance = ExamSubject.objects.get(id=exam_subject_id)
            except ExamSubject.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid Exam Subject ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            exam_subject_instance = None  # Exam Subject is optional in your model, so allow it to be None

        # Now prepare the data and pass it to the serializer
        data = request.data.copy()
        data['exam'] = exam_instance.id
        if subject_instance:
            data['subject'] = subject_instance.id
        if exam_subject_instance:
            data['exam_subject'] = exam_subject_instance.id

        serializer = TimetableSerializer(data=data)
        if serializer.is_valid():
            serializer.save()  # Save the instance after validation
            return Response({
                'status': 'success',
                'msg': 'Timetable created successfully.',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        # If serializer is not valid, return the errors
        return Response({
            'status': 'error',
            'msg': 'Validation failed.',
            'error': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



class TimetableUpdateAPIView(APIView):
    """
    Update an existing Timetable instance.
    """
    def post(self, request, *args, **kwargs):
        try:
            id = request.data.get('id')
            timetable = Timetable.objects.get(id=id)  # Get the timetable instance by primary key
        except Timetable.DoesNotExist:
            return Response({
                'status': 'error',
                'msg': 'Timetable not found.',
            }, status=status.HTTP_404_NOT_FOUND)

        # Extract the foreign key fields from the request data
        school_id=request.data.get('school')
        exam_id = request.data.get('exam')
        subject_id = request.data.get('subject')
        exam_subject_id = request.data.get('exam_subject')

        if school_id:
            try:
                school_instance = schoolDetails.objects.get(id=school_id)
            except ExamMaster.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid school ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'status': 'error',
                'msg': 'School ID is required.',
            }, status=status.HTTP_400_BAD_REQUEST)
        # Check if the foreign key fields are valid
        # Check if the foreign key fields are valid
        if exam_id:
            try:
                exam_instance = ExamMaster.objects.get(id=exam_id)
            except ExamMaster.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid Exam ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'status': 'error',
                'msg': 'Exam ID is required.',
            }, status=status.HTTP_400_BAD_REQUEST)

        if subject_id:
            try:
                subject_instance = SubjectMaster.objects.get(id=subject_id)
            except SubjectMaster.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid Subject ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            subject_instance = timetable.subject  # Use existing subject if not provided

        if exam_subject_id:
            try:
                exam_subject_instance = ExamSubject.objects.get(id=exam_subject_id)
            except ExamSubject.DoesNotExist:
                return Response({
                    'status': 'error',
                    'msg': 'Invalid Exam Subject ID provided.',
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            exam_subject_instance = timetable.exam_subject  # Use existing exam subject if not provided

        # Now prepare the data and pass it to the serializer
        data = request.data.copy()
        data['exam'] = exam_instance.id
        data['subject'] = subject_instance.id
        data['exam_subject'] = exam_subject_instance.id

        # Now use the serializer to validate and save the instance
        serializer = TimetableSerializer(timetable, data=data, partial=True)  # partial=True for updating only some fields
        if serializer.is_valid():
            serializer.save()  # Save the updated instance
            return Response({
                'status': 'success',
                'msg': 'Timetable updated successfully.',
                'data': serializer.data
            }, status=status.HTTP_200_OK)

        # If the serializer is not valid, return the validation errors
        return Response({
            'status': 'error',
            'msg': 'Validation failed.',
            'error': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



class TimetableRetrieveAPIView(APIView):
    """
    Retrieve a single Timetable instance by ID.
    """
    def post(self, request, pk, *args, **kwargs):
        try:
            timetable = Timetable.objects.get(pk=pk)
        except Timetable.DoesNotExist:
            return Response({
                'status': 'error',
                'msg': 'Timetable not found.',
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = TimetableSerializer(timetable)
        return Response({
            'status': 'success',
            'msg': 'Timetable retrieved successfully.',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


class TimetableListAPIView(APIView):
    """
    Retrieve all Timetable instances.
    """
    def post(self, request, *args, **kwargs):
        school_id=request.data.get('school')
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
        timetables = Timetable.objects.filter(school_id=school_id,is_active=True)  # Retrieves all Timetable records
        serializer = TimetableSerializer(timetables, many=True)
        return Response({
            'status': 'success',
            'msg': 'Timetables retrieved successfully.',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import ExamSubject
from .serializers import ExamSubjectSerializer  # Make sure this is defined

# class ExamSubjectretriveBySubView(APIView):
#     def post(self, request, *args, **kwargs):
#         school_id = request.data.get('school_id')
#         exam_id = request.data.get('exam_id')
#         subject_id = request.data.get('subject_id')  # single subject

#         if not all([school_id, exam_id, subject_id]):
#             return Response({'error': 'school_id, exam_id, and subject_id are required.'},
#                             status=status.HTTP_400_BAD_REQUEST)

#         try:
#             exam_subjects = ExamSubject.objects.filter(
#                 school_id=school_id,
#                 exam_id=exam_id,
#                 subjects=subject_id  # ManyToManyField lookup
#             ).distinct()

#             serializer = ExamSubjectSerializer2(exam_subjects, many=True)
#             return Response(serializer.data, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import ExamSubject
from .serializers import ExamSubjectSerializer2

class ExamSubjectretriveBySubView(APIView):
    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school_id')
        exam_id = request.data.get('exam_id')
        subject_id = request.data.get('subject_id')  # single subject

        if not all([school_id, exam_id, subject_id]):
            return Response({
                'status': False,
                'msg': 'Missing required fields: school_id, exam_id, subject_id',
                'error': 'ValidationError'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            exam_subjects = ExamSubject.objects.filter(
                school_id=school_id,
                exam_id=exam_id,
                subjects=subject_id
            ).distinct()

            serializer = ExamSubjectSerializer2(exam_subjects, many=True)
            return Response({
                'status': True,
                'msg': 'Exam subjects retrieved successfully',
                'data': serializer.data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                'status': False,
                'msg': 'An error occurred while retrieving exam subjects',
                'error': safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ExamTimetableFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("filter",filters)

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Timetable, filters)
            

            # Serialize the filtered data
            serializer = TimetableSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


# =====================================================================================
# Batch 4: current academic year + year-aware classroom lookup for exams
# =====================================================================================
from django.db import transaction as db_transaction


def exam_classroom(request, exam_id, standard, division):
    """Classroom of standard + division in the exam's school and academic year."""
    exam = ExamMaster.objects.filter(id=exam_id).select_related("year").first() if exam_id else None
    school = (exam.school_id if exam and exam.school_id else None) \
        or request.data.get("school") or request.data.get("school_id") or getattr(request.user, "school_id", None)
    year = (exam.year.year_range if exam and exam.year_id else None) or request.data.get("academic_year")
    return find_classroom(school, standard, division, year)


class AcademicYearSetCurrentView(ServiceAPIView):
    """
    POST marksheet/year_set_current/ {"id": 4} -> this year becomes the school's CURRENT year.
    Batch 8: only an OPEN year; switched under a row lock so a school never has two current years.
    """

    def handle(self, request):
        data = validated(YearIdSerializer, request.data)
        year = AcademicYear.all_objects.filter(id=data['id']).first()  # unscoped: clear 403 below
        if year is None:
            raise not_found('Academic year')
        if request.user.role != "SUPERADMIN" and year.school_id != request.user.school_id:
            raise ServiceError("You can only change your own school's year.", status_code=status.HTTP_403_FORBIDDEN)
        year = year_services.set_current(year, request.user)
        return success(f"{year.year_range} is now the current academic year.", AcademicYearSerializer(year).data)

class AcademicYearCurrentView(APIView):
    """POST marksheet/year_current/ {"school": 1} -> the school's current academic year (or null)."""

    def post(self, request):
        school = (request.data.get("school") or request.data.get("school_id")
                  or getattr(request.user, "school_id", None))
        year = AcademicYear.objects.filter(school=school, is_current=True).first() if school else None
        return Response({"status": "success", "msg": "Current academic year.",
                         "data": AcademicYearSerializer(year).data if year else None}, status=status.HTTP_200_OK)




# ///////////////////////////////////////////////////////////////////////////
# Batch 8: academic-year lifecycle - open / close / archive / reopen / summary

class AcademicYearOpenView(ServiceAPIView):
    """POST marksheet/year_open/ {"id": 4} -> DRAFT becomes OPEN."""

    def handle(self, request):
        data = validated(YearIdSerializer, request.data)
        year = year_services.get_year(request, data['id'], field='id')
        year = year_services.transition(year, year_services.Action.OPEN, request.user, data.get('reason', ''))
        return success(f'Academic year {year.year_range} is open.', AcademicYearSerializer(year).data)


class AcademicYearCloseView(ServiceAPIView):
    """
    POST marksheet/year_close/
        {"id": 4, "confirm": true, "acknowledge_pending_exam_records": false, "reason": "..."}
    Closes only after confirmation, when every student has a year-end decision and missing marks
    are entered or acknowledged; otherwise 409 with the summary. A closed year is read-only and
    stops being the current year.
    """

    def handle(self, request):
        data = validated(YearCloseSerializer, request.data)
        year = year_services.get_year(request, data['id'], field='id')
        year, summary = year_services.close_year(
            year, request.user, confirm=data.get('confirm', False),
            acknowledge_pending_exam_records=data.get('acknowledge_pending_exam_records', False),
            reason=data.get('reason', ''))
        return success(f'Academic year {year.year_range} is closed.',
                       {'academic_year': AcademicYearSerializer(year).data, 'summary': summary})


class AcademicYearArchiveView(ServiceAPIView):
    """POST marksheet/year_archive/ {"id": 4} -> CLOSED becomes ARCHIVED (still read-only, kept forever)."""

    def handle(self, request):
        data = validated(YearIdSerializer, request.data)
        year = year_services.get_year(request, data['id'], field='id')
        year = year_services.transition(year, year_services.Action.ARCHIVE, request.user, data.get('reason', ''))
        return success(f'Academic year {year.year_range} is archived.', AcademicYearSerializer(year).data)


class AcademicYearReopenView(ServiceAPIView):
    """
    POST marksheet/year_reopen/ {"id": 4, "reason": "Correct a marks entry approved by ..."}
    SUPER ADMIN only (access policy): exceptional correction of a CLOSED year. The reason is
    stored in the year's status history; close the year again after the correction.
    """

    def handle(self, request):
        data = validated(YearReopenSerializer, request.data)
        year = year_services.get_year(request, data['id'], field='id')
        year = year_services.transition(year, year_services.Action.REOPEN, request.user, data['reason'])
        return success(f'Academic year {year.year_range} is reopened for corrections.',
                       AcademicYearSerializer(year).data)


class AcademicYearSummaryView(ServiceAPIView):
    """POST marksheet/year_summary/ {"id": 4} -> counts for the year (no personal data) + status history."""

    def handle(self, request):
        data = validated(YearIdSerializer, request.data)
        year = year_services.get_year(request, data['id'], field='id')
        history = year.status_changes.order_by('-created_at', '-id')[:50]
        return success('Academic year summary.', {
            'academic_year': AcademicYearSerializer(year).data,
            'summary': year_services.year_summary(year),
            'status_history': YearStatusChangeSerializer(history, many=True).data,
        })
