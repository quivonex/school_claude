from school_attendance.academic_year import current_class_values
from school_attendance.utils import debug_log, safe_error  # batch 5
from school_attendance.academic_year import current_year_label, year_variants
from accounts.utils import audit_kwargs
# ============================ IMPORTS ============================

# Django & REST Framework Imports
from django.forms import ValidationError
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.hashers import check_password, make_password
from rest_framework.permissions import AllowAny
from accounts.models import User
from accounts.utils import AuthError, SettingsScopedThrottle, authenticate, issue_tokens, locked_response
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from school_profile.serializers import schoolDetailsSerializer
from school_brochure.models import pf_deductionDetails
from teachar_attendance.models import TeacherAttendance
from teachar_student_leave_app.models import teacher_leave_appDetails
from superuser.models import TeacherReportingRequest
from school_profile.filters import apply_filters
from student_profile.serializers import StudentProfileSerializer2
from rest_framework.permissions import IsAuthenticated
from superuser.serializers import SuperAdminSerializer

# Matplotlib & I/O
import matplotlib.pyplot as plt
from io import BytesIO

from student_profile.models import StudentProfile

# Models
from .models import teacherProfile, teacherDocuments
from school_profile.models import schoolDetails, AdminProfile

# Serializers
from .serializers import TeacherProfileSerializer, TeacherDocumentsSerializer


# ============================ TEACHER PROFILE VIEWS ============================

# class TeacherProfileCreateView(APIView):
#     # parser_classes = (MultiPartParser, FormParser)

#     def post(self, request):
#         print("request.data",request.data)
#         school_id = request.data.get("school")
#         if not school_id:
#             return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             school_instance = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

#         data = request.data.copy()
#         data["school"] = school_instance.id

#         teacher_serializer = TeacherProfileSerializer(data=data)
#         if teacher_serializer.is_valid():
#             teacher_instance  = teacher_serializer.save(school=school_instance)

#             # 🔹 Optional: Create SuperAdmin if superadmin data is provided
#             superadmin_data = {
#                 "email": request.data.get("superadmin_email"),
#                 "first_name": request.data.get("superadmin_first_name"),
#                 "last_name": request.data.get("superadmin_last_name"),
#                 "password": request.data.get("superadmin_password"),
#                 # add more fields as needed
#             }

#             # Check if enough data is present to create a SuperAdmin
#             if all(superadmin_data.values()):
#                 superadmin_serializer = SuperAdminSerializer(data=superadmin_data)
#                 if superadmin_serializer.is_valid():
#                     superadmin_serializer.save()
#                     return Response({
#                         "status": "success",
#                         "msg": "Teacher and SuperAdmin created successfully.",
#                         "data": {
#                             "teacher": teacher_serializer.data,
#                             "superadmin": superadmin_serializer.data
#                         }
#                     }, status=status.HTTP_201_CREATED)
#                 else:
#                     return Response({
#                         "status": "error",
#                         "msg": "Teacher created, but SuperAdmin validation failed.",
#                         "data": teacher_serializer.data,
#                         "error": superadmin_serializer.errors
#                     }, status=status.HTTP_400_BAD_REQUEST)

#             return Response({
#                 "status": "success",
#                 "msg": "Teacher profile created successfully.",
#                 "data": teacher_serializer.data
#             }, status=status.HTTP_201_CREATED)

#         return Response({
#             "status": "error",
#             "msg": "Teacher validation failed.",
#             "error": teacher_serializer.errors
#         }, status=status.HTTP_400_BAD_REQUEST)

#         #     return Response({"message": "Teacher profile created successfully", "data": serializer.data}, status=status.HTTP_201_CREATED)

#         # return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
# from .models import schoolDetails, TeacherReportingRequest
from .serializers import TeacherProfileSerializer

class TeacherProfileCreateView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        role = request.data.get("role")
        
        if not school_id:
            return Response({
                "status": False,
                "msg": "School ID is required",
                "error": "Missing school ID"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Only one Principal per school (same rule as TeacherProfileUpdateView).
        if (role or "").lower() == "principal":
            if teacherProfile.objects.filter(school_id=school_id, role__iexact="Principal").exists():
                return Response({
                    "status": "error",
                    "message": "A Principal already exists in this school.",
                    "data": None
                }, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({
                "status": False,
                "msg": "Invalid School ID",
                "error": "School not found"
            }, status=status.HTTP_404_NOT_FOUND)

        data = request.data.copy()
        data["school"] = school_instance.id
        data["is_active"] = True

        teacher_serializer = TeacherProfileSerializer(data=data)
        if teacher_serializer.is_valid():
            teacher_instance = teacher_serializer.save(school=school_instance,is_active=True,**audit_kwargs(request, 'created_by'))

            # 🔹 Create reporting request with status "Pending"
            TeacherReportingRequest.objects.create(
                teacher=teacher_instance,
                school=school_instance,
                status="Pending"
            )

            return Response({
                "status": True,
                "msg": "Teacher profile created and reporting request submitted.",
                "data": teacher_serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({
            "status": False,
            "msg": "Teacher creation failed.",
            "error": teacher_serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)



class TeacherProfileUpdateView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request):
        id = request.data.get("id")
        role = request.data.get("role")
        school_id = request.data.get("school")

        try:
            teacher = teacherProfile.objects.get(id=id)

            if role and role.lower() == "principal" and school_id:
                existing_principal = teacherProfile.objects.filter(
                    school_id=school_id,
                    role__iexact="Principal"
                ).exclude(id=id).first()

                if existing_principal:
                    return Response({
                        "error": "A Principal already exists in this school."
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                
            debug_log("request.data",request.data)
            serializer = TeacherProfileSerializer(teacher, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save(**audit_kwargs(request, 'updated_by'))
                return Response({"message": "Teacher profile updated successfully", "data": serializer.data}, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except teacherProfile.DoesNotExist:
            return Response({"error": "Teacher profile not found"}, status=status.HTTP_404_NOT_FOUND)


class TeacherProfileRetrieveView(APIView):
    def post(self, request):
        id = request.data.get("id")
        if id:
            try:
                teacher = teacherProfile.objects.get(id=id)
                serializer = TeacherProfileSerializer(teacher, context={'request': request})
                return Response({
                    "message": "Teacher profile retrieved successfully",
                    "data": serializer.data
                }, status=status.HTTP_200_OK)
            except teacherProfile.DoesNotExist:
                return Response({"error": "Teacher profile not found"}, status=status.HTTP_404_NOT_FOUND)
        else:
            teachers = teacherProfile.objects.all()
            serializer = TeacherProfileSerializer(teachers, many=True, context={'request': request})
            return Response({
                "message": "All teacher profiles retrieved successfully",
                "data": serializer.data
            }, status=status.HTTP_200_OK)



class TeacherProfileDeleteView(APIView):
    def post(self, request):
        id = request.data.get("id")
        try:
            teacher = teacherProfile.objects.get(id=id)
            teacher.delete()
            return Response({"message": "Teacher profile deleted successfully"}, status=status.HTTP_200_OK)
        except teacherProfile.DoesNotExist:
            return Response({"error": "Teacher profile not found"}, status=status.HTTP_404_NOT_FOUND)


class TeacherListBySchoolView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        if not school_id:
            return Response({
                "message": "School ID is required",
                "status": "error",
                "data": []
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({
                "message": "Invalid School ID",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        teachers = teacherProfile.objects.filter(school=school)
        
        teacher_data = []
        for teacher in teachers:
            full_name = f"{teacher.first_name or ''} {teacher.middel_name or ''} {teacher.last_name or ''}".strip()
            teacher_data.append({
                "id": teacher.id,
                "name": full_name
            })

        return Response({
            "message": "Teacher data fetched successfully",
            "status": "success",
            "data": teacher_data
        }, status=status.HTTP_200_OK)
    

# ============================ TEACHER DOCUMENT UPLOAD ============================

class TeacherDocumentUploadView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request):
        id = request.data.get('id')
        if not id:
            return Response({"error": "id is required"}, status=status.HTTP_400_BAD_REQUEST)

        debug_log("files",request.FILES)
        try:
            teacher = teacherProfile.objects.get(id=id)
        except teacherProfile.DoesNotExist:
            return Response({"error": "Teacher profile not found"}, status=status.HTTP_404_NOT_FOUND)

        for field_name in ['last_six_months_bank_statements', 'last_three_months_payment_slips']:
            file = request.FILES.get(field_name)
            if file and not file.name.lower().endswith('.pdf'):
                return Response(
                    {"error": f"Only PDF files are allowed for {field_name.replace('_', ' ')}"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        teacher_documents, created = teacherDocuments.objects.get_or_create(teacher=teacher)

        # if 'aadhar_card' in request.FILES:
        #     teacher_documents.aadhar_card = request.FILES['aadhar_card']
        # if 'degree_certificate' in request.FILES:
        #     teacher_documents.degree_certificate = request.FILES['degree_certificate']
        # if 'character_certificate' in request.FILES:
        #     teacher_documents.character_certificate = request.FILES['character_certificate']
        # if 'last_six_months_bank_statements' in request.FILES:
        #     teacher_documents.last_six_months_bank_statements = request.FILES['last_six_months_bank_statements']
        # if 'last_three_months_payment_slips' in request.FILES:
        #     teacher_documents.last_three_months_payment_slips = request.FILES['last_three_months_payment_slips']

        # teacher_documents.save()

        if 'aadhar_card' in request.FILES:
            teacher_documents.aadhar_card = request.FILES['aadhar_card']
            teacher_documents.save()

        if 'degree_certificate' in request.FILES:
            teacher_documents.degree_certificate = request.FILES['degree_certificate']
            teacher_documents.save()

        if 'character_certificate' in request.FILES:
            teacher_documents.character_certificate = request.FILES['character_certificate']
            teacher_documents.save()

        if 'last_six_months_bank_statements' in request.FILES:
            teacher_documents.last_six_months_bank_statements = request.FILES['last_six_months_bank_statements']
            teacher_documents.save()

        if 'last_three_months_payment_slips' in request.FILES:
            teacher_documents.last_three_months_payment_slips = request.FILES['last_three_months_payment_slips']
            teacher_documents.save()



        def get_full_url(file_field):
            return request.build_absolute_uri(file_field.url) if file_field else None

        response_data = {
            "aadhar_card": get_full_url(teacher_documents.aadhar_card),
            "degree_certificate": get_full_url(teacher_documents.degree_certificate),
            "character_certificate": get_full_url(teacher_documents.character_certificate),
            "last_six_months_bank_statements": get_full_url(teacher_documents.last_six_months_bank_statements),
            "last_three_months_payment_slips": get_full_url(teacher_documents.last_three_months_payment_slips),
        }

        return Response({"message": "Teacher documents uploaded successfully", "data": response_data}, status=status.HTTP_200_OK)


# //////////////////////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

class TeacherDocumentRetrieveView(APIView):
    def post(self, request):
        teacher_id = request.data.get('teacher_id')

        if not teacher_id:
            return Response({"error": "teacher_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        teacher_documents = get_object_or_404(teacherDocuments, teacher__id=teacher_id)

        def get_full_url(file_field):
            return request.build_absolute_uri(file_field.url) if file_field else None

        response_data = {
            "teacher_id": teacher_id,
            "aadhar_card": get_full_url(teacher_documents.aadhar_card),
            "degree_certificate": get_full_url(teacher_documents.degree_certificate),
            "character_certificate": get_full_url(teacher_documents.character_certificate),
            "last_six_months_bank_statements": get_full_url(teacher_documents.last_six_months_bank_statements),
            "last_three_months_payment_slips": get_full_url(teacher_documents.last_three_months_payment_slips),
        }

        return Response({"message": "Teacher documents retrieved successfully", "data": response_data}, status=status.HTTP_200_OK)



# ============================ UNIVERSAL LOGIN VIEW (TEACHER + STUDENT) ============================
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import teacherProfile, schoolDetails
from .serializers import TeacherProfileSerializernew

class TeacherListAllBySchoolView(APIView):
    def post(self, request):
        school_id = request.data.get("school")
        
        if not school_id:
            return Response({
                "message": "School ID is required",
                "status": "error",
                "data": []
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({
                "message": "Invalid School ID",
                "status": "error",
                "data": []
            }, status=status.HTTP_404_NOT_FOUND)

        # Fetch all teachers belonging to the school
        teachers = teacherProfile.objects.filter(school=school)

        # Serialize the teacher data
        serializer = TeacherProfileSerializernew(teachers, many=True, context={'request': request})

        return Response({
            "message": "Teacher data fetched successfully",
            "status": "success",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


# ///////////////////////////////////////////////////////////////////////////////////////////////////
from school_classroom.models import Classroom
from school_profile.models import schoolDetails
from school_classroom.serializers import ClassroomSerializer

class SchoolAdminTeacherListView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        # Allow only school administrators
        if user.role != User.Role.ADMIN:
            return Response({
                "message": "Only school administrators can access this API.",
                "status": "error"
            }, status=status.HTTP_403_FORBIDDEN)

        # Get school ID from the authenticated user
        school_id = user.school_id

        if not school_id:
            return Response({
                "message": "No school is assigned to this administrator.",
                "status": "error"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Fetch teachers belonging to the administrator's school
        teachers = teacherProfile.objects.filter(
            school_id=school_id
        ).order_by("-id")

        serializer = TeacherProfileSerializernew(
            teachers,
            many=True,
            context={"request": request}
        )

        return Response({
            "message": "Teachers retrieved successfully",
            "status": "success",
            "school_id": school_id,
            "total_teachers": len(serializer.data),
            "data": serializer.data
        }, status=status.HTTP_200_OK)
class TeacherLoginView(APIView):
    """
    Teacher login. Authenticates against accounts.User (role=TEACHER) and
    returns the same payload as before plus access_token/refresh_token.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]  # batch 5: 20 login attempts / min per IP
    throttle_scope = 'login'

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")

        if not username or not password:
            return Response(
                {"error": "Username and password are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = authenticate(username, password, role=User.Role.TEACHER)
        except AuthError as exc:
            if exc.code == AuthError.LOCKED:  # batch 5
                return locked_response(exc)
            if exc.code == AuthError.USER_NOT_FOUND:
                return Response(
                    {"error": "User with this Username does not exist"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if exc.code == AuthError.INACTIVE:
                return Response({"error": "Account is disabled"}, status=status.HTTP_403_FORBIDDEN)
            return Response({"error": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        teacher = teacherProfile.objects.filter(user=user).first()
        if not teacher:
            return Response(
                {"error": "User with this Username does not exist"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        school = get_object_or_404(schoolDetails, id=teacher.school_id, flag=True, is_active=True)

        classroom = Classroom.objects.filter(class_teacher=teacher.id)
        current = current_year_label(teacher.school_id)  # batch 4: only this year's classes
        if current and classroom.filter(academic_year__in=year_variants(current)).exists():
            classroom = classroom.filter(academic_year__in=year_variants(current))
        class_serializer = ClassroomSerializer(classroom, context={'request': request}, many=True)

        teacher_name = " ".join(
            filter(None, [teacher.first_name, teacher.middel_name, teacher.last_name])
        )
        tokens = issue_tokens(user)

        return Response(
            {
                "message": "Login successful",
                "user_id": teacher.id,
                "teacher_name": teacher_name,
                "username": user.username,
                "classroom": class_serializer.data,
                "role": teacher.role,
                "status": "success",
                "school": school.id,
                "school_latitude": school.latitude,
                "school_longitude": school.longitude,
                "school_allowed_area": school.allowed_area,
                "teachers_flag": teacher.flag,
                "is_active": teacher.is_active,
                "access_token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"],
            },
            status=status.HTTP_200_OK,
        )


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.hashers import make_password, check_password
from rest_framework.authtoken.models import Token
from django.shortcuts import get_object_or_404

from .models import teacherProfile
from school_profile.models import schoolDetails


# class TeacherLoginView(APIView):
#     def post(self, request):
#         username = request.data.get("username")
#         password = request.data.get("password")

#         school = get_object_or_404(schoolDetails, flag=True, is_active=True)

#         if not username or not password:
#             return Response({
#                 "status": False,
#                 "message": "Username and password are required",
#                 "data": None,
#                 "error": "Missing credentials"
#             }, status=status.HTTP_400_BAD_REQUEST)

#         teacher = teacherProfile.objects.filter(username=username).first()

#         if teacher:
#             if not teacher.password.startswith("pbkdf2_sha256$"):
#                 teacher.password = make_password(teacher.password)
#                 teacher.save()

#             if check_password(password, teacher.password):
#                 # Create or retrieve token
#                 token, created = Token.objects.get_or_create(user=teacher)

#                 # Classroom info
#                 classroom = Classroom.objects.filter(class_teacher=teacher.id)
#                 class_serializer = ClassroomSerializer(classroom, context={'request': request}, many=True)

#                 teacher_name = " ".join(filter(None, [teacher.first_name, teacher.middel_name, teacher.last_name]))

#                 return Response({
#                     "status": True,
#                     "message": "Login successful",
#                     "data": {
#                         "user_id": teacher.id,
#                         "teacher_name": teacher_name,
#                         "username": teacher.username,
#                         "role": teacher.role,
#                         "classroom": class_serializer.data,
#                         "school_latitude": school.latitude,
#                         "school_longitude": school.longitude,
#                         "school_allowed_area": school.allowed_area,
#                         "teachers_flag": teacher.flag,
#                         "is_active": teacher.is_active,
#                         "token": token.key
#                     },
#                     "error": None
#                 }, status=status.HTTP_200_OK)

#         return Response({
#             "status": False,
#             "message": "Invalid credentials",
#             "data": None,
#             "error": "Username or password is incorrect"
#         }, status=status.HTTP_401_UNAUTHORIZED)



class StudentLoginView(APIView):
    """
    Student login. Authenticates against accounts.User (role=STUDENT) and
    returns the same payload as before plus access_token/refresh_token.
    Passwords are now hashed (previously compared as plain text).
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [SettingsScopedThrottle]  # batch 5: 20 login attempts / min per IP
    throttle_scope = 'login'

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")

        if not username or not password:
            return Response(
                {"error": "Username and password are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = authenticate(
                str(username).strip(), str(password).strip(), role=User.Role.STUDENT
            )
        except AuthError as exc:
            if exc.code == AuthError.LOCKED:  # batch 5
                return locked_response(exc)
            if exc.code == AuthError.INACTIVE:
                return Response({"error": "Account is disabled"}, status=status.HTTP_403_FORBIDDEN)
            return Response({"error": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        student = StudentProfile.objects.filter(user=user).first()
        if not student:
            return Response({"error": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        student_name = " ".join(
            filter(None, [student.first_name, student.middle_name, student.last_name])
        )
        serializer = StudentProfileSerializer2(student, context={'request': request})
        bus_data = serializer.data.get("bus", None)
        tokens = issue_tokens(user)

        return Response(
            {
                "message": "Login successful",
                "bus": bus_data,
                "user_id": student.id,
                "student_name": student_name,
                "role": "Student",
                "status": "success",
                "standard": current_class_values(student)[0],
                "division": current_class_values(student)[1],
                "roll_number": student.roll_number,
                "username": user.username,
                "student_flag": student.flag,
                "is_active": student.is_active,
                "access_token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"],
            },
            status=status.HTTP_200_OK,
        )


# ============================ FILTER TEACHERS BY SCHOOL ============================

class TeacherProfileListBySchoolView(APIView):
    def post(self, request):
        id = request.data.get("school_id")
        if not id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        teachers = teacherProfile.objects.filter(school_id=id)
        if not teachers.exists():
            return Response({"message": "No teachers found for the given school ID"}, status=status.HTTP_404_NOT_FOUND)

        serializer = TeacherProfileSerializer(teachers, many=True)
        return Response({"message": "Teachers retrieved successfully", "data": serializer.data}, status=status.HTTP_200_OK)


# ============================ SCHOOL STAFF PIE CHART VIEW ============================

class SchoolStaffPieChartView(APIView):
    def post(self, request):
        school_id = request.data.get("id")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        teacher_count = teacherProfile.objects.filter(school_id=school_id).count()
        admin_count = AdminProfile.objects.filter(school_id=school_id).count()

        if teacher_count == 0 and admin_count == 0:
            return Response({
                "school_name": school.school_name,
                "teacher_count": teacher_count,
                "admin_count": admin_count,
                "message": "No staff data available for this school."
            }, status=status.HTTP_200_OK)

        labels = ['Teachers', 'Admins']
        sizes = [teacher_count, admin_count]
        colors = ['#FFD700', '#8A2BE2']
        explode = (0.1, 0.05)

        plt.figure(figsize=(7, 7), dpi=120)
        plt.pie(
            sizes, labels=labels, autopct='%1.1f%%', colors=colors, explode=explode,
            shadow=True, startangle=140, wedgeprops={'edgecolor': 'black', 'linewidth': 1.5}
        )
        plt.title(f"Total Staff In {school.school_name}", fontsize=16, fontweight='bold', color='#444')

        buffer = BytesIO()
        plt.savefig(buffer, format='png', bbox_inches='tight', transparent=True)
        plt.close()
        buffer.seek(0)

        return FileResponse(buffer, content_type='image/png')
    

# ////////////////////////////////////////////////////////////////////////////




class TeacherFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
            debug_log("Applied Filters:", filters)
            

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(teacherProfile, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = TeacherProfileSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)


# ///////////////////////////////////////////////////////////////////////////



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .models import teacher_paymentDetails
from .serializers import teacher_paymentDetailsSerializer


class teacher_paymentCreateView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        serializer = teacher_paymentDetailsSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'msg': 'teacher_payment created successfully.',
                    'status': 'success',
                    'data': [serializer.data],
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(
            {
                'msg': 'Failed to create teacher_payment.',
                'status': 'error',
                'errors': [serializer.errors],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class teacher_paymentRetrieveView(APIView):
    def post(self, request):
        try:
            id = request.data.get("id")
            teacher_payment = teacher_paymentDetails.objects.get(id=id)
        except teacher_paymentDetails.DoesNotExist:
            return Response(
                {
                    'msg': 'teacher_payment not found.',
                    'status': 'error',
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = teacher_paymentDetailsSerializer(teacher_payment, context={'request': request})
        return Response(
            {
                'msg': 'teacher_payment retrieved successfully.',
                'status': 'success',
                'data': [serializer.data],
            },
            status=status.HTTP_200_OK,
        )
    

class teacher_paymentUpdateView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        try:
            id = request.data.get("id")
            teacher_payment = teacher_paymentDetails.objects.get(id=id)
        except teacher_paymentDetails.DoesNotExist:
            return Response(
                {
                    'msg': 'teacher_payment not found.',
                    'status': 'error',
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = teacher_paymentDetailsSerializer(teacher_payment, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'msg': 'teacher_payment updated successfully.',
                    'status': 'success',
                    'data': [serializer.data],
                },
                status=status.HTTP_200_OK,
            )
        return Response(
            {
                'msg': 'Failed to update teacher_payment.',
                'status': 'error',
                'errors': [serializer.errors],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
class teacher_paymentDeleteView(APIView):
    def post(self, request):
        teacher_payment_id = request.data.get("id")  # Get ID from request body
        if not teacher_payment_id:
            return Response(
                {'msg': 'ID is required to delete teacher_payment.', 'status': 'error'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            teacher_payment = teacher_paymentDetails.objects.get(pk=teacher_payment_id)
            teacher_payment.delete()
            return Response(
                {'msg': 'teacher_payment deleted successfully.', 'status': 'success'},
                status=status.HTTP_200_OK
            )
        except teacher_paymentDetails.DoesNotExist:
            return Response(
                {'msg': 'teacher_payment not found.', 'status': 'error'},
                status=status.HTTP_404_NOT_FOUND
            )





from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .models import teacher_Payment_report, teacher_paymentDetails
# from teacher_profile.models import teacherProfile
from .serializers import teacher_Payment_reportSerializer
from datetime import datetime
import calendar
# from pf_deduction.models import pf_deductionDetails  # adjust if path is different

# from teacher_attendance.models import teacherAttendance  # adjust path if needed
# from teacher_leave.models import teacher_leave_appDetails  # Adjust path if different
from datetime import timedelta



class teacher_payment_report(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        teacher_id = request.data.get('teacher')
        month_str = request.data.get('month')  # "2025-04" expected

        if not teacher_id or not month_str:
            return Response({
                'msg': 'Teacher and month are required.',
                'status': 'error',
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            teacher = teacherProfile.objects.get(id=teacher_id)
        except teacherProfile.DoesNotExist:
            return Response({
                'msg': 'Teacher not found.',
                'status': 'error',
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            month_date = datetime.strptime(month_str, "%Y-%m").date()
        except ValueError:
            return Response({
                'msg': 'Invalid month format. Use YYYY-MM.',
                'status': 'error',
            }, status=status.HTTP_400_BAD_REQUEST)
        try:
            deduction = pf_deductionDetails.objects.get(teacher.school_id)
        except pf_deductionDetails.DoesNotExist:
            return Response({
                'msg': 'Deduction percentages not found for this school.',
                'status': 'error',
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            payment_details = teacher_paymentDetails.objects.get(teacher=teacher, year=month_date.year)
        except teacher_paymentDetails.DoesNotExist:
            return Response({
                'msg': 'Payment details not found for this teacher and year.',
                'status': 'error',
            }, status=status.HTTP_404_NOT_FOUND)

        # Calculate gross total
        # gross_salary = (
        #     payment_details.basic_salary +
        #     payment_details.hra +
        #     payment_details.conveyance_allowance +
        #     payment_details.special_allowance +
        #     payment_details.salary_difference
        # )
        present_days = TeacherAttendance.objects.filter(
            user=teacher,
            date__year=month_date.year,
            date__month=month_date.month
        ).count()
        paid_leaves = teacher_leave_appDetails.objects.filter(
        user=teacher,
        # leave_type=teacher_leave_appDetails.LeaveType.PAID,
        status=teacher_leave_appDetails.Status.APPROVED,
        start_date__lte=month_date.replace(day=calendar.monthrange(month_date.year, month_date.month)[1]),
        end_date__gte=month_date.replace(day=1)
    )

    # Step 2: Calculate total paid leave days in the month
        paid_leave_days = 0
        for leave in paid_leaves:
            leave_start = max(leave.start_date, month_date.replace(day=1))  # clamp to month start
            leave_end = min(leave.end_date, month_date.replace(day=calendar.monthrange(month_date.year, month_date.month)[1]))  # clamp to month end
            leave_duration = (leave_end - leave_start).days + 1  # +1 because both ends inclusive
            paid_leave_days += leave_duration

        present_days += paid_leave_days
        # Get total days in that month
        total_days_in_month = calendar.monthrange(month_date.year, month_date.month)[1]

        # Calculate per-day salary
        daily_salary = payment_details.basic_salary / total_days_in_month

        # Calculate salary for present days
        earned_basic_salary = round(daily_salary * present_days, 2)

        earned_hra = round((earned_basic_salary / payment_details.basic_salary) * payment_details.hra, 2)
        earned_conveyance = round((earned_basic_salary / payment_details.basic_salary) * payment_details.conveyance_allowance, 2)
        earned_special = round((earned_basic_salary / payment_details.basic_salary) * payment_details.special_allowance, 2)


        pf_amount = round((earned_basic_salary * deduction.pf) / 100, 2)
        esic_amount = round((earned_basic_salary * deduction.esic) / 100, 2)
        mlwf_amount = round((earned_basic_salary * deduction.mlwf) / 100, 2)
        prof_tax_amount = round((earned_basic_salary * deduction.prof_tax) / 100, 2)
        earned_gross_salary = round(earned_basic_salary + earned_hra + earned_conveyance + earned_special + payment_details.salary_difference, 2)

        # Total deductions (optional)
        deduction_total = round(pf_amount + esic_amount + mlwf_amount + prof_tax_amount, 2)

        # Net earned salary after deductions (optional)
        net_salary = round(earned_gross_salary - deduction_total, 2)

        # Populate report data including the gross total
        report_data = {
            "teacher": teacher.id,
            "month": f"{month_date.year}-{month_date.month:02d}-01",  # convert to full date
            "uan_number": payment_details.uan_number,
            "esic_number": payment_details.esic_number,
            "pf_number": payment_details.pf_number,
            "basic_salary": payment_details.basic_salary,
            "hra": earned_hra,
            "conveyance_allowance": earned_conveyance,
            "special_allowance": earned_special,
            "salary_difference": payment_details.salary_difference,
            "gross_salary": earned_gross_salary , # add gross total to the response
            "present_days":present_days,
            "earned_basic_salary":earned_basic_salary,
            "pf_amount": pf_amount,
            "esic_amount": esic_amount,
            "mlwf_amount": mlwf_amount,
            "prof_tax_amount": prof_tax_amount,
            "deduction_total": deduction_total,
            "net_salary": net_salary

        }
        
        

        # Now serialize the report data
        serializer = teacher_Payment_reportSerializer(data=report_data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response({
                'msg': 'Teacher payment report created successfully.',
                'status': 'success',
                'data': serializer.data,
            }, status=status.HTTP_201_CREATED)

        return Response({
            'msg': 'Failed to create teacher payment report.',
            'status': 'error',
            'errors': serializer.errors,
        }, status=status.HTTP_400_BAD_REQUEST)
    



from weasyprint import HTML, CSS
from django.template.loader import render_to_string
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from math import ceil
from datetime import datetime
import calendar
from num2words import num2words

class TeacherPaymentPDFView(APIView):
    def post(self, request):
        teacher_id = request.data.get('teacher')
        month_str = request.data.get('month')  # "2025-04" expected
        debug_log("teacher_id",request.data)
        if not teacher_id or not month_str:
            return Response({
                'msg': 'Teacher and month are required.',
                'status': 'error',
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            teacher = teacherProfile.objects.get(id=teacher_id)
        except teacherProfile.DoesNotExist:
            return Response({
                'msg': 'Teacher not found.',
                'status': 'error',
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            month_date = datetime.strptime(month_str, "%Y-%m").date()
        except ValueError:
            return Response({
                'msg': 'Invalid month format. Use YYYY-MM.',
                'status': 'error',
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            deduction = pf_deductionDetails.objects.get(school_id=teacher.school_id)
        except pf_deductionDetails.DoesNotExist:
            return Response({
                'msg': 'Deduction percentages not found for this school.',
                'status': 'error',
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            payment_details = teacher_paymentDetails.objects.get(teacher=teacher, year=month_date.year)
        except teacher_paymentDetails.DoesNotExist:
            return Response({
                'msg': 'Payment details not found for this teacher and year.',
                'status': 'error',
            }, status=status.HTTP_404_NOT_FOUND)

        present_days = TeacherAttendance.objects.filter(
            user=teacher,
            date__year=month_date.year,
            date__month=month_date.month
        ).count()

        paid_leaves = teacher_leave_appDetails.objects.filter(
            user=teacher,
            status=teacher_leave_appDetails.Status.APPROVED,
            start_date__lte=month_date.replace(day=calendar.monthrange(month_date.year, month_date.month)[1]),
            end_date__gte=month_date.replace(day=1)
        )

        paid_leave_days = 0
        for leave in paid_leaves:
            leave_start = max(leave.start_date, month_date.replace(day=1))
            leave_end = min(leave.end_date, month_date.replace(day=calendar.monthrange(month_date.year, month_date.month)[1]))
            leave_duration = (leave_end - leave_start).days + 1
            paid_leave_days += leave_duration

        present_days += paid_leave_days

        total_days_in_month = calendar.monthrange(month_date.year, month_date.month)[1]
        daily_salary = payment_details.basic_salary / total_days_in_month

        earned_basic_salary = ceil(daily_salary * present_days)
        earned_hra = ceil((earned_basic_salary / payment_details.basic_salary) * payment_details.hra)
        earned_conveyance = ceil((earned_basic_salary / payment_details.basic_salary) * payment_details.conveyance_allowance)
        earned_special = ceil((earned_basic_salary / payment_details.basic_salary) * payment_details.special_allowance)

        pf_amount = ceil((earned_basic_salary * deduction.pf) / 100)
        esic_amount = ceil((earned_basic_salary * deduction.esic) / 100)
        mlwf_amount = ceil((earned_basic_salary * deduction.mlwf) / 100)
        prof_tax_amount = ceil((earned_basic_salary * deduction.prof_tax) / 100)

        earned_gross_salary = ceil(
            earned_basic_salary +
            earned_hra +
            earned_conveyance +
            earned_special +
            payment_details.salary_difference
        )

        deduction_total = ceil(pf_amount + esic_amount + mlwf_amount + prof_tax_amount)
        net_salary = ceil(earned_gross_salary - deduction_total)

        net_pay_in_words = num2words(net_salary, to='cardinal', lang='en').upper() + " ONLY"

        try:
            school = schoolDetails.objects.first()
            school_serializer = schoolDetailsSerializer(school, context={'request': request})
            school_logo=school_serializer.data['school_logo']
            debug_log("school_logo",school_logo)
        except schoolDetails.DoesNotExist:
            school = None

        full_name = f"{teacher.first_name or ''} {teacher.middel_name or ''} {teacher.last_name or ''}".strip()

        report_data = {
            "teacher": full_name,
            "aadhar_no": teacher.aadhar_no,
            "school_logo":school_logo,
            "contact_no": teacher.mobile_number,
            "register_id": teacher.mobile_number,
            "school": school,
            "month": month_date.strftime("%Y-%B"),
            "total_days_in_month": total_days_in_month,
            "uan_number": payment_details.uan_number,
            "esic_number": payment_details.esic_number,
            "pf_number": payment_details.pf_number,
            "basic_salary": payment_details.basic_salary,
            "hra": earned_hra,
            "conveyance_allowance": earned_conveyance,
            "special_allowance": earned_special,
            "salary_difference": ceil(payment_details.salary_difference),
            "gross_salary": earned_gross_salary,
            "present_days": present_days,
            "earned_basic_salary": earned_basic_salary,
            "pf_amount": pf_amount,
            "esic_amount": esic_amount,
            "mlwf_amount": mlwf_amount,
            "prof_tax_amount": prof_tax_amount,
            "deduction_total": deduction_total,
            "net_salary": net_salary,
            "net_pay_in_words": net_pay_in_words
        }

        html_string = render_to_string('payment_report_pdf.html', report_data)

        html = HTML(string=html_string)
        pdf_file = html.write_pdf(stylesheets=[CSS(string='body { font-family: sans-serif; }')])

        response = HttpResponse(pdf_file, content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="salary-report-{teacher_id}-{month_str}.pdf"'
        return response

# ////


# =====================================================================================
# Batch 4: teacher year rollover + leave history
# =====================================================================================
from django.db import transaction as db_transaction

from school_attendance.academic_year import normalize_year, same_year, start_year
from school_homework.models import TeacherSubjectDetails
from school_profile.models import LeavePolicy
from .models import TeacherLeaveBalance, teacher_paymentDetails as TeacherPayment
from .serializers import TeacherLeaveBalanceSerializer

SALARY_FIELDS = ('uan_number', 'esic_number', 'pf_number', 'basic_salary', 'hra', 'conveyance_allowance',
                 'special_allowance', 'salary_difference')


class TeacherYearRolloverView(APIView):
    """
    POST teacher_profile/year_rollover/   (admin / super admin)

        {
          "from_year": "2025-2026",
          "to_year": "2026-2027",
          "school": 1,                       # super admin only (admins: their own school)
          "copy_class_teachers": true,       # 5 A (old) teacher -> 5 A (new) if it has none
          "copy_subject_assignments": true,  # teacher-subject-class rows -> matching new classes
          "reset_leave": true,               # balances from LeavePolicy (+ carry-forward setting)
          "copy_salary": true                # new year's salary record copied from the old one
        }

    Create next year's classrooms first. Safe to run twice: nothing is copied or
    reset again for teachers / classes that were already rolled over.
    """

    def post(self, request):
        data = request.data
        from_year = normalize_year((data.get('from_year') or '').strip())  # batch 6: stored format
        to_year = normalize_year((data.get('to_year') or '').strip())
        if not from_year or not to_year or same_year(from_year, to_year):
            return Response({'status': 'error', 'msg': 'from_year and to_year (different years) are required.'},
                            status=status.HTTP_400_BAD_REQUEST)
        school_id = data.get('school') if request.user.role == 'SUPERADMIN' else request.user.school_id
        if not school_id:
            return Response({'status': 'error', 'msg': 'school is required.'}, status=status.HTTP_400_BAD_REQUEST)

        def flag(name):
            return str(data.get(name, True)).lower() not in ('false', '0', 'no')

        old_classes = Classroom.objects.filter(school_id=school_id, academic_year__in=year_variants(from_year))
        new_classes = {(c.standard.strip().lower(), c.division.strip().lower()): c
                       for c in Classroom.objects.filter(school_id=school_id, academic_year__in=year_variants(to_year))}
        if not new_classes:
            return Response({'status': 'error', 'msg': f'Create the classrooms for {to_year} first.'},
                            status=status.HTTP_400_BAD_REQUEST)

        def next_class(old):
            return new_classes.get((old.standard.strip().lower(), old.division.strip().lower()))

        summary = {'class_teachers_copied': 0, 'subject_assignments_copied': 0, 'leave_reset': 0,
                   'salary_copied': 0, 'classes_without_next_year': [], 'teachers_without_leave_policy': [],
                   'teachers_already_rolled_over': []}

        with db_transaction.atomic():
            for old in old_classes:
                new = next_class(old)
                if new is None:
                    summary['classes_without_next_year'].append(f'{old.standard} {old.division}')
                    continue
                if flag('copy_class_teachers') and old.class_teacher_id and not new.class_teacher_id:
                    new.class_teacher_id = old.class_teacher_id
                    new.save(update_fields=['class_teacher'])
                    summary['class_teachers_copied'] += 1
                if flag('copy_subject_assignments'):
                    for row in TeacherSubjectDetails.objects.filter(classroom=old, is_active=True):
                        _, created = TeacherSubjectDetails.objects.get_or_create(
                            school_id=row.school_id, teacher_id=row.teacher_id, subject_id=row.subject_id,
                            classroom=new, defaults={'academic_year': new.academic_year})
                        summary['subject_assignments_copied'] += int(created)

            teachers = teacherProfile.objects.filter(school_id=school_id, is_active=True)
            for teacher in teachers:
                if flag('reset_leave'):
                    if TeacherLeaveBalance.objects.filter(teacher=teacher, academic_year=to_year).exists():
                        summary['teachers_already_rolled_over'].append(teacher.id)
                    else:
                        policy = LeavePolicy.objects.filter(school_id=school_id, role__iexact=teacher.role).first()
                        if policy is None:
                            summary['teachers_without_leave_policy'].append(teacher.id)
                        else:
                            TeacherLeaveBalance.objects.update_or_create(
                                teacher=teacher, academic_year=from_year,
                                defaults={'school_id': school_id,
                                          'closing_sick_leave': teacher.no_sick_leave or 0,
                                          'closing_casual_leave': teacher.no_casual_leave or 0,
                                          'closing_paid_leave': teacher.no_paid_leave or 0})
                            carry = (teacher.no_paid_leave or 0) if policy.carry_forward_paid_leave else 0
                            if policy.max_carry_forward:
                                carry = min(carry, policy.max_carry_forward)
                            teacher.no_sick_leave = max(policy.sick_leave, 0)
                            teacher.no_casual_leave = max(policy.casual_leave, 0)
                            teacher.no_paid_leave = max(policy.personal_leave, 0) + carry
                            teacher.save(update_fields=['no_sick_leave', 'no_casual_leave', 'no_paid_leave'])
                            TeacherLeaveBalance.objects.create(
                                teacher=teacher, school_id=school_id, academic_year=to_year,
                                opening_sick_leave=teacher.no_sick_leave,
                                opening_casual_leave=teacher.no_casual_leave,
                                opening_paid_leave=teacher.no_paid_leave)
                            summary['leave_reset'] += 1

                if flag('copy_salary'):
                    new_year, old_year = start_year(to_year), start_year(from_year)
                    if new_year and not TeacherPayment.objects.filter(teacher=teacher, year=new_year).exists():
                        source = (TeacherPayment.objects.filter(teacher=teacher, year=old_year).order_by('-id').first()
                                  or TeacherPayment.objects.filter(teacher=teacher).order_by('-year', '-id').first())
                        if source is not None:
                            TeacherPayment.objects.create(teacher=teacher, year=new_year,
                                                          **{f: getattr(source, f) for f in SALARY_FIELDS})
                            summary['salary_copied'] += 1

        return Response({'status': 'success', 'msg': f'Teacher rollover {from_year} -> {to_year} done.',
                         'data': summary}, status=status.HTTP_200_OK)


class TeacherLeaveHistoryView(APIView):
    """POST teacher_profile/leave_history/ {"teacher_id": 3} -> opening / closing balance per year."""

    def post(self, request):
        teacher_id = request.data.get('teacher_id')
        if not teacher_id:
            return Response({'status': 'error', 'msg': 'teacher_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        rows = TeacherLeaveBalance.objects.filter(teacher_id=teacher_id)
        return Response({'status': 'success', 'msg': 'Leave history retrieved.',
                         'data': TeacherLeaveBalanceSerializer(rows, many=True).data}, status=status.HTTP_200_OK)

