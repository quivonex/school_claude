from school_attendance.academic_year import students_for_class, current_class_values
from school_attendance.utils import debug_log, safe_error, today_ist  # batch 5
from school_attendance.academic_year import find_classroom, get_classroom
from accounts.utils import audit_kwargs
import io
import barcode
from django.forms import ValidationError
from django.http import HttpResponse
import qrcode
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from marksheet.models import AcademicYear
from superuser.firebase_utils import send_push_notification
from update_app.models import FCMDevice
from school_class_teacher.serializers import TeacherProfileSerializer
from school_class_teacher.models import teacherProfile
from school_profile.filters import apply_filters
from school_classroom.models import Classroom
from student_addmission.models import Admission
from .models import StudentProfile
from .serializers import StudentProfileSerializer
from school_profile.models import Trust, schoolDetails

from django.conf import settings
from django.contrib.auth.hashers import check_password

class StudentProfileCreateView(APIView):
    def post(self, request):
        debug_log("req",request.data)
        
        # admission_form_id = request.data.get("admission_form_id")
       

        try:
            # admission_form = Admission.objects.get(id=admission_form_id)
            school_obj = schoolDetails.objects.get(id=request.data.get("school"))
            school_id=request.data.get("school")
        except Admission.DoesNotExist:
            return Response(
                {
                    "message": "Invalid admission_form_id. Record not found.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_404_NOT_FOUND
            )
        except schoolDetails.DoesNotExist:
            return Response(
                {
                    "message": "Invalid school_id. School not found.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # Fetch classroom based on standard and division
        standard = request.data.get("standard")
        division = request.data.get("division")
        debug_log("standard",standard)
        debug_log("division",division)

        # Batch 4: year-aware (body academic_year, else the school's current year)
        classroom = find_classroom(school_obj, standard, division, request.data.get("academic_year"))

        if not classroom:
            return Response(
                {
                    "message": "No classroom found for the given standard and division.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # Prepare student profile data
        student_data = {
            # "admission_form": admission_form.id,
            "school": request.data.get("school"),
            "first_name":request.data.get("first_name"),
            "middle_name":request.data.get("middle_name") ,
            "last_name": request.data.get("last_name"),
            "date_of_birth":request.data.get("date_of_birth"),
            "gender":request.data.get("gender"),
            "blood_group":request.data.get("blood_group"),
            "religion": request.data.get("religion"),
            "caste": request.data.get("caste"),
            "birth_place":request.data.get("birth_place"),
            "category":request.data.get("category"),
            "aadhar_card_number": request.data.get("aadhar_card_number"),
            "birth_certificate": request.FILES.get("birth_certificate", None),
            "student_photo": request.FILES.get("student_photo", None),
            "parent_full_name":request.data.get("parent_full_name"),
            "guardian_full_name":request.data.get("guardian_full_name"),
            "parent_mobile":request.data.get("parent_mobile"),
            "guardian_mobile":request.data.get("guardian_mobile"),
            "parent_occupation":request.data.get("parent_occupation"),
            "guardian_occupation":request.data.get("guardian_occupation"),
            "parent_education": request.data.get("parent_education"),
            "guardian_education": request.data.get("guardian_education"),
            "mother_full_name":request.data.get("mother_full_name"),
            "mother_occupation":request.data.get("mother_occupation"),
            "annual_income":request.data.get("annual_income"),
            "guardian_relation":request.data.get("guardian_relation"),
            "parent_address":request.data.get("parent_address"),
            "guardian_address":request.data.get("guardian_address"),
            "state":request.data.get("state"),
            "pin_code": request.data.get("pin_code"),
            "disability": request.data.get("disability"),
            "type_of_disability":request.data.get("type_of_disability"),
            "medical_certificate": request.FILES.get("medical_certificate", None), 
            # "medical_certificate": admission_form.medical_certificate,
            "parent_email":request.data.get("parent_email"),
            "nationality":request.data.get("nationality"),
            "mother_tongue":request.data.get("mother_tongue"),
            "rte_number":request.data.get("rte_number"),
            "saral_id": request.data.get("saral_id"),
            "classroom":classroom.id,  # Assign the found classroom
            "username": request.data.get("username"),
            "password": request.data.get("password"),
            "roll_number":request.data.get("roll_number"),
            "standard":request.data.get("standard"),
            "division":request.data.get("division"),
        }
        # 
        student_data['admission_form'] = None

        # Serialize and save the student profile
        serializer = StudentProfileSerializer(data=student_data)
        if serializer.is_valid():
            
            student_profile = serializer.save(**audit_kwargs(request, 'created_by'))
            record_enrollment(student_profile, student_profile.classroom, StudentEnrollment.Status.STUDYING, request.user)
            qr_code_url = generate_student_qr(student_profile.id)
            # assign_roll_numbers(standard, division, school_id)
            return Response(
                {
                    "message": "Student profile created successfully.",
                    "status": "success",
                    "data": {
                    **serializer.data,
                    "qr_code_url": qr_code_url
                } 
                },
                status=status.HTTP_201_CREATED
            )

        return Response(
            {
                "message": "Failed to create student profile.",
                "status": "error",
                "data": serializer.errors
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    

class StudentProfileRetrieveView(APIView):
    def post(self, request):
        student_id = request.data.get("student_id")
        school_id = request.data.get("school_id")

        if not student_id or not school_id:
            return Response(
                {
                    "message": "Missing required fields: student_id and school_id.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        student = get_object_or_404(StudentProfile, id=student_id, school_id=school_id)
        serializer = StudentProfileSerializer(student, context={"request": request})

        # ✅ Combine full name
        student_full_name = " ".join(filter(None, [
            student.first_name, 
            student.middle_name, 
            student.last_name
        ]))

        # ✅ Get classroom details
        # Batch 4: the student's own classroom first (year-aware fallback)
        classroom = student.classroom or find_classroom(school_id, student.standard, student.division)

        # ✅ Get class teacher details
        class_teacher_name = "No Teacher Assigned"
        if classroom and classroom.class_teacher:
            class_teacher_name = " ".join(filter(None, [
                classroom.class_teacher.first_name, 
                classroom.class_teacher.middel_name, 
                classroom.class_teacher.last_name
            ]))

        # ✅ Handle `student_photo` field
        student_photo_url = None
        if hasattr(student, "student_photo") and student.student_photo:
            student_photo_url = request.build_absolute_uri(student.student_photo.url)

        # ✅ Construct response
        response_data = {
            "id": student.id,
            "full_name": student_full_name,
            "standard": current_class_values(student)[0],
            "division": current_class_values(student)[1],
            "class_teacher_name": class_teacher_name,
            "student_photo": student_photo_url,  # ✅ Now it correctly uses `student_photo`
            **serializer.data  
        }

        return Response(
            {
                "message": "Student profile retrieved successfully.",
                "status": "success",
                "data": response_data
            },
            status=status.HTTP_200_OK
        )



        
class StudentProfileRetrieve(APIView):
    def post(self, request):
        standard = request.data.get("standard")
        division = request.data.get("division")
        id = request.data.get("id")
        school_id = request.data.get("school")

        if not all([standard, division, id, school_id]):
            return Response(
                {
                    "message": "Missing required fields: standard, division, id, and school_id.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # ✅ Retrieve student based on standard, division, roll number, and school_id
        student = get_object_or_404(
            StudentProfile, 
            classroom__standard=standard,
            classroom__division=division,
            classroom__school_id=school_id,
            id=id,
            school_id=school_id
        )

        serializer = StudentProfileSerializer(student, context={"request": request})

        # ✅ Combine full name
        student_full_name = " ".join(filter(None, [
            student.first_name, 
            student.middle_name, 
            student.last_name
        ]))

        # ✅ Get classroom details
        classroom = find_classroom(school_id, standard, division, request.data.get("academic_year"))  # batch 4

        # ✅ Get class teacher details
        class_teacher_name = "No Teacher Assigned"
        if classroom and classroom.class_teacher:
            class_teacher_name = " ".join(filter(None, [
                classroom.class_teacher.first_name, 
                classroom.class_teacher.middel_name, 
                classroom.class_teacher.last_name
            ]))

        # ✅ Handle `student_photo` field
        student_photo_url = None
        if hasattr(student, "student_photo") and student.student_photo:
             student_photo_url = request.build_absolute_uri(student.student_photo.url)


        # ✅ Construct response
        response_data = {
            "id": student.id,
            "full_name": student_full_name,
            "standard": current_class_values(student)[0],
            "division": current_class_values(student)[1],
            "roll_number": student.roll_number,
            "class_teacher_name": class_teacher_name,
            "student_photo": student_photo_url,  
            **serializer.data  
        }

        return Response(
            {
                "message": "Student profile retrieved successfully.",
                "status": "success",
                "data": response_data
            },
            status=status.HTTP_200_OK
        )


# 🚀 Update Student Profile

# class StudentProfileUpdateView(APIView):
#     def post(self, request):
#         student_id = request.data.get("id")
#         school_id = request.data.get("school")

#         if not student_id or not school_id:
#             return Response(
#                 {
#                     "message": "Missing required fields: student_id and school_id.",
#                     "status": "error"
#                 },
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         # Retrieve student profile
#         student = get_object_or_404(StudentProfile, id=student_id, school_id=school_id)

#         # Serialize and update the student profile
#         serializer = StudentProfileSerializerU(student, data=request.data, partial=True)

#         if serializer.is_valid():
#             updated_fields = {}  # ✅ Store only updated fields

#             # ✅ Identify changed fields before saving
#             for field, value in request.data.items():
#                 if hasattr(student, field) and getattr(student, field) != value:
#                     updated_fields[field] = value

#             serializer.save()

#             # ✅ Check if standard or division was updated
#             standard = request.data.get("standard", student.standard)
#             division = request.data.get("division", student.division)

#             # Fetch classroom based on updated standard & division
#             classroom = Classroom.objects.filter(
#                 standard=str(standard),
#                 division__iexact=division,
#                 school_id=school_id
#             ).first()

#             if classroom:
#                 # ✅ If standard/division is changed, update student profile
#                 if student.standard != standard or student.division != division:
#                     student.standard = standard
#                     student.division = division
#                     student.classroom_id = classroom.id  # ✅ Update classroom ID
#                     student.save()

#                     updated_fields["standard"] = standard
#                     updated_fields["division"] = division
#                     updated_fields["classroom_id"] = classroom.id  # ✅ Return updated classroom_id

#                 # ✅ Fetch class teacher name
#                 if classroom.class_teacher:
#                     class_teacher_name = " ".join(filter(None, [
#                         classroom.class_teacher.first_name, 
#                         classroom.class_teacher.middel_name, 
#                         classroom.class_teacher.last_name
#                     ]))
#                     updated_fields["class_teacher_name"] = class_teacher_name

#             return Response(
#                 {
#                     "message": "Student profile updated successfully.",
#                     "status": "success",
#                     "updated_fields": updated_fields  # ✅ Show only updated fields
#                 },
#                 status=status.HTTP_200_OK
#             )

#         return Response(
#             {
#                 "message": "Invalid data.",
#                 "status": "error",
#                 "errors": serializer.errors
#             },
#             status=status.HTTP_400_BAD_REQUEST
#         )

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import StudentProfile, Classroom
from .serializers import StudentProfileSerializerU  # Assuming you have this
import logging

logger = logging.getLogger(__name__)

# class StudentProfileUpdateView(APIView):
#     def post(self, request):
#         try:
#             student_id = request.data.get("id")
#             school_id = request.data.get("school")

#             if not student_id or not school_id:
#                 return Response({
#                     "message": "Missing required fields: student_id and school_id.",
#                     "status": "error"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             student = get_object_or_404(StudentProfile, id=student_id, school_id=school_id)

#             serializer = StudentProfileSerializerU(student, data=request.data, partial=True)

#             if serializer.is_valid():
#                 updated_fields = {}

#                 # Detect field updates
#                 for field, value in serializer.validated_data.items():
#                     try:
#                         original_value = getattr(student, field)
#                         if original_value != value:
#                             updated_fields[field] = value
#                     except Exception as e:
#                         logger.warning(f"Error comparing field {field}: {e}")

#                 serializer.save()

#                 # Handle classroom logic
#                 standard = request.data.get("standard", student.standard)
#                 division = request.data.get("division", student.division)

#                 classroom = Classroom.objects.filter(
#                     standard=str(standard),
#                     division__iexact=division,
#                     school_id=school_id
#                 ).first()

#                 if classroom:
#                     if student.standard != standard or student.division != division:
#                         student.standard = standard
#                         student.division = division
#                         student.classroom_id = classroom.id
#                         student.save()

#                         updated_fields["standard"] = standard
#                         updated_fields["division"] = division
#                         updated_fields["classroom_id"] = classroom.id

#                     if classroom.class_teacher:
#                         class_teacher_name = " ".join(filter(None, [
#                             classroom.class_teacher.first_name,
#                             classroom.class_teacher.middel_name,
#                             classroom.class_teacher.last_name
#                         ]))
#                         updated_fields["class_teacher_name"] = class_teacher_name

#                 return Response({
#                     "message": "Student profile updated successfully.",
#                     "status": "success",
#                     "updated_fields": updated_fields
#                 }, status=status.HTTP_200_OK)

#             return Response({
#                 "message": "Invalid data.",
#                 "status": "error",
#                 "errors": serializer.errors
#             }, status=status.HTTP_400_BAD_REQUEST)

#         except Exception as e:
#             logger.exception("An error occurred while updating student profile.")
#             return Response({
#                 "message": "An unexpected error occurred.",
#                 "status": "error",
#                 "details": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import StudentProfile
from .serializers import StudentProfileSerializer

class UpdateStudentProfileAPIView(APIView):
    def post(self, request):
        debug_log("data",request.data)
        student_id = request.data.get('id')
        school_id=request.data.get("school")
        standard = request.data.get("standard")
        division = request.data.get("division")
        if not student_id:
            return Response({
                "success": False,
                "message": "student_id is required in the request body."
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = StudentProfile.objects.get(id=student_id)
        except StudentProfile.DoesNotExist:
            return Response({
                "success": False,
                "message": "StudentProfile not found."
            }, status=status.HTTP_404_NOT_FOUND)

        classroom = find_classroom(school_id, standard, division, request.data.get("academic_year"))  # batch 4
        data = request.data.copy()
        if classroom:
            debug_log("class",classroom)
            data['classroom']=classroom.id

        serializer = StudentProfileSerializer(student, data, partial=True)

        if serializer.is_valid():
            serializer.save(**audit_kwargs(request, 'updated_by'))  # adjust if needed
            return Response({
                "success": True,
                "message": "Student profile updated successfully",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        return Response({
            "success": False,
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

# # class StudentProfileQR(APIView):
#     def post(self, request):
#         # Get roll_number, standard, and division from request
#         roll_number = request.data.get("roll_number")
#         standard = request.data.get("standard")
#         division = request.data.get("division")

#         if not roll_number or not standard or not division:
#             return Response({"error": "roll_number, standard, and division are required"}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             # Fetch student data
#             student = StudentProfile.objects.get(roll_number=roll_number, standard=standard, division=division)
            
#             classroom = classroomDetails.objects.filter(
#                 class_name=student.class_name, 
#                 division=student.division, 
#                 standard=student.standard
#             ).first()

#             if not classroom:
#                 return Response({"error": "Classroom details not found for this student"}, status=status.HTTP_404_NOT_FOUND)
            
#             # Prepare student data for QR code
#             student_data = {
#                 "roll_number": roll_number,
#                 "name": f"{student.first_name} {student.middle_name} {student.last_name}",
#                 "class_name": classroom.class_name,
#                 "division": classroom.division,
#                 "standard": classroom.standard,
#             }

#             # Convert student data to string for QR code
#             qr_data = "\n".join([f"{key}: {value}" for key, value in student_data.items()])

#             # Generate QR code
#             qr = qrcode.make(qr_data)

#             # Define save path
#             qr_folder = os.path.join(settings.MEDIA_ROOT, "Student_Profile_QR")
#             os.makedirs(qr_folder, exist_ok=True)  # Ensure directory exists

#             qr_filename = f"{roll_number}_{student.first_name}_{student.middle_name}_{student.last_name}_QR.png"
#             qr_path = os.path.join(qr_folder, qr_filename)

#             # Save QR code image
#             qr.save(qr_path)

#             # Generate URL for QR code
#             qr_url = f"{settings.MEDIA_URL}Student_Profile_QR/{qr_filename}"

#             return Response({"message": "QR code generated successfully", "qr_code_url": qr_url}, status=status.HTTP_201_CREATED)

#         except StudentProfile.DoesNotExist:
#             return Response({"error": "Student not found"}, status=status.HTTP_404_NOT_FOUND)
# import os
# import qrcode
# from django.conf import settings
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from .models import StudentProfile


def generate_student_qr(student_id):
    try:
        student = StudentProfile.objects.get(id=student_id)

        if not student.classroom:
            return None

        classroom = student.classroom

        qr_data = {
            "student_id": student.id,
            "roll_number": student.roll_number,
            "name": f"{student.first_name} {student.middle_name or ''} {student.last_name}".strip(),
            "division": classroom.division,
            "standard": classroom.standard,
        }

        qr_text = "\n".join([f"{key}: {value}" for key, value in qr_data.items()])
        qr = qrcode.make(qr_text)

        buffer = io.BytesIO()
        qr.save(buffer, format="PNG")
        buffer.seek(0)

        file_name = f"qr_code_{student.id}.png"
        student.qr_code.save(file_name, ContentFile(buffer.getvalue()), save=True)

        return student.qr_code.url if student.qr_code else None

    except StudentProfile.DoesNotExist:
        return None


from django.core.files.base import ContentFile
class GenerateStudentQRCodeView(APIView):
    def post(self, request):
        student_id = request.data.get("student_id")

        if not student_id:
            return Response({"message": "Student ID is required", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = StudentProfile.objects.get(id=student_id)

            # Ensure student has a classroom assigned
            if not student.classroom:
                return Response({"message": "Classroom details not found for this student", "status": "error"}, status=status.HTTP_404_NOT_FOUND)

            classroom = student.classroom

            qr_data = {
                "student_id": student.id,
                "roll_number": student.roll_number,
                "name": f"{student.first_name} {student.middle_name or ''} {student.last_name}".strip(),
                "division": classroom.division,
                "standard": classroom.standard,
            }

            qr_text = "\n".join([f"{key}: {value}" for key, value in qr_data.items()])
            qr = qrcode.make(qr_text)

            buffer = io.BytesIO()
            qr.save(buffer, format="PNG")
            buffer.seek(0)

            # Save QR code to the StudentProfile model
            file_name = f"qr_code_{student.id}.png"
            student.qr_code.save(file_name, ContentFile(buffer.getvalue()), save=True)

            return Response({"message": "QR code generated and saved successfully", "qr_code_url": student.qr_code.url, "status": "success"}, status=status.HTTP_201_CREATED)

        except StudentProfile.DoesNotExist:
            return Response({"message": "Student not found", "status": "error"}, status=status.HTTP_404_NOT_FOUND)
        


from barcode.writer import ImageWriter

class GenerateStudentBarcodeView(APIView):
    def post(self, request):
        student_id = request.data.get("student_id")

        if not student_id:
            return Response({"message": "Student ID is required", "status": "error"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = StudentProfile.objects.get(id=student_id)

            # Ensure student has a classroom assigned
            if not student.classroom:
                return Response({"message": "Classroom details not found for this student", "status": "error"}, status=status.HTTP_404_NOT_FOUND)

            # Generate barcode data (using roll number)
            barcode_data = student.roll_number  

            # Select barcode format (Code128 supports alphanumeric)
            barcode_format = barcode.get_barcode_class("code128")

            # Generate barcode
            barcode_instance = barcode_format(barcode_data, writer=ImageWriter())

            # Save barcode to a buffer
            buffer = io.BytesIO()
            barcode_instance.write(buffer)
            buffer.seek(0)

            return HttpResponse(buffer, content_type="image/png")

        except StudentProfile.DoesNotExist:
            return Response({"message": "Student not found", "status": "error"}, status=status.HTTP_404_NOT_FOUND)


# import matplotlib.pyplot as plt
# from io import BytesIO
# from django.http import HttpResponse
# from rest_framework.views import APIView
# from rest_framework import status
# from student_profile.models import StudentProfile
# from school_profile.models import schoolDetails

# class StudentGenderBarChartView(APIView):
#     def post(self, request):
#         school_id = request.data.get("id")  # Fetch school ID from request body

#         if not school_id:
#             return HttpResponse("School ID is required", status=status.HTTP_400_BAD_REQUEST)

#         try:
#             school = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return HttpResponse("Invalid School ID", status=status.HTTP_404_NOT_FOUND)

#         # Count number of boys and girls
#         boys_count = StudentProfile.objects.filter(school__id=school_id, gender="Male").count()
#         girls_count = StudentProfile.objects.filter(school__id=school_id, gender="Female").count()

#         if boys_count == 0 and girls_count == 0:
#             return HttpResponse("No student data available for this school.", status=status.HTTP_200_OK)

#         # Bar Chart Data
#         labels = ['Boys', 'Girls']
#         counts = [boys_count, girls_count]
#         colors = ['#1E90FF', '#FF69B4']

#         # Create Bar Chart
#         plt.figure(figsize=(7, 6), dpi=120)
#         plt.bar(labels, counts, color=colors, width=0.5, edgecolor='black', linewidth=1.5)
#         plt.xlabel('Gender', fontsize=14, fontweight='bold', color='#333')
#         plt.ylabel('Number of Students', fontsize=14, fontweight='bold', color='#333')
#         plt.title(f"Student Gender Distribution - {school.school_name}", fontsize=16, fontweight='bold', color='#444')

#         # Convert plot to HTTP Response
#         buffer = BytesIO()
#         plt.savefig(buffer, format="png", bbox_inches="tight", transparent=True)
#         plt.close()
#         buffer.seek(0)

#         return HttpResponse(buffer.getvalue(), content_type="image/png")


# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from .models import StudentProfile
from django.db.models import F

class GenerateRollNumberView(APIView):
    """
    Generate roll numbers for students based on admin's choice 
    (surname, mother_first_name, or first_name) and assign them in ascending order.
    """
    def post(self, request):
        standard = request.data.get("standard")
        division = request.data.get("division")
        roll_number_type = request.data.get("roll_number_type")

        if not standard or not division or not roll_number_type:
            return Response(
                {"error": "Missing required fields: standard, division, roll_number_type"},
                status=status.HTTP_400_BAD_REQUEST
            )

        valid_types = ["surname", "mother_first_name", "first_name"]
        if roll_number_type not in valid_types:
            return Response(
                {"error": "Invalid roll_number_type. Choose from: surname, mother_first_name, first_name"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Fetch classroom
        try:
            classroom = get_classroom(request.data.get("school") or request.user.school_id, standard, division,
                                      request.data.get("academic_year"))  # batch 4: school + year aware
        except Classroom.DoesNotExist:
            return Response(
                {"error": "No classroom found for the specified standard and division."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Fetch students in the given classroom
        students = StudentProfile.objects.filter(classroom=classroom)

        if not students.exists():
            return Response(
                {"error": "No students found for the specified standard and division."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Determine sort key based on admin choice
        sort_key_map = {
            "surname": "last_name",
            "mother_first_name": "mother_full_name",
            "first_name": "first_name"
        }
        sort_key = sort_key_map.get(roll_number_type)

        # Sort students based on selected key
        students = students.annotate(sort_field=F(sort_key)).order_by("sort_field", "last_name")

        # Assign roll numbers sequentially
        roll_numbers_assigned = []
        for index, student in enumerate(students, start=1):
            new_roll_number = f"{index:03d}"
            if student.roll_number != new_roll_number:
                student.roll_number = new_roll_number
                student.save()

            roll_numbers_assigned.append({"student_id": student.id, "roll_number": student.roll_number})

        return Response(
            {"message": "Roll numbers generated successfully!", "roll_numbers": roll_numbers_assigned},
            status=status.HTTP_200_OK
        )
    
# ///////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import StudentProfile
from .serializers import StudentProfileSerializer

class RetrieveAllStudentsView(APIView):
    """API to retrieve all student profiles."""

    def post(self, request):
        try:
            # Fetch all active students
            school_id = request.data.get('school_id')

            students = StudentProfile.objects.filter(school_id=school_id,is_active=True)

            # Serialize the data
            serializer = StudentProfileSerializer(students, many=True,context={'request': request})

            return Response({
                "msg": "Students retrieved successfully.",
                "status": "success",
                "data": serializer.data,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "msg": "An error occurred while retrieving students.",
                "status": "error",
                "error_details": safe_error(e),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# //////////////////////////////////////////////////////////////////////////////

from django.views import View
from django.shortcuts import render, get_object_or_404
from datetime import date
from .models import StudentProfile

# class BonafideCertificateView(View):
#     def get(self, request):
#         student_id = request.GET.get("id")

#         if not student_id:
#             return render(request, "error.html", {"message": "Student ID is required."})

#         schoolDetails = get_object_or_404(schoolDetails, flag=True, is_active=True)
#         student = get_object_or_404(StudentProfile, id=student_id)

#         context = {
#             "student": student,
#             "school":schoolDetails,
#             # "parent_name": student.father_name,
#             # "roll_number": student.roll_no,
#             # "year": student.academic_year,
#             # "course": student.course_name,
#             # "grade": student.grade,
#             "academic_year": "2024-2025",
#             # "institution": "ABC School/College",
#             "date": date.today().strftime("%d-%m-%Y")
#         }

#         return render(request, "bonafied.html", context)


from django.views import View
from django.shortcuts import render, get_object_or_404
from datetime import date
from .models import StudentProfile  # Adjust model import as needed

# class BonafideCertificateView(View):
#     def get(self, request):
#         student_id = request.GET.get("id")

#         if not student_id:
#             return Response({
#                 "msg": "student_id is not found.",
#                 "status": "error"
#             }, status=status.HTTP_400_BAD_REQUEST)
        
#         # Assuming your model is named SchoolDetails (note capitalization)
#         school = get_object_or_404(schoolDetails, flag=True, is_active=True)
#         student = get_object_or_404(StudentProfile, id=student_id)

#         context = {
#             "student": student,
#             "school": school,
#             "academic_year": "2024-2025",
#             "date": date.today().strftime("%d-%m-%Y")
#         }

#         return render(request, "bonafied.html", context)


from django.views import View
from django.shortcuts import render, get_object_or_404
from datetime import date
from rest_framework.response import Response
from rest_framework import status
from .models import StudentProfile  # adjust imports as needed

# class BonafideCertificateView(View):
#     def post(self, request):
#         try:
#             # Extract the student id from POST data
#             student_id = request.POST.get("id")
#             if not student_id:
#                 return Response({
#                     "msg": "student_id is not found.",
#                     "status": "error"
#                 }, status=status.HTTP_400_BAD_REQUEST)
            
#             # Retrieve the active and flagged school details and the student profile
#             school = get_object_or_404(schoolDetails, flag=True, is_active=True)
#             student = get_object_or_404(StudentProfile, id=student_id)
    
#             context = {
#                 "student": student,
#                 "school": school,
#                 "academic_year": "2024-2025",
#                 "date": date.today().strftime("%d-%m-%Y")
#             }
    
#             # Render the bonafied certificate template with the context data
#             return render( "bonafied.html", context)
#         except Exception as e:
#             return Response({
#                 "msg": "Error generating bonafide certificate.",
#                 "error": str(e),
#                 "status": "error"
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.shortcuts import get_object_or_404
from django.conf import settings
import os
from datetime import date, datetime

# Import your models – adjust these imports as needed
# from .models import StudentProfile, SchoolDetails

# Import WeasyPrint HTML and CSS classes
from weasyprint import HTML, CSS

# class BonafideCertificateView(APIView):
#     def post(self, request, *args, **kwargs):
#         # Get the student id from the POST data
#         student_id = request.data.get('id')
#         if not student_id:
#             return Response({
#                 'msg': 'Student ID is required.',
#                 'status': 'error'
#             }, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             # Retrieve the active school details and the student object
#             # school = get_object_or_404(schoolDetails, flag=True, is_active=True)
#             # school = schoolDetails.objects.filter(id=1,flag=True, is_active=True)
#             student = get_object_or_404(StudentProfile, id=student_id)
#             school = schoolDetails.objects.filter(id=student.school_id,flag=True, is_active=True)
#             # Prepare the context data for the bonafide certificate.
#             context = {
#                 "student": student,
#                 "schoolDetails": school,
#                 # You can use student.academic_year if available, else hardcode or compute the academic year.
#                 "academic_year": getattr(student, 'academic_year', "2024-2025"),
#                 "date": date.today().strftime("%d-%m-%Y")
#             }

#             # Render the certificate HTML using your template
#             html_string = render_to_string('bonafied.html', context)

#             # Optionally, load a custom font (change path as needed) and define CSS for styling.
#             # For example, to use a Mangal font stored in static/fonts/mangal.ttf:
#             font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')
#             css_string = f"""
#                 @font-face {{
#                     font-family: 'Mangal';
#                     src: url('file://{font_path}');
#                 }}
#                 body {{
#                     font-family: 'Mangal', sans-serif;
#                     font-size: 12px;
#                 }}
#                 h2 {{
#                     text-align: center;
#                     text-decoration: underline;
#                 }}
#                 .certificate-content {{
#                     margin: 20px;
#                     line-height: 1.5;
#                 }}
#                 .footer {{
#                     margin-top: 40px;
#                     display: flex;
#                     justify-content: space-between;
#                     font-size: 14px;
#                 }}
#             """
#             css = CSS(string=css_string)

#             # Generate PDF using WeasyPrint
#             pdf = HTML(string=html_string).write_pdf(stylesheets=[css])

#             # Return the PDF as an inline response
#             response = HttpResponse(pdf, content_type='application/pdf')
#             response['Content-Disposition'] = f'inline; filename=bonafide_certificate_{student_id}.pdf'
#             return response

#         except Exception as e:
#             return Response({
#                 'msg': 'Error generating bonafide certificate.',
#                 'error': str(e),
#                 'status': 'error'
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



from .models import BonafideEntry  # Import your model at the top
from datetime import date

class BonafideCertificateView(APIView):
    def post(self, request, *args, **kwargs):
        student_id = request.data.get('id')
        reason = request.data.get('reason')  # Add this to capture reason from POST data

        if not student_id:
            return Response({
                'msg': 'Student ID is required.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        if not reason:
            return Response({
                'msg': 'Reason for bonafide certificate is required.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = get_object_or_404(StudentProfile, id=student_id)
            school = get_object_or_404(schoolDetails, id=student.school_id, flag=True, is_active=True)
            trust = Trust.objects.filter(is_active=True).first()  # You can filter based on any other condition if needed
            if not trust:
                return Response({"msg": "No active trust found."}, status=status.HTTP_404_NOT_FOUND)
            debug_log("school",school.school_name)
            academic_year = AcademicYear.objects.filter(is_active=True).first()  # You can filter based on any other condition if needed
            # ✅ Create a BonafideEntry record
            BonafideEntry.objects.create(
                student=student,
                school=school,
                reason=reason,
                date_taken=today_ist()
            )

            # Prepare context for certificate rendering
            context = {
                "student": student,
                "school": school,
                "trust": trust,  
                "academic_year": academic_year,
                "reason":reason,
                # "academic_year": getattr(student, 'academic_year', "2024-2025"),
                "date": today_ist().strftime("%d-%m-%Y")
            }

            html_string = render_to_string('bonafied.html', context)

            # Load font and CSS for PDF rendering
            font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')
            css_string = f"""
                @font-face {{
                    font-family: 'Mangal';
                    src: url('file://{font_path}');
                }}
                body {{
                    font-family: 'Mangal', sans-serif;
                    font-size: 12px;
                }}
                h2 {{
                    text-align: center;
                    text-decoration: underline;
                }}
                .certificate-content {{
                    margin: 20px;
                    line-height: 1.5;
                }}
                .footer {{
                    margin-top: 40px;
                    display: flex;
                    justify-content: space-between;
                    font-size: 14px;
                }}
            """
            css = CSS(string=css_string)

            # Generate and return PDF
            pdf = HTML(string=html_string).write_pdf(stylesheets=[css])
            response = HttpResponse(pdf, content_type='application/pdf')
            response['Content-Disposition'] = f'inline; filename=bonafide_certificate_{student_id}.pdf'
            return response

        except Exception as e:
            return Response({
                'msg': 'Error generating bonafide certificate.',
                'error': safe_error(e),
                'status': 'error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# /////////////////////////////////////////////////////////////////////////


class StudentsByGenderAPIView(APIView):
    """
    POST API to retrieve all students categorized by gender.
    POST body can be empty. It returns Male, Female, and Other students separately.
    """

    def post(self, request):
        try:
            males = StudentProfile.objects.filter(gender='Male')
            females = StudentProfile.objects.filter(gender='Female')
            others = StudentProfile.objects.filter(gender='Other')

            male_serializer = StudentProfileSerializer(males, many=True)
            female_serializer = StudentProfileSerializer(females, many=True)
            other_serializer = StudentProfileSerializer(others, many=True)

            return Response({
                "status": "success",
                "message": "Students categorized by gender retrieved successfully.",
                "data": {
                    "Male": male_serializer.data,
                    "Female": female_serializer.data,
                    "Other": other_serializer.data,
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "error",
                "message": "An error occurred while retrieving students.",
                "error": safe_error(e),
                "data": {}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class StudentByStandardDivisionAPIView(APIView):
    def post(self, request):
        standard = request.data.get("standard")
        division = request.data.get("division")
        school_id = request.data.get("school")
        debug_log("data",request.data)
        if not standard or not division:
            return Response({
                "error": "Both 'standard' and 'division' fields are required."
            }, status=status.HTTP_400_BAD_REQUEST)

        students = students_for_class(school_id, standard, division, request.data.get('academic_year'))

        serializer = StudentProfileSerializer(students, many=True)
        return Response({
                "status": "success",
                "message": "Students categorized by division and standard retrieved successfully.",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
    
    
   


# //////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.template.loader import render_to_string
from django.http import HttpResponse
from weasyprint import HTML, CSS
from django.conf import settings
import os
from datetime import date
from django.shortcuts import get_object_or_404

class TransferCertificateView(APIView):
    def post(self, request, *args, **kwargs):
        student_id = request.data.get('id')
        if not student_id:
            return Response({
                'msg': 'Student ID is required.',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
           
            student = get_object_or_404(StudentProfile, id=student_id)
            school = get_object_or_404(schoolDetails, id=student.school_id)
#    school.contact  school.email
            # print("school",school.contact ,school.email)
            trust = Trust.objects.get(id=school.trust_id,is_active=True)
            if not trust:
                return Response({"msg": "No active trust found."}, status=status.HTTP_404_NOT_FOUND)

            debug_log("trust",trust.id)
            context = {
                "student": student,
                "schoolDetails": school,
                "date": today_ist().strftime("%d-%m-%Y"),
                "trust":trust
            }

            html_string = render_to_string('transfer_certificate.html', context)

            font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')
            css_string = f"""
                @font-face {{
                    font-family: 'Mangal';
                    src: url('file://{font_path}');
                }}
                body {{
                    font-family: 'Mangal', sans-serif;
                    font-size: 12px;
                }}
            """
            css = CSS(string=css_string)

            pdf = HTML(string=html_string).write_pdf(stylesheets=[css])
            response = HttpResponse(pdf, content_type='application/pdf')
            response['Content-Disposition'] = f'inline; filename=transfer_certificate_{student_id}.pdf'
            return response

        except Exception as e:
            return Response({
                'msg': 'Error generating transfer certificate.',
                'error': safe_error(e),
                'status': 'error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




class StudentFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(StudentProfile, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = StudentProfileSerializerU(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)




from student_profile.models import FormerStudentBonafide
# class FormerStudentBonafideCreateView(APIView):
#     def post(self, request, *args, **kwargs):
#         data = request.data

#         # Validation
#         required_fields = ['first_name', 'last_name', 'date_of_birth', 'last_standard', 'academic_year', 'reason', 'register_number']

#         for field in required_fields:
#             if not data.get(field):
#                 return Response({'msg': f'{field} is required.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

#         # Save to DB if needed (optional)
#         former_student = FormerStudentBonafide.objects.create(
#             first_name = data['first_name'],
#             middle_name = data.get('middle_name', ''),
#             last_name = data['last_name'],
#             register_number = data['register_number'],
#             date_of_birth = data['date_of_birth'],
#             last_standard = data['last_standard'],
#             academic_year = data['academic_year'],
#             cast = data.get('cast', ''),
#             reason = data['reason']
#         )
#         school = schoolDetails.objects.filter(flag=True, is_active=True).first()
#         if not school:
#             return Response({"msg": "No active school found."}, status=status.HTTP_404_NOT_FOUND)
        
#         trust = Trust.objects.filter(is_active=True).first()  # You can filter based on any other condition if needed
#         if not trust:
#             return Response({"msg": "No active trust found."}, status=status.HTTP_404_NOT_FOUND)


#         # Context for PDF
#         context = {
#         "former_student": former_student,
#         "school": school,
#         "trust": trust,
#         "date": date.today().strftime("%d-%m-%Y"),   # <-- Date yaha se bhejna zaroori tha
#     }

#         html_string = render_to_string('former_bonafide.html', context)

#         font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')
#         css_string = f"""
#         @font-face {{
#           font-family: 'Mangal';
#           src: url('file://{font_path}');
#         }}
#         body {{
#           font-family: 'Mangal', sans-serif;
#           font-size: 12px;
#         }}
#         """
#         full_html = f"<style>{css_string}</style>{html_string}"

#         result = io.BytesIO()
#         pisa_status = pisa.pisaDocument(src=full_html, dest=result,
#                                         link_callback=lambda uri, rel: uri)

#         if pisa_status.err:
#             return Response({
#                 'msg': 'Error generating PDF.',
#                 'status': 'error',
#                 'error': str(pisa_status.err)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#         pdf = result.getvalue()
#         response = HttpResponse(pdf, content_type='application/pdf')
#         filename = f"former_bonafide_{former_student.id}.pdf"
#         response['Content-Disposition'] = f'inline; filename="{filename}"'
#         return response

from weasyprint import HTML, CSS
from django.http import HttpResponse
from django.template.loader import render_to_string
import os
from datetime import date
from django.conf import settings
from .serializers import BonafiedSerializer,FormerStudentBonafideSerializer
class FormerStudentBonafideCreateView(APIView):
    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school')
        data = request.data


        debug_log("data ",request.data)

        school = schoolDetails.objects.filter(id=school_id,flag=True, is_active=True).first()

        required_fields = ['first_name','school', 'last_name', 'date_of_birth', 'last_standard', 'academic_year','division', 'reason', 'register_number']
        for field in required_fields:
            if not data.get(field):
                return Response({'msg': f'{field} is required.', 'status': 'error'}, status=status.HTTP_400_BAD_REQUEST)

        # Save to DB
        former_student = FormerStudentBonafide.objects.create(
            first_name=data['first_name'],
            school=school,
            middle_name=data.get('middle_name', ''),
            last_name=data['last_name'],
            register_number=data['register_number'],
            date_of_birth=data['date_of_birth'],
            last_standard=data['last_standard'],
            academic_year=data['academic_year'],
            cast=data.get('cast', ''),
            reason=data['reason'],
            division=data['division'],
        )

        school = schoolDetails.objects.filter(flag=True, is_active=True).first()
        if not school:
            return Response({"msg": "No active school found."}, status=status.HTTP_404_NOT_FOUND)

        trust = Trust.objects.filter(id=school.trust_id,is_active=True)
        if not trust:
            return Response({"msg": "No active trust found."}, status=status.HTTP_404_NOT_FOUND)

        # Render context
        context = {
            "former_student": former_student,
            "school": school,
            "trust": trust,
            "date": today_ist().strftime("%d-%m-%Y"),
        }

        html_string = render_to_string('former_bonafide.html', context)

        # Prepare fonts and styles
        font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'mangal.ttf')
        css = CSS(string=f"""
            @font-face {{
                font-family: 'Mangal';
                src: url('file://{font_path}');
            }}
            body {{
                font-family: 'Mangal', sans-serif;
                font-size: 12px;
            }}
        """)

        # Generate PDF
        pdf_file = HTML(string=html_string).write_pdf(stylesheets=[css])

        response = HttpResponse(pdf_file, content_type='application/pdf')
        filename = f"former_bonafide_{former_student.id}.pdf"
        response['Content-Disposition'] = f'inline; filename="{filename}"'
        return response


class FormerStdBonafideFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           
            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(FormerStudentBonafide, filters)
            

            # Serialize the filtered data
            serializer = FormerStudentBonafideSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)



class BonafideEntryFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(BonafideEntry, filters)
            

            # Serialize the filtered data
            serializer = BonafiedSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)




class ExamTimetableFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(FormerStudentBonafide, filters)
            

            # Serialize the filtered data
            serializer = FormerStudentBonafideSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

# ///////////////////////////////////////////////////////


from django.db.models import Case, When, Value, IntegerField
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status
from .models import StudentProfile

class AssignRollNumberView(APIView):
    def post(self, request):
        division = request.data.get('division')
        standard=request.data.get('standard')
        school_id = request.data.get('school_id')

        
        if not standard or not division or not school_id:
            return Response({"error": "division and standard ID are required."}, status=status.HTTP_400_BAD_REQUEST)

        # Gender priority: Female -> Male -> Other
        gender_priority = Case(
            When(gender='Female', then=Value(0)),
            When(gender='Male', then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        )

        # Custom caste priority: SC -> ST -> OBC -> General -> Other
        caste_priority = Case(
            When(caste='SC', then=Value(0)),
            When(caste='ST', then=Value(1)),
            When(caste='OBC', then=Value(2)),
            When(caste='General', then=Value(3)),
            default=Value(4),   # anything else
            output_field=IntegerField()
        )

        # Fetch students of the given classroom, active ones
        students = students_for_class(school_id, standard, division, request.data.get('academic_year')).annotate(
            gender_priority=gender_priority,
            caste_priority=caste_priority
        ).order_by(
            'gender_priority',   # Female → Male
            'caste_priority',    # SC → ST → OBC → General → Others
            'last_name',         # then by last name
            'first_name'         # and then by first name
        )

        assigned_students = []
        roll_number_counter = 1
        # students = StudentProfile.objects.filter(
        #     standard=standard,
        #     division=division,
        #     school_id=school_id,
        #     is_active=True
        # )
        for student in students:
            debug_log("students",student.first_name)
            # Roll number format with leading zeros (e.g., 001, 002, etc.)
            roll_number = str(roll_number_counter).zfill(3)
            student.roll_number = roll_number
            student.save()

            assigned_students.append({
                "student_id": student.id,
                "student_name": f"{student.first_name} {student.last_name}",
                "roll_number": roll_number
            })

            roll_number_counter += 1

        return Response({
            "message": "Roll numbers assigned successfully.",
            "students": assigned_students
        }, status=status.HTTP_200_OK)





# ////////////////////////////////////////////////////////


from django.http import JsonResponse
from django.db.models import Case, When, Value, IntegerField
from .models import StudentProfile

def assign_roll_numbers(request):
    division = request.data.get('division')
    standard=request.data.get('standard')
    school_id = request.data.get('school_id')

    if not standard or not division or not school_id:
            return Response({"error": "division and standard ID are required."}, status=status.HTTP_400_BAD_REQUEST)


    # Gender priority: Female -> Male -> Other
    gender_priority = Case(
        When(gender='Female', then=Value(0)),
        When(gender='Male', then=Value(1)),
        default=Value(2),
        output_field=IntegerField(),
    )

    # Caste priority: SC -> ST -> OBC -> General -> Other
    caste_priority = Case(
        When(caste='SC', then=Value(0)),
        When(caste='ST', then=Value(1)),
        When(caste='OBC', then=Value(2)),
        When(caste='General', then=Value(3)),
        default=Value(4),
        output_field=IntegerField()
    )

    students = students_for_class(school_id, standard, division, request.data.get('academic_year')).annotate(
        gender_priority=gender_priority,
        caste_priority=caste_priority
    ).order_by(
        'gender_priority',
        'caste_priority',
        'last_name',
        'first_name'
    )

    assigned_students = []
    roll_number_counter = 1

    for student in students:
        roll_number = str(roll_number_counter).zfill(3)
        student.roll_number = roll_number
        student.save()

        assigned_students.append({
            "student_id": student.id,
            "student_name": f"{student.first_name} {student.last_name}",
            "roll_number": roll_number
        })

        roll_number_counter += 1

    return JsonResponse({
        "message": "Roll numbers assigned successfully.",
        "students": assigned_students
    }, status=200)





from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
# from .models import teacherProfile
# from .serializers import TeacherProfileSerializer

class GetAllSchoolDataView(APIView):
    def post(self, request):
        school_id = request.data.get('school_id')
        if not school_id:
            return Response({
                "success": False,
                "message": "school_id is required"
            }, status=status.HTTP_400_BAD_REQUEST)

        teachers = teacherProfile.objects.filter(school_id=school_id,is_active=True)
        total_teachers=len(teachers)
        staff_serializer = TeacherProfileSerializer(teachers, many=True)
        student = StudentProfile.objects.filter(school_id=school_id,is_active=True)
        total_student=len(student)
        student_serializer = StudentProfileSerializer(student, many=True)

        boys = StudentProfile.objects.filter(school_id=school_id,is_active=True,gender='Male')
        total_Malestudent=len(boys)

        girls = StudentProfile.objects.filter(school_id=school_id,is_active=True,gender='Female')
        total_girlsstudent=len(girls)
       
        return Response({
            "success": True,
            # "teachers": staff_serializer.data,
            # "students": student_serializer.data,
            "total_staff":total_teachers,
            "total_student":total_student,
            "total_boysstudent":total_Malestudent,
            "total_girlsstudent":total_girlsstudent
        }, status=status.HTTP_200_OK)



# ////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from .models import FoodLog, schoolDetails
from .serializers import FoodLogSerializer


# class FoodLogCreateView(APIView):
#     def post(self, request):
#         school_id = request.data.get('school')
#         student_ids = request.data.get('students', [])

#         # Validate school
#         school = get_object_or_404(schoolDetails, id=school_id)

#         # Optional: validate students if needed
#         if not isinstance(student_ids, list):
#             return Response({"error": "students must be a list of IDs."}, status=status.HTTP_400_BAD_REQUEST)

#         serializer = FoodLogSerializer(data=request.data)
#         if serializer.is_valid():
#             food_log = serializer.save()
#             # Set many-to-many relation explicitly
#             food_log.students.set(student_ids)
#             return Response(FoodLogSerializer(food_log).data, status=status.HTTP_201_CREATED)

#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



class FoodLogCreateView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        student_ids = request.data.get('students', [])

        # Validate school
        school = get_object_or_404(schoolDetails, id=school_id)

        if not isinstance(student_ids, list):
            return Response({"error": "students must be a list of IDs."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = FoodLogSerializer(data=request.data)
        if serializer.is_valid():
            food_log = serializer.save()
            food_log.students.set(student_ids)

            # --- Send Push Notifications ---
            student_ids = [s['id'] if isinstance(s, dict) else s for s in student_ids]
            devices = FCMDevice.objects.filter(student_user_id__in=student_ids)
            device_map = {device.student_user_id: device.token for device in devices}
            # device_map = {device.student_user_id: device.token for device in devices}


            for s_id in student_ids:
                token = device_map.get(s_id)
                if token:
                    send_push_notification(
                        token,
                        title = "नमस्कार पालकांनो ",
                        body = f"{food_log.date}: आपल्या मुलाने आज पोषण आहार घेतला आहे"

                    )
                else:
                    debug_log(f"No FCM token found for student ID {s_id}")

            return Response(FoodLogSerializer(food_log).data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



# /////////////////////////////////////////////////////////////////////////////////////////


class FoodLogUpdateView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        foodlog_id = request.data.get('id')
        student_ids = request.data.get('students', [])

        school = get_object_or_404(schoolDetails, id=school_id)
        food_log = get_object_or_404(FoodLog, id=foodlog_id, school=school)

        serializer = FoodLogSerializer(food_log, data=request.data, partial=True)
        if serializer.is_valid():
            updated_food_log = serializer.save()
            if isinstance(student_ids, list):
                updated_food_log.students.set(student_ids)

            student_ids = [s['id'] if isinstance(s, dict) else s for s in student_ids]
            devices = FCMDevice.objects.filter(student_user_id__in=student_ids)
            device_map = {device.student_user_id: device.token for device in devices}
            # device_map = {device.student_user_id: device.token for device in devices}


            for s_id in student_ids:
                token = device_map.get(s_id)
                if token:
                    send_push_notification(
                        token,
                        title = "नमस्कार पालकांनो ",
                        body = f"{food_log.date}: आपल्या मुलाने/मुलीने आज पोषण आहार घेतला आहे"

                    )
                else:
                    debug_log(f"No FCM token found for student ID {s_id}")

    
            return Response(FoodLogSerializer(updated_food_log).data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class FoodLogRetrieveOneView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        foodlog_id = request.data.get('id')

        school = get_object_or_404(schoolDetails, id=school_id)
        food_log = get_object_or_404(FoodLog, id=foodlog_id, school=school)

        serializer = FoodLogSerializer(food_log)
        return Response(serializer.data)


class FoodLogRetrieveAllView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        school = get_object_or_404(schoolDetails, id=school_id)

        logs = FoodLog.objects.filter(school=school)
        serializer = FoodLogSerializer(logs, many=True)
        return Response(serializer.data)


# =====================================================================================
# Batch 4: student promotion + class history
# =====================================================================================
from django.db import transaction
from django.utils import timezone as dj_timezone

from accounts.utils import is_admin
from school_attendance.academic_year import normalize_year, same_year
from .models import StudentEnrollment
from .serializers import StudentEnrollmentSerializer
from .promotion_service import record_legacy_decision  # batch 8

ROLL_SORT_KEYS = {  # same choices as GenerateRollNumberView
    "surname": "last_name",
    "first_name": "first_name",
    "student_first_name": "first_name",
    "mother_first_name": "mother_full_name",
}


def record_enrollment(student, classroom, status_value, user=None, academic_year=None, remarks=""):
    """Create/update the student's class-history row for one academic year."""
    year = academic_year or (classroom.academic_year if classroom else "") or student.academic_year or ""
    year = normalize_year(year)  # batch 6: the stored format
    if not year:
        return None
    enrollment, _ = StudentEnrollment.objects.update_or_create(
        student=student, academic_year=year,
        defaults={
            "school_id": student.school_id,
            "classroom": classroom,
            "standard": classroom.standard if classroom else student.standard,
            "division": classroom.division if classroom else student.division,
            "roll_number": student.roll_number or "",
            "status": status_value,
            "remarks": remarks or "",
            "changed_by": user if (user is not None and user.is_authenticated) else None,
        },
    )
    return enrollment


def renumber_classroom(classroom, roll_number_type="surname"):
    """Roll numbers 001, 002, ... sorted by the chosen name (same rule as generate-roll-number/)."""
    sort_key = ROLL_SORT_KEYS.get(roll_number_type or "surname", "last_name")
    students = StudentProfile.objects.filter(classroom=classroom, is_active=True).order_by(
        sort_key, "last_name", "first_name", "id")
    for index, student in enumerate(students, start=1):
        number = f"{index:03d}"
        if student.roll_number != number:
            student.roll_number = number
            student.save(update_fields=["roll_number"])
        StudentEnrollment.objects.filter(student=student, classroom=classroom).update(roll_number=number)


def _int_list(value):
    if value in (None, ""):
        return []
    if not isinstance(value, (list, tuple)):
        value = str(value).split(",")
    return [int(v) for v in value if str(v).strip().isdigit()]


class PromoteStudentsView(APIView):
    """
    POST student_prof/promote/   (admin, super admin, or the CLASS TEACHER of from_classroom)

        {
          "from_classroom": 12,          # this year's class, e.g. 5 A 2025-2026
          "to_classroom": 30,            # next year's class, e.g. 6 A 2026-2027
          "detained": [5, 9],            # optional: repeat the same standard next year
          "detained_to_classroom": 31,   # optional: default = same standard + division in to_classroom's year
          "left": [7],                   # optional: left the school -> inactive, login turned off
          "roll_number_type": "surname", # surname | first_name | mother_first_name
          "remarks": "Annual promotion"
        }

    Every other active student of from_classroom is PROMOTED. Student id, register
    number, login, documents and all old attendance / marks / fees stay as they are;
    each student gets a class-history row per year (StudentEnrollment).
    Fee records for the new year are NOT created (the admin decides).
    """

    def post(self, request):
        data = request.data
        from_id, to_id = data.get("from_classroom"), data.get("to_classroom")
        if not from_id or not to_id:
            return Response({"status": "error", "msg": "from_classroom and to_classroom are required."},
                            status=status.HTTP_400_BAD_REQUEST)
        # all_objects: look the classes up unscoped so another school's class gets a clear 403 below
        from_class = Classroom.all_objects.filter(id=from_id).first()
        to_class = Classroom.all_objects.filter(id=to_id).first()
        if from_class is None or to_class is None:
            return Response({"status": "error", "msg": "Classroom not found."}, status=status.HTTP_404_NOT_FOUND)

        # ---- who may promote
        user = request.user
        if user.role != "SUPERADMIN" and from_class.school_id != user.school_id:
            return Response({"status": "error", "msg": "You can only promote students of your own school."},
                            status=status.HTTP_403_FORBIDDEN)
        if not is_admin(request):
            own = getattr(user.profile, "pk", None)
            if user.role != "TEACHER" or from_class.class_teacher_id != own:
                return Response({"status": "error", "msg": "Only an admin or the class teacher can promote this class."},
                                status=status.HTTP_403_FORBIDDEN)

        # ---- checks
        if to_class.school_id != from_class.school_id:
            return Response({"status": "error", "msg": "Both classrooms must belong to the same school."},
                            status=status.HTTP_400_BAD_REQUEST)
        if same_year(from_class.academic_year, to_class.academic_year):
            return Response({"status": "error", "msg": "to_classroom must be in the next academic year."},
                            status=status.HTTP_400_BAD_REQUEST)

        students = list(StudentProfile.objects.filter(classroom=from_class, is_active=True))
        class_ids = {s.id for s in students}
        detained, left = set(_int_list(data.get("detained"))), set(_int_list(data.get("left")))
        unknown = sorted((detained | left) - class_ids)
        if unknown:
            return Response({"status": "error", "msg": "These students are not active in from_classroom.",
                             "data": {"student_ids": unknown}}, status=status.HTTP_400_BAD_REQUEST)
        if detained & left:
            return Response({"status": "error", "msg": "A student cannot be both detained and left.",
                             "data": {"student_ids": sorted(detained & left)}}, status=status.HTTP_400_BAD_REQUEST)

        detained_class = None
        if detained:
            if data.get("detained_to_classroom"):
                detained_class = Classroom.objects.filter(id=data.get("detained_to_classroom"),
                                                          school_id=from_class.school_id).first()
            else:
                detained_class = find_classroom(from_class.school_id, from_class.standard, from_class.division,
                                                to_class.academic_year)
            if detained_class is None or detained_class.standard != from_class.standard \
                    or same_year(detained_class.academic_year, from_class.academic_year):
                return Response({"status": "error",
                                 "msg": (f"Create classroom {from_class.standard} {from_class.division} for "
                                         f"{to_class.academic_year} (or pass detained_to_classroom) for detained students.")},
                                status=status.HTTP_400_BAD_REQUEST)

        roll_type = data.get("roll_number_type") or "surname"
        if roll_type not in ROLL_SORT_KEYS:
            return Response({"status": "error", "msg": "roll_number_type must be surname, first_name or mother_first_name."},
                            status=status.HTTP_400_BAD_REQUEST)
        remarks = data.get("remarks") or ""

        # ---- promote
        result = {"promoted": [], "detained": [], "left": []}
        with transaction.atomic():
            for student in students:
                if student.id in left:
                    source = record_enrollment(student, from_class, StudentEnrollment.Status.LEFT, user, remarks=remarks)
                    student.is_active = False            # also turns the login off (accounts signal)
                    student.school_left_date = student.school_left_date or dj_timezone.localdate()
                    student.reason_left_school = student.reason_left_school or remarks
                    student.save()
                    record_legacy_decision(student, source, None, from_class, None, "LEAVE", user, remarks)  # batch 8
                    result["left"].append(student.id)
                    continue

                target = detained_class if student.id in detained else to_class
                old_status = StudentEnrollment.Status.DETAINED if student.id in detained else StudentEnrollment.Status.PROMOTED
                source = record_enrollment(student, from_class, old_status, user, remarks=remarks)
                student.classroom = target
                student.standard = target.standard
                student.division = target.division
                student.academic_year = target.academic_year
                student.save()
                new_row = record_enrollment(student, target, StudentEnrollment.Status.STUDYING, user)
                if source is not None and new_row is not None and new_row.previous_enrollment_id is None:
                    new_row.previous_enrollment = source  # batch 8: link the two years
                    new_row.save(update_fields=["previous_enrollment"])
                record_legacy_decision(student, source, new_row, from_class, target,  # batch 8
                                       "REPEAT" if student.id in detained else "PROMOTE", user, remarks)
                result["detained" if student.id in detained else "promoted"].append(student.id)

            renumber_classroom(to_class, roll_type)
            if detained_class is not None and detained_class.id != to_class.id:
                renumber_classroom(detained_class, roll_type)

        return Response({
            "status": "success",
            "msg": (f"{len(result['promoted'])} promoted, {len(result['detained'])} detained, "
                    f"{len(result['left'])} left."),
            "data": {**result, "to_classroom": to_class.id,
                     "detained_classroom": detained_class.id if detained_class else None},
        }, status=status.HTTP_200_OK)


class StudentEnrollmentHistoryView(APIView):
    """POST student_prof/enrollment_history/ {"student_id": 5} -> class history, newest year first."""

    def post(self, request):
        student_id = request.data.get("student_id")
        if not student_id:
            return Response({"status": "error", "msg": "student_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        student = StudentProfile.objects.filter(id=student_id).first()
        if student is None:
            return Response({"status": "error", "msg": "Student not found."}, status=status.HTTP_404_NOT_FOUND)
        rows = StudentEnrollment.objects.filter(student=student).select_related("classroom")
        return Response({"status": "success", "msg": "Class history retrieved.",
                         "data": StudentEnrollmentSerializer(rows, many=True).data}, status=status.HTTP_200_OK)



# ///////////////////////////////////////////////////////////////////////////
# Batch 8: yearly enrollment + promotion workflow
# (the batch 4 promote/ and enrollment_history/ APIs above keep working as before)

from marksheet.services import current_year_of, get_year, resolve_school_id  # noqa: E402
from school_attendance.api import (ServiceAPIView, ServiceError, field_error, paginate,  # noqa: E402
                                   request_params, success, validated)
from school_classroom.services import get_classroom  # noqa: E402

from . import enrollment_service, promotion_service  # noqa: E402
from .models import StudentPromotionHistory  # noqa: E402
from .serializers import (EligibleStudentsSerializer, EnrollmentBulkCreateSerializer,  # noqa: E402
                          EnrollmentCreateSerializer, EnrollmentListSerializer, EnrollmentOutputSerializer,
                          EnrollmentUpdateSerializer, PromotionBulkSerializer, PromotionClassroomSerializer,
                          PromotionCreateSerializer, PromotionHistoryOutputSerializer, StudentYearSerializer,
                          TransferDivisionSerializer)


def _enrollment_data(enrollment):
    return EnrollmentOutputSerializer(enrollment).data


class EnrollmentCreateView(ServiceAPIView):
    """
    POST student_prof/enrollment/create/
        {"student_id": 5, "academic_year_id": 2, "classroom_id": 8, "roll_number": "12",
         "enrollment_date": "2026-06-01", "remarks": ""}
    One enrollment per student per year (409); roll number unique in the classroom (409);
    roll number left empty -> next free number. Closed year -> 409.
    """

    def handle(self, request):
        data = validated(EnrollmentCreateSerializer, request.data)
        year = get_year(request, data['academic_year_id'])
        student = enrollment_service.get_student(request, data['student_id'])
        room = get_classroom(request, data['classroom_id'])
        enrollment = enrollment_service.create_enrollment(student, year, room, data, request.user)
        return success('Enrollment created successfully.', _enrollment_data(enrollment), status.HTTP_201_CREATED)


class EnrollmentRetrieveView(ServiceAPIView):
    """POST student_prof/enrollment/retrieve/ {"id": 10}"""

    def handle(self, request):
        enrollment = enrollment_service.get_enrollment(request, request_params(request).get('id'))
        return success('Enrollment retrieved successfully.', _enrollment_data(enrollment))


class EnrollmentUpdateView(ServiceAPIView):
    """
    POST student_prof/enrollment/update/ {"id": 10, "roll_number": "7", "enrollment_date": ..., "remarks": ...}
    Class changes use transfer-division; statuses change only through the promotion workflow.
    """

    def handle(self, request):
        data = validated(EnrollmentUpdateSerializer, request.data)
        enrollment = enrollment_service.get_enrollment(request, data['id'])
        enrollment = enrollment_service.update_enrollment(enrollment, data, request.user)
        return success('Enrollment updated successfully.', _enrollment_data(enrollment))


class EnrollmentListView(ServiceAPIView):
    """
    POST student_prof/enrollment/list/
        filters: school_id (super admin), academic_year_id, student_id, classroom_id, standard,
        division, enrollment_status, search, page, page_size
    TEACHER: assigned classrooms only.
    """

    def handle(self, request):
        params = request_params(request)
        validated(EnrollmentListSerializer, params)
        school_id = resolve_school_id(request, params, required=False)
        queryset = enrollment_service.filtered_enrollments(request, params, school_id)
        items, meta = paginate(queryset, params)
        return success('Enrollments retrieved successfully.',
                       {'results': EnrollmentOutputSerializer(items, many=True).data, 'pagination': meta})


class EnrollmentHistoryView(ServiceAPIView):
    """
    POST student_prof/enrollment/history/ {"student_id": 5}
    Every year of the student (oldest first) and the year-end decisions. Students: own only.
    """

    def handle(self, request):
        data = validated(StudentYearSerializer, request.data)
        student = enrollment_service.get_student(request, data['student_id'])
        rows = list(StudentEnrollment.all_objects.filter(student_id=student.pk)
                    .select_related('student', 'classroom', 'academic_year_ref'))
        rows.sort(key=lambda r: (r.academic_year_ref.year_range if r.academic_year_ref_id else r.academic_year))
        promotions = (StudentPromotionHistory.all_objects.filter(student_id=student.pk)
                      .select_related('student', 'from_academic_year', 'to_academic_year', 'from_classroom',
                                      'to_classroom').order_by('created_at', 'id'))
        return success('Enrollment history retrieved successfully.', {
            'student': student.pk,
            'student_name': ' '.join(p for p in (student.first_name, student.last_name) if p).strip(),
            'student_active': student.is_active,
            'enrollments': EnrollmentOutputSerializer(rows, many=True).data,
            'promotions': PromotionHistoryOutputSerializer(promotions, many=True).data,
        })


class EnrollmentCurrentView(ServiceAPIView):
    """
    POST student_prof/enrollment/current/ {"student_id": 5, "academic_year_id": 2?}
    The student's enrollment in the given year, else the school's current year (data null if none).
    """

    def handle(self, request):
        data = validated(StudentYearSerializer, request.data)
        student = enrollment_service.get_student(request, data['student_id'])
        year = (get_year(request, data['academic_year_id']) if data.get('academic_year_id')
                else current_year_of(student.school_id))
        if year is None:
            return success('The school has no current academic year.', None)
        enrollment = enrollment_service.enrollment_for_year(student, year)
        return success('Current enrollment.' if enrollment else f'No enrollment in {year.year_range}.',
                       _enrollment_data(enrollment) if enrollment else None)


class EnrollmentBulkCreateView(ServiceAPIView):
    """
    POST student_prof/enrollment/bulk-create/
        {"academic_year_id": 2, "classroom_id": 8, "student_ids": [5, 6, 7], "enrollment_date": "2026-06-01"}
    All or nothing: any problem -> 400 with each student's errors and nothing saved.
    Students already enrolled in this year with this classroom are reported, not duplicated.
    """

    def handle(self, request):
        data = validated(EnrollmentBulkCreateSerializer, request.data)
        year = get_year(request, data['academic_year_id'])
        room = get_classroom(request, data['classroom_id'])
        created, already, errors = [], [], {}
        with transaction.atomic():
            for student_id in data['student_ids']:
                try:
                    student = enrollment_service.get_student(request, student_id)
                    existing = enrollment_service.enrollment_for_year(student, year)
                    if existing is not None and existing.classroom_id == room.pk:
                        already.append(student.pk)
                        continue
                    with transaction.atomic():
                        enrollment = enrollment_service.create_enrollment(
                            student, year, room, {'enrollment_date': data.get('enrollment_date'),
                                                  'remarks': data.get('remarks', '')}, request.user)
                    created.append(enrollment)
                except ServiceError as exc:
                    errors[str(student_id)] = exc.errors or {'student_id': [exc.msg]}
            if errors:
                transaction.set_rollback(True)
        if errors:
            raise ServiceError('Validation failed.', errors=errors,
                               data={'valid': len(created) + len(already), 'invalid': len(errors)})
        return success(f'{len(created)} enrollment(s) created, {len(already)} already enrolled.', {
            'created': EnrollmentOutputSerializer(created, many=True).data, 'already_enrolled': already},
            status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class EnrollmentTransferDivisionView(ServiceAPIView):
    """
    POST student_prof/enrollment/transfer-division/
        {"enrollment_id": 10, "to_classroom_id": 9, "roll_number": "", "remarks": "Parent request"}
    Same standard, same academic year; marks and attendance already recorded stay where they are.
    """

    def handle(self, request):
        data = validated(TransferDivisionSerializer, request.data)
        if data.get('enrollment_id'):
            enrollment = enrollment_service.get_enrollment(request, data['enrollment_id'], field='enrollment_id')
        else:
            student = enrollment_service.get_student(request, data['student_id'])
            year = get_year(request, data['academic_year_id'])
            enrollment = enrollment_service.enrollment_for_year(student, year)
            if enrollment is None:
                raise field_error('student_id', f'The student is not enrolled in {year.year_range}.')
        room = get_classroom(request, data['to_classroom_id'], field='to_classroom_id')
        enrollment, old_room = enrollment_service.transfer_division(enrollment, room, data, request.user)
        return success('Division changed successfully.', {
            **_enrollment_data(enrollment), 'from_classroom_id': old_room.id if old_room else None})


# ---- promotion ------------------------------------------------------------
def _target_classroom(request, value, field='to_classroom_id'):
    return get_classroom(request, value, field=field) if value else None


def _plans_from_bulk(request, data, from_year):
    to_year = get_year(request, data['to_academic_year_id'], field='to_academic_year_id') \
        if data.get('to_academic_year_id') else None
    default_room = _target_classroom(request, data.get('to_classroom_id'))
    ids = [item['student_id'] for item in data['students']]
    cache = promotion_service.preload_results(from_year, ids)
    rooms = {}
    plans = []
    for item in data['students']:
        ptype = item.get('promotion_type') or data.get('promotion_type')
        room = default_room
        if item.get('to_classroom_id'):
            if item['to_classroom_id'] not in rooms:
                rooms[item['to_classroom_id']] = _target_classroom(request, item['to_classroom_id'])
            room = rooms[item['to_classroom_id']]
        needs_target = ptype in promotion_service.NEEDS_TARGET
        plans.append(promotion_service.plan_one(from_year, {
            'student_id': item['student_id'], 'promotion_type': ptype,
            'to_academic_year': to_year if needs_target else None, 'to_classroom': room if needs_target else None,
            'from_classroom_id': item.get('from_classroom_id'),
            'decision_basis': item.get('decision_basis') or data.get('decision_basis'),
            'remarks': item.get('remarks') or data.get('remarks', ''),
        }, cache))
    return plans


def _plans_from_classroom(request, data):
    from marksheet.services import year_of_classroom
    from_room = get_classroom(request, data['from_classroom_id'], field='from_classroom_id')
    from_year = year_of_classroom(from_room, 'from_classroom_id')
    to_room = _target_classroom(request, data.get('to_classroom_id'))
    to_year = None
    if data.get('to_academic_year_id'):
        to_year = get_year(request, data['to_academic_year_id'], field='to_academic_year_id')
    elif to_room is not None:
        to_year = year_of_classroom(to_room, 'to_classroom_id')
    repeat_room = _target_classroom(request, data.get('repeat_to_classroom_id'), 'repeat_to_classroom_id')
    if data.get('repeat_student_ids') and repeat_room is None:
        if to_year is None:
            raise field_error('repeat_to_classroom_id', 'repeat_to_classroom_id is required.')
        repeat_room = find_classroom(from_room.school_id, from_room.standard, from_room.division,
                                     to_year.year_range)
        if repeat_room is None:
            raise field_error('repeat_to_classroom_id',
                              f'Create classroom {from_room.standard} {from_room.division} for {to_year.year_range} '
                              f'or send repeat_to_classroom_id.')
    groups = {'REPEAT': set(data.get('repeat_student_ids') or []),
              'TRANSFER': set(data.get('transfer_student_ids') or []),
              'LEAVE': set(data.get('leave_student_ids') or []),
              'COMPLETE': set(data.get('complete_student_ids') or [])}
    rows = promotion_service.eligible_students(from_year, classroom_id=from_room.pk)
    class_ids = {row['student_id'] for row in rows}
    # Already decided in an earlier (identical) request: reported, not refused (idempotent)
    decided = set(StudentPromotionHistory.all_objects.filter(from_academic_year=from_year,
                                                             from_classroom=from_room)
                  .values_list('student_id', flat=True))
    unknown = sorted(set().union(*groups.values()) - class_ids - decided)
    if unknown:
        raise ServiceError('Validation failed.', errors={
            'students': [f'Student(s) {unknown} are not waiting for a decision in this classroom.']})
    cache = promotion_service.preload_results(from_year, sorted(class_ids))
    plans = []
    for student_id in sorted(decided):
        ptype = next((t for t, ids in groups.items() if student_id in ids),
                     'COMPLETE' if data.get('complete_all') else 'PROMOTE')
        room = repeat_room if ptype == 'REPEAT' else (to_room if ptype == 'PROMOTE' else None)
        plans.append(promotion_service.plan_one(from_year, {
            'student_id': student_id, 'promotion_type': ptype,
            'to_academic_year': to_year if ptype in promotion_service.NEEDS_TARGET else None,
            'to_classroom': room, 'from_classroom_id': None,
            'decision_basis': data.get('decision_basis'), 'remarks': data.get('remarks', ''),
        }, cache))
    for student_id in sorted(class_ids):
        ptype = next((t for t, ids in groups.items() if student_id in ids),
                     'COMPLETE' if data.get('complete_all') else 'PROMOTE')
        room = repeat_room if ptype == 'REPEAT' else (to_room if ptype == 'PROMOTE' else None)
        plans.append(promotion_service.plan_one(from_year, {
            'student_id': student_id, 'promotion_type': ptype,
            'to_academic_year': to_year if ptype in promotion_service.NEEDS_TARGET else None,
            'to_classroom': room, 'from_classroom_id': from_room.pk,
            'decision_basis': data.get('decision_basis'), 'remarks': data.get('remarks', ''),
        }, cache))
    return from_year, plans


def _report(plans, report=None):
    valid = [p for p in plans if not p.errors]
    data = {
        'total': len(plans), 'valid': len(valid), 'invalid': len(plans) - len(valid),
        'by_type': {t: sum(1 for p in valid if p.promotion_type == t and p.existing is None)
                    for t in promotion_service.PromotionType.values},
        'already_processed': [p.student_id for p in plans if p.existing is not None],
        'students': [p.as_dict() for p in plans],
    }
    if report is not None:
        data['result'] = report
    return data


class PromotionEligibleStudentsView(ServiceAPIView):
    """
    POST student_prof/promotion/eligible-students/
        {"from_academic_year_id": 1, "from_classroom_id": 5?, "standard"?, "division"?, "search"?, "page"?, "page_size"?}
    Students still waiting for a year-end decision, with their results status.
    """

    def handle(self, request):
        params = request_params(request)
        data = validated(EligibleStudentsSerializer, params)
        from_year = get_year(request, data['from_academic_year_id'], field='from_academic_year_id')
        rows = promotion_service.eligible_students(from_year, data.get('from_classroom_id'), data.get('standard'),
                                                   data.get('division'), (data.get('search') or '').strip())
        page = max(data.get('page') or 1, 1)
        size = data.get('page_size') or 50
        items = rows[(page - 1) * size: page * size]
        by_room = {}
        for row in items:
            by_room.setdefault(row['classroom_id'], []).append(row['student_id'])
        for room_id, ids in by_room.items():
            room = Classroom.all_objects.filter(pk=room_id).first()
            results = promotion_service.results_for(ids, room, from_year)
            for row in items:
                if row['classroom_id'] == room_id:
                    row['results'] = results[row['student_id']]
        return success('Eligible students retrieved successfully.', {
            'from_academic_year_id': from_year.id, 'year_range': from_year.year_range, 'results': items,
            'pagination': {'count': len(rows), 'page': page, 'page_size': size,
                           'total_pages': (len(rows) + size - 1) // size}})


class PromotionPreviewView(ServiceAPIView):
    """
    POST student_prof/promotion/preview/  (dry run, nothing is saved)
    Body: the same as promotion/create/ (one student), promotion/bulk/ ("students": [...])
    or promotion/classroom/ ("from_classroom_id": ...). Returns each student's planned
    decision and every validation problem.
    """

    def handle(self, request):
        body = request.data
        if 'students' in body:
            data = validated(PromotionBulkSerializer, body)
            from_year = get_year(request, data['from_academic_year_id'], field='from_academic_year_id')
            plans = _plans_from_bulk(request, data, from_year)
        elif 'student_id' in body:
            data = validated(PromotionCreateSerializer, body)
            from_year = get_year(request, data['from_academic_year_id'], field='from_academic_year_id')
            plans = _plans_from_bulk(request, {**data, 'students': [data]}, from_year)
        else:
            data = validated(PromotionClassroomSerializer, body)
            from_year, plans = _plans_from_classroom(request, data)
        return success('Promotion preview (nothing was saved).',
                       {'from_academic_year_id': from_year.id, **_report(plans)})


class PromotionCreateView(ServiceAPIView):
    """
    POST student_prof/promotion/create/
        {"student_id": 1, "from_academic_year_id": 1, "to_academic_year_id": 2, "from_classroom_id": 5,
         "to_classroom_id": 8, "promotion_type": "PROMOTE", "decision_basis": "RESULTS_VERIFIED",
         "remarks": "..."}
    Repeating the same request returns the recorded decision (200, already processed).
    """

    def handle(self, request):
        data = validated(PromotionCreateSerializer, request.data)
        from_year = get_year(request, data['from_academic_year_id'], field='from_academic_year_id')
        plan = _plans_from_bulk(request, {**data, 'students': [data]}, from_year)[0]
        if plan.errors:
            code = status.HTTP_409_CONFLICT if any(
                'already' in msg for msgs in plan.errors.values() for msg in msgs) else status.HTTP_400_BAD_REQUEST
            raise ServiceError('Validation failed.' if code == 400 else 'The student already has a year-end decision.',
                               status_code=code, errors=plan.errors)
        history, created = promotion_service.execute(plan, from_year, request.user, data.get('promotion_date'))
        history = StudentPromotionHistory.all_objects.select_related(
            'student', 'from_academic_year', 'to_academic_year', 'from_classroom', 'to_classroom').get(pk=history.pk)
        return success('Year-end decision recorded.' if created else 'This decision was already recorded.',
                       {'already_processed': not created,
                        'promotion': PromotionHistoryOutputSerializer(history).data},
                       status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class PromotionBulkView(ServiceAPIView):
    """
    POST student_prof/promotion/bulk/
        {"from_academic_year_id": 1, "to_academic_year_id": 2, "promotion_type": "PROMOTE",
         "to_classroom_id": 8, "decision_basis": "AUTHORIZED_DECISION", "remarks": "Annual result meeting 2027-04-10",
         "roll_number_type": "surname",
         "students": [{"student_id": 1}, {"student_id": 2, "promotion_type": "REPEAT", "to_classroom_id": 5}]}
    All or nothing: any invalid student -> 400 with every student's problems, nothing saved.
    """

    def handle(self, request):
        data = validated(PromotionBulkSerializer, request.data)
        from_year = get_year(request, data['from_academic_year_id'], field='from_academic_year_id')
        plans = _plans_from_bulk(request, data, from_year)
        report, _ = promotion_service.execute_all(plans, from_year, request.user, data.get('roll_number_type'))
        return success('Year-end decisions recorded.', {'from_academic_year_id': from_year.id,
                                                        **_report(plans, report)})


class PromotionClassroomView(ServiceAPIView):
    """
    POST student_prof/promotion/classroom/
        {"from_classroom_id": 5, "to_classroom_id": 8, "repeat_student_ids": [3],
         "repeat_to_classroom_id": 9, "leave_student_ids": [4], "transfer_student_ids": [],
         "decision_basis": "RESULTS_VERIFIED", "remarks": "...", "roll_number_type": "surname"}
    Every other student waiting for a decision in from_classroom is PROMOTED
    ("complete_all": true -> everyone COMPLETES, for the final standard). All or nothing.
    """

    def handle(self, request):
        data = validated(PromotionClassroomSerializer, request.data)
        from_year, plans = _plans_from_classroom(request, data)
        if not plans:
            return success('No student of this classroom is waiting for a year-end decision.',
                           {'from_academic_year_id': from_year.id, **_report(plans)})
        report, _ = promotion_service.execute_all(plans, from_year, request.user, data.get('roll_number_type'))
        return success('Year-end decisions recorded for the classroom.',
                       {'from_academic_year_id': from_year.id, **_report(plans, report)})


class PromotionHistoryView(ServiceAPIView):
    """
    POST student_prof/promotion/history/
        filters: school_id (super admin), student_id, from_academic_year_id, to_academic_year_id,
        from_classroom_id, to_classroom_id, promotion_type, page, page_size. Students: own only.
    """

    def handle(self, request):
        params = request_params(request)
        if enrollment_service.own_student_id(request) is not None:
            params['student_id'] = enrollment_service.own_student_id(request)
        school_id = resolve_school_id(request, params, required=False)
        queryset = promotion_service.history_queryset(params, school_id)
        items, meta = paginate(queryset, params)
        return success('Promotion history retrieved successfully.',
                       {'results': PromotionHistoryOutputSerializer(items, many=True).data, 'pagination': meta})


class PromotionSummaryView(ServiceAPIView):
    """POST student_prof/promotion/summary/ {"from_academic_year_id": 1} -> counts per classroom and type."""

    def handle(self, request):
        from django.db.models import Count
        from marksheet.services import year_q, year_summary
        params = request_params(request)
        from_year = get_year(request, params.get('from_academic_year_id'), field='from_academic_year_id')
        rows = (StudentEnrollment.all_objects.filter(year_q(from_year), is_active=True).order_by()
                .values('classroom_id', 'standard', 'division', 'status').annotate(n=Count('id')))
        classes = {}
        for row in rows:
            entry = classes.setdefault(row['classroom_id'], {
                'classroom_id': row['classroom_id'], 'standard': row['standard'], 'division': row['division'],
                'enrolled': 0, 'pending': 0, 'by_status': {}})
            entry['enrolled'] += row['n']
            entry['by_status'][row['status']] = entry['by_status'].get(row['status'], 0) + row['n']
            if row['status'] in StudentEnrollment.ACTIVE_STATUSES:
                entry['pending'] += row['n']
        summary = year_summary(from_year)
        return success('Promotion summary.', {
            'from_academic_year_id': from_year.id, 'year_range': from_year.year_range,
            'pending_decisions': summary['pending_decisions'], 'decisions': summary['promotion_history'],
            'classrooms': sorted(classes.values(), key=lambda c: (c['standard'], c['division']))})
