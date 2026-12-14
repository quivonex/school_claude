from school_attendance.utils import debug_log, safe_error  # batch 5
from accounts.utils import audit_kwargs
from school_attendance.academic_year import year_variants  # batch 8
from django.forms import ValidationError
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status

from superuser.firebase_utils import send_push_notification
from update_app.models import FCMDevice
from school_profile.filters import apply_filters
from student_profile.models import StudentProfile
from .models import Classroom
from .serializers import ClassroomSerializer, DivisionSerializer, StandardSerializer

class ClassroomCreateAPIView(APIView):
    def post(self, request):
        try:
            school = request.data.get('school')
            academic_year = request.data.get('academic_year')
            standard = request.data.get('standard')
            division= request.data.get('division')  # List of dicts
            total_students=request.data.get('total_students')
            class_teacher=request.data.get('class_teacher')

            if  not division:
                return Response({
                    'msg': 'Division must be a non-empty ',
                    'status': 'error',
                    
                }, status=status.HTTP_400_BAD_REQUEST)

            if  not school:
                return Response({
                    'msg': 'school must be a non-empty ',
                    'status': 'error',
                    
                }, status=status.HTTP_400_BAD_REQUEST)




            # **Check if the class with the same standard and division already exists**
            # Batch 8: '2025-26' and '2025-2026' are the same year (stored normalized)
            existing_class = Classroom.all_objects.filter(
                school=school,
                academic_year__in=year_variants(academic_year) or {academic_year},
                standard=standard,
                division=division
            ).first()

            if existing_class:
                return Response({
                    'msg': f"Classroom with Standard '{standard}' and Division '{division}' already exists.",
                    'status': 'error',
                    'data': []
                }, status=status.HTTP_400_BAD_REQUEST)

            # created_classrooms = {}
            classroom_data = {
                    'school': school,
                    'academic_year': academic_year,
                    'standard': standard,
                    'division': division,
                    'total_students':total_students,
                    'class_teacher': class_teacher
                }

           

            serializer = ClassroomSerializer(data=classroom_data, context={'request': request})
            if serializer.is_valid():
                serializer.save(**audit_kwargs(request, 'created_by'))
                    
            else:
                return Response({
                        'msg': f"Validation failed for division ",
                        'status': 'error',
                        'errors': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)

            return Response({
                'msg': 'Classrooms created successfully',
                'status': 'success',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({
                'msg': 'Something went wrong while creating classrooms',
                'status': 'error',
                'errors': [safe_error(e)]
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class ClassroomRetrieveAPIView(APIView):
    def post(self, request):
        classroom_id = request.data.get('id')
        if not classroom_id:
            return Response({
                'msg': 'Classroom ID is required',
                'status': 'error',
                'data': []
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            classroom = Classroom.objects.get(id=classroom_id)
            serializer = ClassroomSerializer(classroom, context={'request': request})
            return Response({
                'msg': 'Classroom retrieved successfully',
                'status': 'success',
                'data': [serializer.data]
            }, status=status.HTTP_200_OK)
        except Classroom.DoesNotExist:
            return Response({
                'msg': 'Classroom not found',
                'status': 'error',
                'data': []
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                'msg': 'Something went wrong while retrieving the classroom',
                'status': 'error',
                'errors': [safe_error(e)]
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ClassroomUpdateAPIView(APIView):
    def post(self, request):
       
        classroom_id = request.data.get('id')
        if not classroom_id:
            return Response({
                'msg': 'Classroom ID is required',
                'status': 'error',
                'data': []
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            classroom = Classroom.objects.get(id=classroom_id)
            serializer = ClassroomSerializer(classroom, data=request.data, partial=True, context={'request': request})
            if serializer.is_valid():
                # Batch 8: one classroom per school + year + standard + division
                merged = {key: serializer.validated_data.get(key, getattr(classroom, key))
                          for key in ('school', 'academic_year', 'standard', 'division')}
                clash = Classroom.all_objects.filter(
                    school=merged['school'], academic_year__in=year_variants(merged['academic_year']) or {merged['academic_year']},
                    standard=merged['standard'], division=merged['division']).exclude(pk=classroom.pk).exists()
                if clash:
                    return Response({
                        'msg': 'Validation failed',
                        'status': 'error',
                        'errors': [{'division': [f"Standard '{merged['standard']}' division '{merged['division']}' "
                                                 f"already exists in {merged['academic_year']}."]}]
                    }, status=status.HTTP_400_BAD_REQUEST)
                serializer.save(**audit_kwargs(request, 'updated_by'))
                return Response({
                    'msg': 'Classroom updated successfully',
                    'status': 'success',
                    'data': [serializer.data]
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'msg': 'Validation failed',
                    'status': 'error',
                    'errors': [serializer.errors]
                }, status=status.HTTP_400_BAD_REQUEST)
        except Classroom.DoesNotExist:
            return Response({
                'msg': 'Classroom not found',
                'status': 'error',
                'data': []
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                'msg': 'Something went wrong while updating the classroom',
                'status': 'error',
                'errors': [safe_error(e)]
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from accounts.models import User
from .models import Classroom
from .serializers import ClassroomSerializer


class SchoolAdminClassroomListView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        # Allow school administrators and teachers to view classrooms.
        allowed_roles = {
            User.Role.ADMIN,
            User.Role.TEACHER,
        }

        if user.role not in allowed_roles:
            return Response({
                'msg': 'Only school administrators and teachers can access this API.',
                'status': 'error',
                'data': []
            }, status=status.HTTP_403_FORBIDDEN)

        # Get the school from the authenticated user.
        school_id = user.school_id

        if not school_id:
            return Response({
                'msg': 'No school is assigned to this user.',
                'status': 'error',
                'data': []
            }, status=status.HTTP_400_BAD_REQUEST)

        # Return only classrooms belonging to the user's school.
        classrooms = Classroom.objects.filter(
            school_id=school_id
        ).order_by('id')

        serializer = ClassroomSerializer(
            classrooms,
            many=True,
            context={'request': request}
        )

        return Response({
            'msg': 'Classrooms retrieved successfully.',
            'status': 'success',
            'school_id': school_id,
            'total_classrooms': len(serializer.data),
            'data': serializer.data
        }, status=status.HTTP_200_OK)


class ClassroomFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Classroom, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = ClassroomSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


        
# class StandardSchoolAPIView(APIView):
#     def post(self, request):
#         school_id = request.data.get('school_id')
#         if not school_id:
#             return Response({
#                 'msg': 'School ID is required',
#                 'status': 'error',
#                 'data': []
#             }, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             # classrooms = Classroom.objects.filter(school_id=school_id)
#             classrooms = Classroom.objects.filter(school_id=school_id).order_by('standard').distinct()

#             if classrooms.exists():
#                 serializer = StandardSerializer(classrooms, many=True, context={'request': request})
#                 return Response({
#                     'msg': 'Classrooms retrieved successfully',
#                     'status': 'success',
#                     'data': serializer.data
#                 }, status=status.HTTP_200_OK)
#             else:
#                 return Response({
#                     'msg': 'No classrooms found for this school',
#                     'status': 'error',
#                     'data': []
#                 }, status=status.HTTP_404_NOT_FOUND)

#         except Exception as e:
#             return Response({
#                 'msg': 'Something went wrong while retrieving classrooms',
#                 'status': 'error',
#                 'errors': [str(e)]
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
class StandardSchoolAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school_id')
        if not school_id:
            return Response({
                'msg': 'School ID is required',
                'status': 'error',
                'data': []
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            standards = Classroom.objects.filter(school_id=school_id).values('standard').distinct()

            if standards.exists():
                return Response({
                    'msg': 'Unique standards retrieved successfully',
                    'status': 'success',
                    'data': list(standards)  # returns list of {'standard': value}
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'msg': 'No classrooms found for this school',
                    'status': 'error',
                    'data': []
                }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                'msg': 'Something went wrong while retrieving classrooms',
                'status': 'error',
                'errors': [safe_error(e)]
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DivisionByStandardAPIView(APIView):
    
    def post(self, request):
        school_id = request.data.get('school_id')
        standard = request.data.get('standard')

        # Input validation
        if not school_id:
            return Response({
                'msg': 'Missing required field: school_id',
                'status': 'error',
                'data': [],
                'errors': ['school_id is required']
            }, status=status.HTTP_400_BAD_REQUEST)

        if not standard:
            return Response({
                'msg': 'Missing required field: standard',
                'status': 'error',
                'data': [],
                'errors': ['standard is required']
            }, status=status.HTTP_400_BAD_REQUEST)

        if not str(school_id).isdigit():
            return Response({
                'msg': 'Invalid data type for school_id',
                'status': 'error',
                'data': [],
                'errors': ['school_id must be numeric']
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            classrooms = Classroom.objects.filter(school_id=school_id, standard=standard)

            if classrooms.exists():
                result = []
                for classroom in classrooms:
                    teacher = classroom.class_teacher
                    if teacher:
                        teacher_name = f"{teacher.first_name or ''} {teacher.middel_name or ''} {teacher.last_name or ''}".strip().replace("  ", " ")
                    else:
                        teacher_name = None
                    
                    result.append({
                        'division': classroom.division,
                        'class_teacher_name': teacher_name
                    })

                return Response({
                    'msg': 'Divisions and teachers retrieved successfully.',
                    'status': 'success',
                    'data': result
                }, status=status.HTTP_200_OK)

            else:
                return Response({
                    'msg': 'No classrooms found for this standard in the given school.',
                    'status': 'success',
                    'data': []
                }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                'msg': 'Internal server error occurred while retrieving data.',
                'status': 'error',
                'data': [],
                'errors': [safe_error(e)]
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class RollNumbersAPIView(APIView):

    def post(self, request):
        school_id = request.data.get('school_id')
        standard = request.data.get('standard')
        division = request.data.get('division')

        # Input Validation
        errors = []
        if not school_id:
            errors.append("school_id is required")
        elif not str(school_id).isdigit():
            errors.append("school_id must be a numeric value")

        if not standard:
            errors.append("standard is required")

        if not division:
            errors.append("division is required")

        if errors:
            return Response({
                'msg': 'Validation error',
                'status': 'error',
                'data': [],
                'errors': errors
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Fetch roll numbers for the given school, standard, and division
            students = StudentProfile.objects.filter(
                school_id=school_id, 
                standard=standard, 
                division=division
            ).values_list('roll_number', flat=True)

            # Case: No students found
            if not students.exists():
                return Response({
                    'msg': 'No students found for the given school, standard, and division.',
                    'status': 'success',
                    'data': []
                }, status=status.HTTP_200_OK)

            # Success Response
            return Response({
                'msg': 'Roll numbers retrieved successfully.',
                'status': 'success',
                'data': list(students)
            }, status=status.HTTP_200_OK)

        except StudentProfile.DoesNotExist:
            return Response({
                'msg': 'No records found for the given school, standard, and division.',
                'status': 'error',
                'data': [],
                'errors': ['StudentProfile matching query does not exist']
            }, status=status.HTTP_404_NOT_FOUND)

        except ValueError as ve:
            return Response({
                'msg': 'Invalid input provided.',
                'status': 'error',
                'data': [],
                'errors': [str(ve)]
            }, status=status.HTTP_400_BAD_REQUEST)

        except TypeError as te:
            return Response({
                'msg': 'Type error occurred while processing the request.',
                'status': 'error',
                'data': [],
                'errors': [str(te)]
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                'msg': 'An internal server error occurred while retrieving roll numbers.',
                'status': 'error',
                'data': [],
                'errors': [safe_error(e)]
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        





# //////////////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Event, EventImage
from .serializers import EventSerializer, EventImageSerializer
from django.shortcuts import get_object_or_404

class EventCreateView(APIView):
    """API to create event with multiple images"""
    
    def post(self, request):
        try:
            # Serialize event data
            event_serializer = EventSerializer(data=request.data)
            if event_serializer.is_valid():
                event = event_serializer.save()

                # Handle multiple images
                images = request.FILES.getlist("images")  # Expecting multiple images
                for image in images:
                    EventImage.objects.create(event=event, image=image)


                 # ✅ Send push notification to all devices
                devices = FCMDevice.objects.exclude(token__isnull=True).exclude(token__exact='')

                for device in devices:
                    token = device.token
                    title = "New Event Published"
                    body = f"{event.event_name} - Check it out now!"
                    send_push_notification(token, title, body)
                return Response(
                    {
                        "msg": "Event created successfully.",
                        "status": "success",
                        "data": EventSerializer(event).data,
                    },
                    status=status.HTTP_201_CREATED,
                )

            return Response(
                {
                    "msg": "Event creation failed.",
                    "status": "error",
                    "errors": event_serializer.errors,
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


# /////////////////////////////////////////////////////////////////////////////////////


# class EventRetrieveView(APIView):
#     """API to retrieve events with a POST request (supports optional filtering)."""
    
#     def post(self, request):
#         try:
#             filters = {}
            
#             # Optional filters
#             if "event_name" in request.data:
#                 filters["event_name__icontains"] = request.data["event_name"]
#             if "event_date" in request.data:
#                 filters["event_date"] = request.data["event_date"]

#             # Retrieve events based on filters
#             events = Event.objects.filter(**filters)
#             serializer = EventSerializer(events, many=True,context={'request': request})

#             return Response(
#                 {
#                     "msg": "Events retrieved successfully.",
#                     "status": "success",
#                     "data": serializer.data,
#                 },
#                 status=status.HTTP_200_OK,
#             )

#         except Exception as e:
#             return Response(
#                 {
#                     "msg": "An error occurred.",
#                     "status": "error",
#                     "error_details": str(e),
#                 },
#                 status=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             )

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Event
from .serializers import EventSerializer

class EventRetrieveView(APIView):
    """API to retrieve a single event by ID using a POST request."""

    def post(self, request):
        try:
            debug_log("request.data",request.data)
            event_id = request.data.get("id")  # Get event ID from request
            debug_log("event_id",event_id)
            if not event_id:
                return Response({
                    "msg": "Event ID is required.",
                    "status": "error",
                    "data": []
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                event = Event.objects.get(event_id=event_id)

                active_images = EventImage.objects.filter(event=event, is_active=True)
                event_data = EventSerializer(event, context={'request': request})

                # event_data["gallery_images"] = EventImageSerializer(active_images, many=True).data

                # serializer = EventSerializer(event_data, context={'request': request})
                return Response({
                    "msg": "Event retrieved successfully.",
                    "status": "success",
                    "data": event_data.data,
                }, status=status.HTTP_200_OK)
            except Event.DoesNotExist:
                return Response({
                    "msg": "Event not found.",
                    "status": "error",
                    "data": [],
                }, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({
                "msg": "An error occurred.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# ///////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Event
from .serializers import EventSerializer

class EventUpdateView(APIView):
    """API to update an event using a POST request."""
    
    def post(self, request):
        try:
            event_id = request.data.get("id")

            debug_log("request",request.data)
            if not event_id:
                return Response(
                    {"msg": "Event ID is required.", "status": "error"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            
            try:
                event = Event.objects.get(event_id=event_id)
                images_to_delete = request.data.get('delete_images', [])  # Expecting a list of image IDs
                # images_to_delete = request.data.get("images_to_delete", "")
                # Convert "5,6" => [5, 6]
                debug_log("images_to_delete ll",images_to_delete)
                image_ids = [int(i) for i in images_to_delete.split(",") if i.strip().isdigit()]

                debug_log("images_to_delete jj",image_ids)

                if(image_ids):

                    debug_log("images_to_delete",image_ids)
                    for img_id in image_ids:
                        debug_log("img_id",img_id)
                        try:
                            image_obj = EventImage.objects.get(id=img_id, event=event)
                            image_obj.is_active=False  # Delete the file
                            image_obj.save()  # Remove from DB
                        except EventImage.DoesNotExist:
                            continue  # Ignore if image doesn't exist
            # Fetch the event
            except Event.DoesNotExist:
                return Response(
                    {"msg": "Event not found.", "status": "error"},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Serialize with partial update
        
            # active_images = EventImage.objects.filter(event=event, is_active=True)
            # event_data = EventSerializer(event, context={'request': request}).data

            # event_data["gallery_images"] = EventImageSerializer(active_images, many=True).data

            # serializer = EventSerializer(event_data, data=request.data, context={'request': request},partial=True)
            serializer = EventSerializer(event, data=request.data, partial=True)

            if serializer.is_valid():
                serializer.save()

                images = request.FILES.getlist("images")  # Expecting multiple images
                for image in images:
                    EventImage.objects.create(event=event, image=image)
                    
                return Response(
                    {
                        "msg": "Event updated successfully.",
                        "status": "success",
                        "data": serializer.data
                    },
                    status=status.HTTP_200_OK
                )

            return Response(
                {"msg": "Failed to update event.", "status": "error", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        except Exception as e:
            return Response(
                {"msg": "An error occurred.", "status": "error", "error_details": safe_error(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class EventListView(APIView):
    """API to retrieve all events using a POST request."""

    def post(self, request):
        try:
            school_id = request.data.get('school_id')
            events = Event.objects.filter(school_id=school_id,is_active=True)
            serializer = EventSerializer(events, many=True,context={'request': request})

            return Response(
                {
                    "msg": "Events retrieved successfully.",
                    "status": "success",
                    "data": serializer.data
                },
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {"msg": "An error occurred.", "status": "error", "error_details": safe_error(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )




class EventSoftDeleteView(APIView):
    def post(self, request, *args, **kwargs):
        event_id = request.data.get('id')
        
        if not event_id:
            return Response(
                {"message": "Event ID is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            event = Event.objects.get(event_id=event_id)
            event.is_active = False  # Soft delete
            event.save()

            return Response(
                {
                    "message": "Event successfully marked as inactive.",
                    "status": "success",
                    "data": EventSerializer(event).data
                },
                status=status.HTTP_200_OK
            )

        except Event.DoesNotExist:
            return Response(
                {"message": "Event not found."},
                status=status.HTTP_404_NOT_FOUND
            )




class EventFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(Event, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = EventSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)




# ///////////////////////////////////////////////////////////////////////////
# Batch 8: year-wise classrooms (the existing classroom APIs above are unchanged)

from marksheet.services import get_year  # noqa: E402
from school_attendance.api import ServiceAPIView, paginate, request_params, success, validated  # noqa: E402

from . import services as classroom_services  # noqa: E402
from .serializers import (CopyClassroomsSerializer, StudentCountSerializer, YearClassroomCreateSerializer,  # noqa: E402
                          YearClassroomFilterSerializer, YearClassroomOutputSerializer, YearDivisionsSerializer)


class YearClassroomCreateView(ServiceAPIView):
    """
    POST school_class/year/create/
        {"academic_year_id": 2, "standard": "6", "division": "A", "class_teacher_id": 7}
    Same standard + division only once per year (409); not in a closed year (409).
    """

    def handle(self, request):
        data = validated(YearClassroomCreateSerializer, request.data)
        year = get_year(request, data['academic_year_id'])
        room = classroom_services.create_classroom(year, data, request.user)
        return success('Classroom created successfully.', YearClassroomOutputSerializer(room).data,
                       status.HTTP_201_CREATED)


class YearClassroomListView(ServiceAPIView):
    """
    POST school_class/year/list/ {"academic_year_id": 2, "standard": "6", "page": 1, "page_size": 50}
    TEACHER: only assigned classrooms.
    """

    def handle(self, request):
        params = request_params(request)
        data = validated(YearClassroomFilterSerializer, params)
        year = get_year(request, data['academic_year_id'])
        queryset = classroom_services.classroom_scope_for(
            request, classroom_services.year_classrooms(year, data.get('standard'), data.get('division')))
        items, meta = paginate(queryset, params)
        return success('Classrooms retrieved successfully.', {
            'academic_year_id': year.id, 'year_range': year.year_range,
            'results': YearClassroomOutputSerializer(items, many=True).data, 'pagination': meta})


class YearStandardsView(ServiceAPIView):
    """POST school_class/year/standards/ {"academic_year_id": 2} -> ["1", "2", ...]"""

    def handle(self, request):
        data = validated(YearClassroomFilterSerializer, request_params(request))
        year = get_year(request, data['academic_year_id'])
        return success('Standards retrieved successfully.',
                       {'academic_year_id': year.id, 'standards': classroom_services.standards_of_year(year)})


class YearDivisionsView(ServiceAPIView):
    """POST school_class/year/divisions/ {"academic_year_id": 2, "standard": "6"} -> ["A", "B"]"""

    def handle(self, request):
        data = validated(YearDivisionsSerializer, request_params(request))
        year = get_year(request, data['academic_year_id'])
        return success('Divisions retrieved successfully.', {
            'academic_year_id': year.id, 'standard': data['standard'],
            'divisions': classroom_services.divisions_of_year(year, data['standard'])})


class CopyPreviousYearClassroomsView(ServiceAPIView):
    """
    POST school_class/year/copy_previous/
        {"source_academic_year_id": 1, "target_academic_year_id": 2, "copy_class_teacher": false,
         "standards": ["5", "6"]}
    Creates the target year's missing classrooms; existing ones are skipped and never changed.
    """

    def handle(self, request):
        data = validated(CopyClassroomsSerializer, request.data)
        source = get_year(request, data['source_academic_year_id'], field='source_academic_year_id')
        target = get_year(request, data['target_academic_year_id'], field='target_academic_year_id')
        result = classroom_services.copy_classrooms(source, target, request.user,
                                                    copy_class_teacher=data.get('copy_class_teacher', False),
                                                    standards=data.get('standards'))
        return success(f"{len(result['created'])} classroom(s) created, {len(result['skipped'])} skipped.",
                       {'source_academic_year_id': source.id, 'target_academic_year_id': target.id, **result},
                       status.HTTP_201_CREATED if result['created'] else status.HTTP_200_OK)


class YearClassroomStudentCountView(ServiceAPIView):
    """POST school_class/year/student_count/ {"academic_year_id": 2, "classroom_id": 8?} -> counts per classroom."""

    def handle(self, request):
        data = validated(StudentCountSerializer, request_params(request))
        year = get_year(request, data['academic_year_id'])
        ids = None
        if data.get('classroom_id'):
            ids = [data['classroom_id']]
        if classroom_services.user_role(request) == 'TEACHER':
            allowed = classroom_services.teacher_classroom_ids(request)
            ids = [i for i in (ids or allowed) if i in allowed]
        rows = classroom_services.student_counts(year, ids)
        return success('Student counts retrieved successfully.', {
            'academic_year_id': year.id, 'classrooms': rows,
            'total_enrolled': sum(r['enrolled'] for r in rows),
            'total_studying': sum(r['studying'] for r in rows)})
