from .automatic import AutomaticFeeSyncAPIView
from .bulk_assignment import BulkFeeAssignAPIView
from school_attendance.academic_year import students_for_class, current_class_values
from marksheet.models import AcademicYear
from school_attendance.utils import debug_log, safe_error  # batch 5
from django.shortcuts import render
from django.db import transaction
from decimal import Decimal
from rest_framework.exceptions import ValidationError

# Create your views here.

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.http import HttpResponse
from django.template.loader import get_template
# from xhtml2pdf import pisa
from datetime import datetime

from student_profile.serializers import StudentProfileSerializer
from school_profile.serializers import schoolDetailsSerializer
from school_profile.models import schoolDetails
from student_profile.models import StudentProfile

from .models import FeeRecordDetail, FeeStructure
# from student.models import Student
# from feemaster.models import FeeStructure, schoolDetails
from .serializers import FeeRecordDetailSerializer


class FeeRecordCreateAPIView(APIView):
    @transaction.atomic
    def post(self, request, format=None):
        serializer = FeeRecordDetailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        school = data.get('school')
        student = data['student']
        if school is None or student.school_id != school.pk:
            raise ValidationError({'school': 'Student must belong to the selected school.'})
        schoolDetails.objects.select_for_update().get(pk=school.pk)
        structure = get_object_or_404(FeeStructure.objects.select_for_update(), pk=data['fee_structure'].pk, school=school)
        year = data.get('Year')
        if not year or year.pk != structure.year_id or year.school_id != school.pk:
            raise ValidationError({'Year': 'Academic year must match the fee structure and school.'})
        if FeeRecordDetail.all_objects.filter(student=student, fee_structure=structure).exists():
            return Response({'message': 'Fee already assigned to this student.'}, status=status.HTTP_409_CONFLICT)
        total = structure.Total_amount or Decimal('0.00')
        paid = data.get('paying_amount') or Decimal('0.00')
        if total < 0 or paid < 0 or paid > total:
            raise ValidationError({'paying_amount': 'Invalid initial payment amount.'})
        # Preserve legacy initial-payment clients, but record the payment as an installment too.
        if paid and (not data.get('paid_on') or not data.get('paid_via')):
            raise ValidationError({'paid_on': 'Initial payment requires payment date and method.'})
        record = serializer.save(paying_amount=Decimal('0.00'), pending_fee=total, is_paid=total == 0,
                                 status='complete' if total == 0 else 'incomplete')
        if paid:
            payment = FeeInstallmentSerializer(data={
                'school': school.pk, 'fee_record': record.pk, 'amount_paid': paid,
                'paid_on': data['paid_on'], 'paid_via': data['paid_via'],
                'transaction_id': data.get('transaction_id'), 'remark': data.get('remark'),
            })
            payment.is_valid(raise_exception=True)
            payment.save()
            record.refresh_from_db()
        response_data = FeeRecordDetailSerializer(record).data
        response_data['class'] = structure.standard or current_class_values(student)[0]
        response_data['total_amount'] = total
        return Response(response_data, status=status.HTTP_201_CREATED)


# class FeeRecordHistoryAPIView(APIView):
#     def post(self, request, format=None):
#         school_id = request.data.get("school")
#         standard = request.data.get("standard")
#         # Year = request.data.get("Year")

        
#     #   AcademicYear  # 
#         feedata=[]
#         if not school_id:
#             return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
#         try:
#             school_instance = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)


#         try:
#            data={}
#            students = StudentProfile.objects.filter(standard=standard)

#            for s in students:
#                 s_serializer=StudentProfileSerializer(s)
#                 data['student']=s_serializer.data
#                 fee_records = FeeRecordDetail.objects.filter(student_id=s.id)
#                 if fee_records :fee_serializer=FeeRecordDetailSerializer(fee_records)
            
#                 data['fee_records']=fee_serializer.data
           
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "Invalid standard ID"}, status=status.HTTP_404_NOT_FOUND)
        
#             return Response(response_data, status=status.HTTP_201_CREATED)

#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class FeeRecordHistoryAPIView(APIView):
    def post(self, request, format=None):
        school_id = request.data.get("school")
        standard = request.data.get("standard")
        division = request.data.get("division")
        Year_id= request.data.get("Year")
        debug_log("data",request.data)
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        try:
            feedata = []
            year = AcademicYear.objects.filter(pk=Year_id, school_id=school_id).first()
            if not year:
                return Response({'error': 'Invalid academic year for this school.'}, status=400)
            students = students_for_class(school_id, standard, division, year.year_range, active_only=False)

            for student in students:
                student_data = {}
                student_data['student'] = StudentProfileSerializer(student).data
                student_data['student']['standard'] = standard
                student_data['student']['division'] = division

                # Get all fee records for the student (could be none)
                fee_records = FeeRecordDetail.objects.filter(student=student, Year_id=Year_id, school_id=school_id)
                fee_serializer = FeeRecordDetailSerializer(fee_records, many=True)

                student_data['fee_records'] = fee_serializer.data  # Will be empty if no records

                feedata.append(student_data)

            return Response({
                "message": "Fee history retrieved successfully",
                "data": feedata
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"error": safe_error(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class UpdateFeeRecordView(APIView):
    def post(self, request):
        data = request.data
        debug_log("data",data)
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        try:
            student_id = data.get('student')
            debug_log("student_id",student_id)
            fee_structure_id = data.get('fee_structure')
            debug_log("fee_structure_id",fee_structure_id)
            year = data.get('Year')  # Expecting in 'YYYY-MM-DD' format
            debug_log("year",year)

            if not all([student_id, fee_structure_id, year]):
                return Response({
                    "message": "Missing required fields: student_id, fee_structure_id, year"
                }, status=status.HTTP_400_BAD_REQUEST)

            # year_date = datetime.strptime(year, "%Y-%m-%d").date()

            fee_record = get_object_or_404(FeeRecordDetail,
                                           student_id=student_id,
                                           fee_structure_id=fee_structure_id,
                                           Year=year)

            fee_record.is_paid = data.get('is_paid', fee_record.is_paid)
            fee_record.paid_on = data.get('paid_on', fee_record.paid_on)
            fee_record.paid_via = data.get('paid_via', fee_record.paid_via)
            fee_record.paying_amount = data.get('paying_amount', fee_record.paying_amount)
            fee_record.pending_fee = data.get('pending_fee', fee_record.pending_fee)
            fee_record.transaction_id = data.get('transaction_id', fee_record.transaction_id)
            fee_record.status = data.get('status', fee_record.status)
            fee_record.remark = data.get('remark', fee_record.remark)

            fee_record.save()

            return Response({
                "message": "Fee record updated successfully",
                "data": {
                    "student_id": fee_record.student.id,
                    "status": fee_record.status,
                    "paid_on": fee_record.paid_on,
                    "pending_fee": str(fee_record.pending_fee),
                    "transaction_id": fee_record.transaction_id,
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "message": "Error updating fee record",
                "error": safe_error(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class FeeRecordDetailRetrieveByIdView(APIView):
    def post(self, request):
        record_id = request.data.get('id')
        school_id = request.data.get('school')

        if not record_id:
            return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Validate school
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        # Retrieve FeeRecordDetail
        try:
            fee_record = FeeRecordDetail.objects.get(id=record_id, school_id=school_id)
        except FeeRecordDetail.DoesNotExist:
            return Response({"error": "FeeRecordDetail not found"}, status=status.HTTP_404_NOT_FOUND)


        serializer = FeeRecordDetailSerializer(fee_record)
        id=serializer.data['student']
        student=StudentProfile.objects.get(id=id)
        student_serializer = StudentProfileSerializer(student)
        # serializer.data['standard']=student_serializer.data['standard']
        student_data = student_serializer.data
        debug_log("student_data",student_data)
        main_data = serializer.data

        combined_data = dict(main_data)
        combined_data['standard'] = student_data.get('standard')

        return Response({
            "message": "FeeRecordDetail retrieved successfully",
            "data": combined_data
        }, status=status.HTTP_200_OK)



class FeeRecordRetrieveByStudentAPIView(APIView):
    def post(self, request, format=None):
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        student_id = request.data.get('student_id')

        if not student_id:
            return Response({"error": "student ID is required."}, status=status.HTTP_400_BAD_REQUEST)

        fee_records = FeeRecordDetail.objects.filter(student_id=student_id, school_id=school_id)

        if not fee_records.exists():
            return Response({"message": "No fee records found for this student."}, status=status.HTTP_404_NOT_FOUND)

        serializer = FeeRecordDetailSerializer(fee_records, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


# class FeeRecordPDFAPIView(APIView):
#     def post(self, request, format=None):
#         school_id = request.data.get("school")
#         if not school_id:
#             return Response({'message': 'School ID is required.', 'status': False}, status=status.HTTP_400_BAD_REQUEST)
#         try:
#             school_instance = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({'message': 'Invalid School ID.', 'status': False}, status=status.HTTP_404_NOT_FOUND)

#         student_id = request.data.get('student_id')

#         if not student_id:
#             return Response({'message': 'Student ID is required.', 'status': False}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             student = StudentProfile.objects.get(id=student_id, school_id=school_id)
#         except StudentProfile.DoesNotExist:
#             return Response({'message': 'Student not found.', 'status': False}, status=status.HTTP_404_NOT_FOUND)

#         fee_records = FeeRecordDetail.objects.filter(student=student, school_id=school_id)
#         if not fee_records.exists():
#             return Response({'message': 'No fee records found for the student.', 'status': False}, status=status.HTTP_404_NOT_FOUND)

#         template_path = 'fee.html'
#         context = {
#             'student': student,
#             'records': fee_records,
#         }

#         template = get_template(template_path)
#         html = template.render(context)

#         response = HttpResponse(content_type='application/pdf')
#         response['Content-Disposition'] = f'attachment; filename="fee_record_{student.full_name}.pdf"'

#         pisa_status = pisa.CreatePDF(html, dest=response)

#         if pisa_status.err:
#             return Response({'message': 'PDF generation failed.', 'status': False}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#         return response

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.template.loader import get_template
from django.http import HttpResponse
from weasyprint import HTML
import tempfile

# from student_profile.models import StudentProfile
# from school.models import schoolDetails  # Adjust if needed
# from .models import FeeRecordDetail 


class FeeRecordPDFAPIView(APIView):
    def post(self, request, format=None):
        school_id = request.data.get("school")
        if not school_id:
            return Response({'message': 'School ID is required.', 'status': False}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({'message': 'Invalid School ID.', 'status': False}, status=status.HTTP_404_NOT_FOUND)

        student_id = request.data.get('student_id')
        if not student_id:
            return Response({'message': 'Student ID is required.', 'status': False}, status=status.HTTP_400_BAD_REQUEST)

        try:
            student = StudentProfile.objects.get(id=student_id)
        except StudentProfile.DoesNotExist:
            return Response({'message': 'Student not found.', 'status': False}, status=status.HTTP_404_NOT_FOUND)

        fee_records = FeeRecordDetail.objects.filter(student=student)
        if not fee_records.exists():
            return Response({'message': 'No fee records found for the student.', 'status': False}, status=status.HTTP_404_NOT_FOUND)

        template = get_template('fee.html')
        context = {
            'student': student,
            'records': fee_records,
        }
        html_string = template.render(context)

        response = HttpResponse(HTML(string=html_string).write_pdf(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="fee_record_{student.pk}.pdf"'
        return response

# ////////////////////////////////////////////////////////////////////////////////////////



from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status, generics

from .serializers import FeeStructureSerializer,FeeRecordDetailSerializer2


class FeeStructureCreateView(generics.CreateAPIView):
    queryset = FeeStructure.objects.all()
    serializer_class = FeeStructureSerializer

    def create(self, request, *args, **kwargs):
        # Added school_id validation
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response({
            "message": "Fee structure created successfully.",
            "data": serializer.data
        }, status=status.HTTP_201_CREATED)

class FeeStructureUpdateView(APIView):
    def post(self, request):
        # Validate school
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        # Validate classroom and year
        id = request.data.get('id')
        # year = request.data.get('year')

        # if not id or not year:
        #     return Response(
        #         {"error": "Both 'classroom' and 'year' fields are required."},
        #         status=status.HTTP_400_BAD_REQUEST
        #     )

        try:
            fee_structure = FeeStructure.objects.get(id=id, school_id=school_id)
        except FeeStructure.DoesNotExist:
            return Response(
                {"error": "Fee structure not found for the given classroom and year."},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValueError:
            return Response(
                {"error": "Invalid date format for 'year'. Expected format: YYYY-MM-DD."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Update fee structure
        serializer = FeeStructureSerializer(fee_structure, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(
                {"message": "Fee structure updated successfully.", "data": serializer.data},
                status=status.HTTP_200_OK
            )
        return Response(
            {"error": "Validation failed.", "details": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )
class FeeStructureRetrieveByIdView(APIView):
    def post(self, request):
        fee_id = request.data.get('id')
        school_id = request.data.get('school')

        if not fee_id:
            return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        try:
            fee_structure = FeeStructure.objects.get(id=fee_id, school_id=school_id)
        except FeeStructure.DoesNotExist:
            return Response({"error": "FeeStructure not found"}, status=status.HTTP_404_NOT_FOUND)

        # Optional check if fee_structure belongs to the school
        # Uncomment and adjust this if your model has such a relation
        # if fee_structure.classroom.school.id != school_id:
        #     return Response({"error": "FeeStructure does not belong to this school."}, status=status.HTTP_403_FORBIDDEN)

        serializer = FeeStructureSerializer(fee_structure)
        return Response({
            "message": "FeeStructure retrieved successfully",
            "data": serializer.data
        }, status=status.HTTP_200_OK)
    



class FeeStructureByClassroomView(APIView):
    def post(self, request):
        # Added school_id validation
        debug_log("data",request.data)
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        standard = request.data.get('standard')
        if not standard:
            return Response({"message": "standard is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            fee_structure = FeeStructure.objects.get(standard=standard)
        except FeeStructure.DoesNotExist:
            return Response({"message": "Fee structure not found for the given classroom."}, status=status.HTTP_404_NOT_FOUND)

        serializer = FeeStructureSerializer(fee_structure)
        return Response({
            "message": "Fee structure retrieved successfully.",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


class FeeStructureRetrieveAllView(APIView):
    def post(self, request, *args, **kwargs):
        # Added school_id validation
        school_id = request.data.get("school")
        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)

        fee_structures = FeeStructure.objects.filter(school_id=school_id)
        if not fee_structures.exists():
            return Response({
                "message": "No fee structures found."
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = FeeStructureSerializer(fee_structures, many=True)
        return Response({
            "message": "All fee structures retrieved successfully.",
            "data": serializer.data
        }, status=status.HTTP_200_OK)



class RetrieveFeeRecordsBySchoolAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')

        if not school_id:
            return Response({"error": "school_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid school_id"}, status=status.HTTP_404_NOT_FOUND)

        fee_records = FeeRecordDetail.objects.filter(school=school)
        serializer = FeeRecordDetailSerializer2(fee_records, many=True)
        return Response({"data": serializer.data}, status=status.HTTP_200_OK)



# ////////////////////////////////////////////////////////////////



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import FeeInstallment, FeeRecordDetail
from .serializers import FeeInstallmentSerializer
from school_profile.models import schoolDetails
from student_profile.models import StudentProfile

# Create Installment
class CreateFeeInstallmentView(APIView):
    def post(self, request):
        serializer = FeeInstallmentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Installment created successfully', 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# Update Installment by transaction_id
class UpdateFeeInstallmentView(APIView):
    def post(self, request):
        transaction_id = request.data.get('transaction_id')
        if not transaction_id:
            return Response({'error': 'transaction_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            installment = FeeInstallment.objects.get(transaction_id__iexact=transaction_id.strip(), **({'school_id': request.data['school']} if request.data.get('school') else {}))
        except FeeInstallment.DoesNotExist:
            return Response({'error': 'Installment not found'}, status=status.HTTP_404_NOT_FOUND)
        except FeeInstallment.MultipleObjectsReturned:
            return Response({'error': 'Duplicate transaction ID. Reconcile existing payments or specify the school.'}, status=status.HTTP_409_CONFLICT)

        serializer = FeeInstallmentSerializer(installment, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Installment updated', 'data': serializer.data}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# Retrieve Single Installment by transaction_id
class RetrieveFeeInstallmentView(APIView):
    def post(self, request):
        transaction_id = request.data.get('transaction_id')
        if not transaction_id:
            return Response({'error': 'transaction_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            installment = FeeInstallment.objects.get(transaction_id__iexact=transaction_id.strip(), **({'school_id': request.data['school']} if request.data.get('school') else {}))
            serializer = FeeInstallmentSerializer(installment)
            return Response({'data': serializer.data}, status=status.HTTP_200_OK)
        except FeeInstallment.DoesNotExist:
            return Response({'error': 'Installment not found'}, status=status.HTTP_404_NOT_FOUND)
        except FeeInstallment.MultipleObjectsReturned:
            return Response({'error': 'Duplicate transaction ID. Reconcile existing payments or specify the school.'}, status=status.HTTP_409_CONFLICT)

# Retrieve all installments by school_code
class RetrieveAllInstallmentsBySchoolCodeView(APIView):
    def post(self, request):
        school_code = request.data.get('school_code')
        if not school_code:
            return Response({'error': 'school_code is required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            school = schoolDetails.objects.get(code=school_code)
        except schoolDetails.DoesNotExist:
            return Response({'error': 'School not found'}, status=status.HTTP_404_NOT_FOUND)

        installments = FeeInstallment.objects.filter(school=school).order_by('-paid_on')
        serializer = FeeInstallmentSerializer(installments, many=True)
        return Response({'data': serializer.data}, status=status.HTTP_200_OK)
