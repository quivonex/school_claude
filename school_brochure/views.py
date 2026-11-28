import secrets
from django.db.models import F
from accounts.utils import SettingsScopedThrottle
from school_attendance.utils import debug_log, safe_error  # batch 5
from accounts.utils import is_admin
from rest_framework.permissions import AllowAny
from accounts.utils import OptionalJWTAuthentication
from django.forms import ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from school_profile.models import schoolDetails
from school_profile.filters import apply_filters
from .models import AdmissionBrochure
from .serializers import AdmissionBrochureSerializer, PaymentSerializer

from django.conf import settings
from django.core.mail import EmailMessage
import os
def send_email_with_attachment(subject, message, recipient_list, attachment_path=None):
    try:
        email = EmailMessage(
            subject=subject,
            body=message,
            from_email=settings.EMAIL_HOST_USER,
            to=recipient_list,
        )
        if attachment_path and os.path.exists(attachment_path):
            email.attach_file(attachment_path)
        email.send()
        debug_log("Email sent successfully.")
    except Exception as e:
        debug_log(f"Failed to send email: {e}")
        raise


# ✅ API for Student to Submit Admission Brochure
class AdmissionBrochureView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        debug_log("broucher data",request.data)
        school_id = request.data.get("school_id")

        if not school_id:
            return Response({"error": "School ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school_instance = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid School ID"}, status=status.HTTP_404_NOT_FOUND)


        # contact_number = request.data.get("contact_number")

        # # Check if a brochure with the same contact_number already exists
        # if AdmissionBrochure.objects.filter(contact_number=contact_number).exists():
        #     return Response(
        #         {
        #             "message": "An admission application with this contact number already exists.",
        #             "status": "error",
        #             "data": None
        #         },
        #         status=status.HTTP_400_BAD_REQUEST,
        #     )

        serializer = AdmissionBrochureSerializer(data=request.data, context={"request": request})

        if serializer.is_valid():
            brochure = serializer.save()
            return Response(
                {
                    "message": "Admission brochure submitted successfully. Waiting for admin approval.",
                    "status": "success",
                    "data": [
                        {
                            "brochure_id": brochure.brochure_id,  # Unique brochure ID
                            "Note": "Use this brochure_id to get future notifications.",
                            "brochure_details": serializer.data,  # Full brochure data
                        }
                    ],
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            {
                "message": "Invalid data. Please check the provided details.",
                "status": "error",
                "data": [serializer.errors],  # Errors in an array format
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    
    

# ✅ API for Admin to Fetch Pending Requests (Now POST instead of GET)
class PendingRequestsView(APIView):
    def post(self, request):  # 🔹 Changed from GET to POST
        pending_requests = AdmissionBrochure.objects.filter(status="Pending")

        if not pending_requests.exists():
            return Response(
                {
                    "message": "No pending admission requests.",
                    "status": "success",
                    "data": []
                },
                status=status.HTTP_200_OK
            )

        serializer = AdmissionBrochureSerializer(pending_requests, many=True, context={"request": request})
        return Response(
            {
                "message": "Pending admission requests retrieved successfully.",
                "status": "success",
                "data": serializer.data
            },
            status=status.HTTP_200_OK
        )

# ✅ API for Admin to Approve/Reject a Brochure Request
# class AdminApprovalView(APIView):
#     def post(self, request):
#         brochure_id = request.data.get("brochure_id")
#         action = request.data.get("action")  # "approve" or "reject"
#         rejection_reason = request.data.get("rejection_reason", "").strip()

#         if action not in ["approve", "reject"]:
#             return Response(
#                 {"error": "Invalid action. Allowed values: 'approve' or 'reject'."},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         if not brochure_id:
#             return Response(
#                 {"error": "Brochure ID is required."},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         try:
#             brochure = AdmissionBrochure.objects.get(id=brochure_id)

#             if action == "approve":
#                 brochure.status = "Approved"
#                 brochure.rejection_reason = None  # Clear previous rejection reason
#                 brochure.save()
#                 return Response(
#                     {"message": "Brochure approved successfully."},
#                     status=status.HTTP_200_OK,
#                 )

#             elif action == "reject":
#                 if not rejection_reason:
#                     return Response(
#                         {"error": "Rejection reason is required when rejecting an application."},
#                         status=status.HTTP_400_BAD_REQUEST,
#                     )

#                 brochure.status = "Rejected"
#                 brochure.rejection_reason = rejection_reason
#                 brochure.save()
#                 return Response(
#                     {"message": "Brochure rejected successfully."},
#                     status=status.HTTP_200_OK,
#                 )

#         except AdmissionBrochure.DoesNotExist:
#             return Response({"error": "Brochure not found."}, status=status.HTTP_404_NOT_FOUND)


class AdminApprovalView(APIView):
    def post(self, request):
        id = request.data.get("id")
        action = request.data.get("action")  # "approve" or "reject"
        rejection_reason = request.data.get("rejection_reason", "")
        if rejection_reason:
            rejection_reason.strip()
            rejection_reason=rejection_reason
            

        debug_log("data",request.data)
        if not id:
            return Response(
                {
                    "message": "ID is required.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        recipient_list=[]
        if action not in ["approve", "reject"]:
            return Response(
                {
                    "message": "Invalid action. Allowed values: 'approve' or 'reject'.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # brochure_id = str(brochure_id)
        # Determine whether brochure_id is numeric or a string code
        try:
            if id:  # If brochure000001 format
                
                brochure = AdmissionBrochure.objects.get(id=id)
                
            # else:
            #     brochure = AdmissionBrochure.objects.get(brochure_id=int(brochure_id))  # Ensure numeric conversion
            #     print("2",brochure_id)
        except ValueError:
            return Response(
                {
                    "message": "Invalid  ID format.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AdmissionBrochure.DoesNotExist:
            return Response(
                {
                    "message": "Brochure not found.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Handle approval and rejection logic
        if action == "approve":
            brochure.status = "Approved"
            brochure.rejection_reason = None  # Clear previous rejection reason
            brochure.save()

            recipient_list.append(brochure.email)
            subject='Your Broucher Status'
            message=f'Your Broucher Status {action}'
            if recipient_list:
                    send_email_with_attachment(subject, message, recipient_list)
            return Response(
                {
                    "message": "Brochure approved successfully.",
                    "status": "success",
                    "data": {
                        "brochure_id": brochure.brochure_id,
                        "status": brochure.status,
                        "rejection_reason": brochure.rejection_reason,
                    },
                },
                status=status.HTTP_200_OK,
            )

        elif action == "reject":
            if not rejection_reason:
                return Response(
                    {
                        "message": "Rejection reason is required when rejecting an application.",
                        "status": "error",
                        "data": None,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            brochure.status = "Rejected"
            brochure.rejection_reason = rejection_reason
            brochure.save()
            return Response(
                {
                    "message": "Brochure rejected successfully.",
                    "status": "success",
                    "data": {
                        "brochure_id": brochure.brochure_id,
                        "status": brochure.status,
                        "rejection_reason": brochure.rejection_reason,
                    },
                },
                status=status.HTTP_200_OK,
            )



class AdminApprovalListView(APIView):
    def post(self, request):
        ids = request.data.get("ids", [])  # Expecting a list of IDs
        action = request.data.get("action")  # "approve" or "reject"
        rejection_reason = request.data.get("rejection_reason", "").strip()

        debug_log(" request.data", request.data)
        if not ids or not isinstance(ids, list):
            return Response(
                {
                    "message": "A list of brochure IDs is required.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if action not in ["approve", "reject"]:
            return Response(
                {
                    "message": "Invalid action. Allowed values: 'approve' or 'reject'.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if action == "reject" and not rejection_reason:
            return Response(
                {
                    "message": "Rejection reason is required when rejecting applications.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = []
        recipient_list = []

        for brochure_id in ids:
            try:
                brochure = AdmissionBrochure.objects.get(id=brochure_id)
            except (ValueError, AdmissionBrochure.DoesNotExist):
                results.append({
                    "id": brochure_id,
                    "status": "error",
                    "message": "Invalid or not found"
                })
                continue

            if action == "approve":
                brochure.status = "Approved"
                brochure.rejection_reason = None
                recipient_list.append(brochure.email)
            else:
                brochure.status = "Rejected"
                brochure.rejection_reason = rejection_reason

            brochure.save()

            results.append({
                "id": brochure.id,
                "brochure_id": brochure.brochure_id,
                "status": brochure.status,
                "rejection_reason": brochure.rejection_reason,
            })

            if action == "approve" and recipient_list:
                subject = 'Your Brochure Status'
                message = f'Your Brochure has been approved.'
                send_email_with_attachment(subject, message, recipient_list)
                
            if action == "reject" and rejection_reason and recipient_list:
                subject = 'Your Brochure Status'
                message = f'Your Brochure has been rejectet. For reason {rejection_reason}'
                send_email_with_attachment(subject, message, recipient_list)

        return Response(
            {
                "message": f"Brochures {action}d successfully.",
                "status": "success",
                "data": results,
            },
            status=status.HTTP_200_OK,
        )



# ✅ API for Parents to Check Brochure Status
class ParentBrochureStatusView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        brochure_id = request.data.get("brochure_id")

        if not brochure_id:
            return Response(
                {
                    "message": "Brochure ID is required to check status.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            # Check if brochure_id is in string format like "brochure000001" or numeric
            if isinstance(brochure_id, str) and brochure_id.startswith("brochure"):
                brochure = AdmissionBrochure.objects.get(brochure_id=brochure_id)
            else:
                brochure = AdmissionBrochure.objects.get(id=int(brochure_id))  # Handle integer ID lookup

            serializer = AdmissionBrochureSerializer(brochure, context={"request": request})

            return Response(
                {
                    "message": "Brochure status fetched successfully.",
                    "status": "success",
                    "data": serializer.data,
                },
                status=status.HTTP_200_OK,
            )

        except ValueError:
            return Response(
                {
                    "message": "Invalid brochure ID format.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AdmissionBrochure.DoesNotExist:
            return Response(
                {
                    "message": "No brochure found with the given ID.",
                    "status": "error",
                    "data": None,
                },
                status=status.HTTP_404_NOT_FOUND,
            )

# ✅ API for Fetching Brochure by Contact Number
class GetBrochureByContactView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        contact_number = request.data.get("contact_number")

        if not contact_number:
            return Response(
                {
                    "message": "Contact number is required.",
                    "status": "error",
                    "data": None
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        brochures = AdmissionBrochure.objects.filter(contact_number=contact_number)

        if not brochures.exists():
            return Response(
                {
                    "message": "No admission application found for this contact number.",
                    "status": "error",
                    "data": []
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Extract only brochure_id from the queryset
        brochure_ids = list(brochures.values_list("brochure_id", flat=True))

        return Response(
            {
                "message": "Admission applications retrieved successfully.",
                "status": "success",
                "data": brochure_ids
            },
            status=status.HTTP_200_OK,
        )



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import AdmissionBrochure
from .serializers import AdmissionBrochureSerializer

class AdmissionBrochureListView(APIView):
    def post(self, request):
        # print("Request Data:", request.data)

        school_id= request.data.get("school_id")
        debug_log("school_id",school_id)
        brochures = AdmissionBrochure.objects.filter(school_id_id=school_id,is_active=True)
        serializer = AdmissionBrochureSerializer(brochures, many=True)
        return Response(
            {
                "message": "Admission applications retrieved successfully.",
                "status": "success",
                "data": serializer.data
            },
            status=status.HTTP_200_OK,
        )



class AdmissionBrochureRetrieveView(APIView):
    def post(self, request, *args, **kwargs):
        brochure_id = request.data.get("id")

        if not brochure_id:
            return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            brochure = AdmissionBrochure.objects.get(id=brochure_id, is_active=True)
        except AdmissionBrochure.DoesNotExist:
            return Response({"error": "Admission brochure not found or is inactive."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdmissionBrochureSerializer(brochure,context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdmissionBrochureUpdateView(APIView):
    def post(self, request, *args, **kwargs):
        brochure_id = request.data.get("id")

        if not brochure_id:
            return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            brochure = AdmissionBrochure.objects.get(id=brochure_id, is_active=True)
        except AdmissionBrochure.DoesNotExist:
            return Response({"error": "Admission brochure not found or is inactive."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AdmissionBrochureSerializer(brochure, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save(updated_by=request.user if request.user.is_authenticated else None)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SoftDeleteAdmissionBrochure(APIView):
    def post(self, request):
        category_id = request.data.get('id')
        try:
            Admission_Brochure = AdmissionBrochure.objects.get(id=category_id, is_active=True)
            Admission_Brochure.is_active = False
            Admission_Brochure.save()
            return Response({'message': 'AdmissionBrochure soft deleted'})
        except AdmissionBrochure.DoesNotExist:
            return Response({'error': 'AdmissionBrochure not found'}, status=status.HTTP_404_NOT_FOUND)




class AdmissionBrochureFilterView(APIView): 
    def post(self, request, *args, **kwargs):
        try:
            # Extract filters from the request body
            filters = request.data.get("filters", {})
           

            if not isinstance(filters, dict):
                raise ValidationError("Filters must be a dictionary.")

            # Apply dynamic filters
            queryset = apply_filters(AdmissionBrochure, filters)
            debug_log("Result Count:", queryset.count())

            # Serialize the filtered data
            serializer = AdmissionBrochureSerializer(queryset, many=True)
            return Response({"success": True, "data": serializer.data}, status=200)

        except Exception as e:
            return Response({"success": False, "error": safe_error(e)}, status=400)

# ///////////////////////////////////////////////////////////////////////////////////////

from .models import Payment

class CreatePaymentAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        # Batch 3: only an admin may mark a payment Completed (parents can still submit payments)
        if str(request.data.get('payment_status', '')).strip().lower() == 'completed' and not is_admin(request):
            return Response({"error": "Only an admin can mark a payment as Completed."},
                            status=status.HTTP_403_FORBIDDEN)
        school_id = request.data.get('school_id')
        broucher = request.data.get('broucher')
        if not school_id:
            return Response({"error": "school_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid school_id"}, status=status.HTTP_404_NOT_FOUND)

        data = request.data.copy()
        data['school'] = school.id

       
        serializer = PaymentSerializer(data=data)
        if serializer.is_valid():
            serializer.save()

            if broucher:
                broucher_data = AdmissionBrochure.objects.get(brochure_id=broucher)
                broucher_data.payment=serializer.data['id']
                broucher_data.save()  # 🔴 this is essential
            return Response({"message": "Payment created", "data": serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)




class UpdatePaymentAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        # Batch 3: only an admin may mark a payment Completed (parents can still submit payments)
        if str(request.data.get('payment_status', '')).strip().lower() == 'completed' and not is_admin(request):
            return Response({"error": "Only an admin can mark a payment as Completed."},
                            status=status.HTTP_403_FORBIDDEN)
        school_id = request.data.get('school')
        payment_id = request.data.get('id')
        broucher = request.data.get('broucher')
        payment_status = request.data.get('payment_status')
        if not school_id or not payment_id:
            return Response({"error": "Both 'school_id' and 'id' are required"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if school exists
        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid school_id"}, status=status.HTTP_404_NOT_FOUND)

        # Get payment linked to the school
        try:
            payment = Payment.objects.get(id=payment_id, school=school)
        except Payment.DoesNotExist:
            return Response({"error": "Payment not found for this school"}, status=status.HTTP_404_NOT_FOUND)

        # Update payment
        serializer = PaymentSerializer(payment, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()

            if broucher and payment_status=='Completed':
                broucher_data = AdmissionBrochure.objects.get(brochure_id=broucher)
                broucher_data.is_paydone=True
                broucher_data.payment=serializer.data['id']
                broucher_data.save()  # 🔴 this is essential
            return Response({"message": "Payment updated", "data": serializer.data}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UpdatePaymentListAPIView(APIView):
    def post(self, request):
        payments_data = request.data.get("payments", [])  # expecting a list of dicts

        debug_log("request",request.data)
        debug_log("payments_data",payments_data)
        if not isinstance(payments_data, list) or not payments_data:
            return Response(
                {"status": "error", "message": "A non-empty list of payments is required under 'payments'.", "data": None},
                status=status.HTTP_400_BAD_REQUEST
            )

        response_data = []
        errors = []

        for index, payment_data in enumerate(payments_data):
            # school_id = payment_data.get("school")
            payment_id = payment_data.get("id")
            # broucher_id = payment_data.get("broucher")
            payment_status = payment_data.get("payment_status")

            if  not payment_id:
                errors.append({
                    "index": index,
                    "message": "Missing 'id'.",
                    "data": payment_data
                })
                continue

            try:
                payment = Payment.objects.get(id=payment_id)
                broucher_id=payment.broucher
            except Payment.DoesNotExist:
                errors.append({
                    "index": index,
                    "message": "Payment not found for the given school.",
                    "data": payment_data
                })
                continue

            # Update payment
            serializer = PaymentSerializer(payment, data=payment_data, partial=True)
            if serializer.is_valid():
                serializer.save()

                # Update related brochure if applicable
                if broucher_id and payment_status == "Completed":
                    try:
                        brochure = AdmissionBrochure.objects.get(brochure_id=broucher_id)
                        brochure.is_paydone = True
                        brochure.payment = serializer.data['id']
                        brochure.save()
                    except AdmissionBrochure.DoesNotExist:
                        errors.append({
                            "index": index,
                            "message": f"Brochure '{broucher_id}' not found.",
                            "data": payment_data
                        })

                response_data.append(serializer.data)
            else:
                errors.append({
                    "index": index,
                    "message": "Validation failed.",
                    "data": serializer.errors
                })


        if len(response_data) == 0:
                    return Response({
                        "status": "error",
                        "message": "No payments were updated successfully.",
                        "data": None,
                        "errors": errors
                    }, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "status": "success" if not errors else "partial_success",
            "message": "Payment updates processed.",
            "data": response_data,
            "errors": errors if errors else None
        }, status=status.HTTP_200_OK)


        # return Response({
        #     "status": "success" if not errors else "partial_success",
        #     "message": "Payment updates processed.",
        #     "data": response_data,
        #     "errors": errors if errors else None
        # }, status=status.HTTP_200_OK)



class RetrievePaymentByIdAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
        payment_id = request.data.get('id')

        if not school_id or not payment_id:
            return Response({"error": "Both 'school_id' and 'id' are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid school_id"}, status=status.HTTP_404_NOT_FOUND)

        try:
            payment = Payment.objects.get(id=payment_id, school=school)
            serializer = PaymentSerializer(payment)
            return Response({"data": serializer.data}, status=status.HTTP_200_OK)
        except Payment.DoesNotExist:
            return Response({"error": "Payment not found for this school"}, status=status.HTTP_404_NOT_FOUND)



# class RetrievePaymentByBroucherdAPIView(APIView):
#     def post(self, request):
#         school_id = request.data.get('school')
#         payment_id = request.data.get('id')

#         if not school_id or not payment_id:
#             return Response({"error": "Both 'school_id' and 'id' are required"}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             school = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "Invalid school_id"}, status=status.HTTP_404_NOT_FOUND)

#         try:
#             payment = Payment.objects.get(id=payment_id, school=school)
#             serializer = PaymentSerializer(payment)
#             return Response({"data": serializer.data}, status=status.HTTP_200_OK)
#         except Payment.DoesNotExist:
#             return Response({"error": "Payment not found for this school"}, status=status.HTTP_404_NOT_FOUND)



class RetrievePayByBroucherIdAPIView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        school_id = request.data.get('school')
        broucher = request.data.get('broucher')

        if not school_id or not broucher:
            return Response({"error": "Both 'school_id' and 'broucher id' are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "Invalid school_id"}, status=status.HTTP_404_NOT_FOUND)

        try:
            payment = Payment.objects.get(broucher=broucher, school=school)
            serializer = PaymentSerializer(payment)
            return Response({"data": serializer.data}, status=status.HTTP_200_OK)
        except Payment.DoesNotExist:
            return Response({"error": "Payment not found for this school"}, status=status.HTTP_404_NOT_FOUND)



class RetrieveAllPaymentsAPIView(APIView):
    def post(self, request):
        school_id = request.data.get('school')
     
        if not school_id:
            return Response({"error": "school_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        if not schoolDetails.objects.filter(id=school_id).exists():
            return Response({"error": "Invalid school_id"}, status=status.HTTP_404_NOT_FOUND)

        payments = Payment.objects.filter(school_id=school_id)
        serializer = PaymentSerializer(payments, many=True)
        return Response({"data": serializer.data}, status=status.HTTP_200_OK)






# /////////////////////////////////////////////////////////////////////////////////////////////


from rest_framework.views import APIView
from rest_framework.response import Response
from datetime import timedelta
from rest_framework import status
from .models import EmailOTP
from django.utils import timezone
from django.core.mail import send_mail
import random

def check_email_otp(email, otp):
    """Batch 5: latest unverified code for the e-mail; wrong tries are counted (max OTP_MAX_ATTEMPTS)."""
    latest = EmailOTP.objects.filter(email=email, is_verified=False).order_by('-created_at', '-id').first()
    if latest is None or latest.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise EmailOTP.DoesNotExist('Invalid OTP')
    if not secrets.compare_digest(str(latest.otp), str(otp or '').strip()):
        EmailOTP.objects.filter(pk=latest.pk).update(attempts=F('attempts') + 1)
        raise EmailOTP.DoesNotExist('Invalid OTP')
    return latest


class SendOTPView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]
    throttle_classes = [SettingsScopedThrottle]  # batch 5
    throttle_scope = 'otp'

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({'error': 'Email is required'}, status=400)

        recipient_list = []
        recipient_list.append(email)
        # Batch 5: at most OTP_MAX_PER_HOUR codes per e-mail per hour; older codes stop working
        since = timezone.now() - timedelta(hours=1)
        if EmailOTP.objects.filter(email=email, created_at__gte=since).count() >= settings.OTP_MAX_PER_HOUR:
            return Response({'error': 'Too many OTP requests. Try again later.'}, status=429)
        EmailOTP.objects.filter(email=email, created_at__lt=since).delete()
        EmailOTP.objects.filter(email=email, is_verified=False).update(attempts=settings.OTP_MAX_ATTEMPTS)

        # Create new OTP (secure random)
        otp = f"{secrets.randbelow(10 ** 6):06d}"
        EmailOTP.objects.create(email=email, otp=otp, is_verified=False)

        subject='Your OTP Code'
        message=f'Your OTP code is {otp}'
        if recipient_list:
                    send_email_with_attachment(subject, message, recipient_list)
        # send_mail(
        #     subject='Your OTP Code',
        #     message=f'Your OTP code is {otp}',
        #     from_email='yourgmail@gmail.com',
        #     recipient_list=[email],
        #     fail_silently=False,
        # )

        return Response({'message': 'OTP sent successfully'})

# class VerifyOTPView(APIView):
#     def post(self, request):
#         email = request.data.get('email')
#         otp = request.data.get('otp')
#         print("otp",otp)
#         try:
#             otp_obj = EmailOTP.objects.get(email=email, otp=otp, is_verified=False)

#             # Check expiry (5 minutes)
#             now = timezone.now()
#             if now - otp_obj.created_at > timedelta(minutes=5):
#                 return Response({'error': 'OTP expired'}, status=status.HTTP_400_BAD_REQUEST)

#             # If valid and not expired
#             otp_obj.is_verified = True
#             otp_obj.save()
#             return Response({'message': 'OTP verified successfully'})

#         except EmailOTP.DoesNotExist:
#             return Response({'error': 'Invalid OTP'}, status=status.HTTP_400_BAD_REQUEST)


from .models import AdmissionBrochure
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from datetime import timedelta

class VerifyOTPView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]
    throttle_classes = [SettingsScopedThrottle]  # batch 5
    throttle_scope = 'otp'

    def post(self, request):
        email = request.data.get('email')
        otp = request.data.get('otp')
        debug_log("otp", otp)

        try:
            otp_obj = check_email_otp(email, otp)  # batch 5: max OTP_MAX_ATTEMPTS wrong tries

            # Check expiry (5 minutes)
            now = timezone.now()
            if now - otp_obj.created_at > timedelta(minutes=5):
                return Response({'error': 'OTP expired'}, status=status.HTTP_400_BAD_REQUEST)

            # Mark OTP as verified
            otp_obj.is_verified = True
            otp_obj.save()

            # ✅ Fetch all brochures with this email
            brochures = AdmissionBrochure.objects.filter(email=email,is_active=True,flag=True)
            # brochures = AdmissionBrochure.objects.filter(school_id_id=school_id,is_active=True)
           
            if brochures.exists():
                serializer = AdmissionBrochureSerializer(brochures, many=True)
                # brochure_data = [
                #     {
                #         "id": b.id,
                #         "first_name": b.first_name,
                #         "last_name": b.last_name,
                #         "class_applying_for": b.class_applying_for,
                #         "status": b.status,
                #         "brochure_id": b.brochure_id,
                #         # Add more fields if needed
                #     }
                #     for b in brochures
                # ]
                return Response({
                    'message': 'OTP verified successfully',
                    'brochures': serializer.data
                })
            else:
                return Response({'message': 'OTP verified, but no brochures found for this email'}, status=status.HTTP_200_OK)

        except EmailOTP.DoesNotExist:
            return Response({'error': 'Invalid OTP'}, status=status.HTTP_400_BAD_REQUEST)




# /////////////////////////////////////////////////////////////////////////////////////////////////

from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from .models import pf_deductionDetails
from .serializers import pf_deductionDetailsSerializer



class pf_deductionCreateView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        serializer = pf_deductionDetailsSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'msg': 'pf_deduction created successfully.',
                    'status': 'success',
                    'data': [serializer.data],
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(
            {
                'msg': 'Failed to create pf_deduction.',
                'status': 'error',
                'errors': [serializer.errors],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class pf_deductionRetrieveView(APIView):
    def post(self, request):
        try:
            id = request.data.get("id")
            pf_deduction = pf_deductionDetails.objects.get(id=id)
        except pf_deductionDetails.DoesNotExist:
            return Response(
                {
                    'msg': 'pf_deduction not found.',
                    'status': 'error',
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = pf_deductionDetailsSerializer(pf_deduction, context={'request': request})
        return Response(
            {
                'msg': 'pf_deduction retrieved successfully.',
                'status': 'success',
                'data': [serializer.data],
            },
            status=status.HTTP_200_OK,
        )
    

class pf_deductionUpdateView(APIView):
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def post(self, request):
        try:
            id = request.data.get("id")
            pf_deduction = pf_deductionDetails.objects.get(id=id)
        except pf_deductionDetails.DoesNotExist:
            return Response(
                {
                    'msg': 'pf_deduction not found.',
                    'status': 'error',
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = pf_deductionDetailsSerializer(pf_deduction, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'msg': 'pf_deduction updated successfully.',
                    'status': 'success',
                    'data': [serializer.data],
                },
                status=status.HTTP_200_OK,
            )
        return Response(
            {
                'msg': 'Failed to update pf_deduction.',
                'status': 'error',
                'errors': [serializer.errors],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
class pf_deductionDeleteView(APIView):
    def post(self, request):
        pf_deduction_id = request.data.get("id")  # Get ID from request body
        if not pf_deduction_id:
            return Response(
                {'msg': 'ID is required to delete pf_deduction.', 'status': 'error'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            pf_deduction = pf_deductionDetails.objects.get(pk=pf_deduction_id)
            pf_deduction.delete()
            return Response(
                {'msg': 'pf_deduction deleted successfully.', 'status': 'success'},
                status=status.HTTP_200_OK
            )
        except pf_deductionDetails.DoesNotExist:
            return Response(
                {'msg': 'pf_deduction not found.', 'status': 'error'},
                status=status.HTTP_404_NOT_FOUND
            )



from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import JSONParser
from rest_framework import status
from django.http import HttpResponse
# from .models import School
import qrcode
from io import BytesIO

# class GenerateSchoolUPIQRView(APIView):
#     parser_classes = [JSONParser]

#     def post(self, request, *args, **kwargs):
#         school_id = request.data.get('school_id')
#         if not school_id:
#             return Response({"error": "school_id is required."}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             school = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "School not found."}, status=status.HTTP_404_NOT_FOUND)

#         if not school.upi_id:
#             return Response({"error": "UPI ID not available for this school."}, status=status.HTTP_400_BAD_REQUEST)

#         upi_url = f"upi://pay?pa={school.upi_id}&pn={school.school_name}"
#         qr = qrcode.make(upi_url)

#         buffer = BytesIO()
#         qr.save(buffer, format="PNG")
#         buffer.seek(0)

#         return HttpResponse(buffer, content_type="image/png")

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import JSONParser
from rest_framework import status
from django.http import HttpResponse
from io import BytesIO
import qrcode
# from .models import schoolDetails  # adjust import based on your app structure

class GenerateSchoolUPIQRView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    parser_classes = [JSONParser]

    def post(self, request, *args, **kwargs):
        school_id = request.data.get('school_id')
        amount = request.data.get('amount')  # Optional

        if not school_id:
            return Response({"error": "school_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            school = schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response({"error": "School not found."}, status=status.HTTP_404_NOT_FOUND)

        if not school.upi_id:
            return Response({"error": "UPI ID not available for this school."}, status=status.HTTP_400_BAD_REQUEST)

        # Build UPI URL
        upi_url = f"upi://pay?pa={school.upi_id}&pn={school.school_name}"
        if amount:
            upi_url += f"&am={amount}"

        qr = qrcode.make(upi_url)

        buffer = BytesIO()
        qr.save(buffer, format="PNG")
        buffer.seek(0)

        return HttpResponse(buffer, content_type="image/png")



# /////////////////////////////////////////////////////////////////////////////////////////////

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import BrochureFee
from .serializers import BrochureFeeSerializer

# # ✅ Create BrochureFee
# class BrochureFeeCreateView(APIView):
#     def post(self, request):
#         serializer = BrochureFeeSerializer(data=request.data)
#         print("data in fees",request.data)
#         school_id = request.data.get('school')
#         if not school_id:
#             return Response({"error": "school_id is required."}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             school = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "School not found."}, status=status.HTTP_404_NOT_FOUND)
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data, status=status.HTTP_201_CREATED)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# # ✅ Update BrochureFee
# class BrochureFeeUpdateView(APIView):
#     def post(self, request):
#         brochure_fee_id = request.data.get('id')
#         school_id = request.data.get('school')
#         if not school_id:
#             return Response({"error": "school_id is required."}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             school = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "School not found."}, status=status.HTTP_404_NOT_FOUND)
        
#         if not brochure_fee_id:
#             return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             brochure_fee = BrochureFee.objects.get(id=brochure_fee_id)
#         except BrochureFee.DoesNotExist:
#             return Response({"error": "BrochureFee not found"}, status=status.HTTP_404_NOT_FOUND)

#         serializer = BrochureFeeSerializer(brochure_fee, data=request.data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# # ✅ Retrieve Single BrochureFee by ID
# class BrochureFeeRetrieveView(APIView):
#     def post(self, request):
#         std = request.data.get('standard')
#         if not std:
#             return Response({"error": "ID is required"}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             brochure_fee = BrochureFee.objects.get(standard=std)
#         except BrochureFee.DoesNotExist:
#             return Response({"error": "BrochureFee not found"}, status=status.HTTP_404_NOT_FOUND)

#         serializer = BrochureFeeSerializer(brochure_fee)
#         return Response(serializer.data)


# # ✅ Retrieve All BrochureFees
# class BrochureFeeListView(APIView):
#     def post(self, request):
#         school_id = request.data.get('school')
#         if not school_id:
#             return Response({"error": "school_id is required."}, status=status.HTTP_400_BAD_REQUEST)

#         try:
#             school = schoolDetails.objects.get(id=school_id)
#         except schoolDetails.DoesNotExist:
#             return Response({"error": "School not found."}, status=status.HTTP_404_NOT_FOUND)
#         brochure_fees = BrochureFee.objects.all(school_id=school_id)
#         serializer = BrochureFeeSerializer(brochure_fees, many=True)
#         return Response(serializer.data)




class BrochureFeeCreateView(APIView):
    def post(self, request):
        serializer = BrochureFeeSerializer(data=request.data)
        school_id = request.data.get('school')

        if not school_id:
            return Response(
                {"status": "error", "message": "school_id is required.", "data": None},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response(
                {"status": "error", "message": "School not found.", "data": None},
                status=status.HTTP_404_NOT_FOUND
            )

        if serializer.is_valid():
            serializer.save()
            return Response(
                {"status": "success", "message": "Brochure fee created successfully.", "data": serializer.data},
                status=status.HTTP_201_CREATED
            )
        return Response(
            {"status": "error", "message": "Validation failed.", "data": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )


class BrochureFeeUpdateView(APIView):
    def post(self, request):
        brochure_fee_id = request.data.get('id')
        school_id = request.data.get('school')

        if not school_id:
            return Response(
                {"status": "error", "message": "school_id is required.", "data": None},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response(
                {"status": "error", "message": "School not found.", "data": None},
                status=status.HTTP_404_NOT_FOUND
            )

        if not brochure_fee_id:
            return Response(
                {"status": "error", "message": "ID is required.", "data": None},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            brochure_fee = BrochureFee.objects.get(id=brochure_fee_id)
        except BrochureFee.DoesNotExist:
            return Response(
                {"status": "error", "message": "BrochureFee not found.", "data": None},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = BrochureFeeSerializer(brochure_fee, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(
                {"status": "success", "message": "Brochure fee updated successfully.", "data": serializer.data},
                status=status.HTTP_200_OK
            )
        return Response(
            {"status": "error", "message": "Validation failed.", "data": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )


class BrochureFeeRetrieveStdView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        std = request.data.get('standard')

        if not std:
            return Response(
                {"status": "error", "message": "standard is required.", "data": None},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            brochure_fee = BrochureFee.objects.get(standard=std)
        except BrochureFee.DoesNotExist:
            return Response(
                {"status": "error", "message": "BrochureFee not found.", "data": None},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = BrochureFeeSerializer(brochure_fee)
        return Response(
            {"status": "success", "message": "Brochure fee retrieved successfully.", "data": serializer.data},
            status=status.HTTP_200_OK
        )



class BrochureFeeRetrieveIdView(APIView):
    # Public endpoint (no login needed) - see BATCH_2.md
    permission_classes = [AllowAny]
    authentication_classes = [OptionalJWTAuthentication]

    def post(self, request):
        id = request.data.get('id')

        if not id:
            return Response(
                {"status": "error", "message": "Id is required.", "data": None},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            brochure_fee = BrochureFee.objects.get(id=id)
        except BrochureFee.DoesNotExist:
            return Response(
                {"status": "error", "message": "BrochureFee not found.", "data": None},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = BrochureFeeSerializer(brochure_fee)
        return Response(
            {"status": "success", "message": "Brochure fee retrieved successfully.", "data": serializer.data},
            status=status.HTTP_200_OK
        )
    



class BrochureFeeListView(APIView):
    def post(self, request):
        school_id = request.data.get('school')

        if not school_id:
            return Response(
                {"status": "error", "message": "school_id is required.", "data": None},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            schoolDetails.objects.get(id=school_id)
        except schoolDetails.DoesNotExist:
            return Response(
                {"status": "error", "message": "School not found.", "data": None},
                status=status.HTTP_404_NOT_FOUND
            )

        brochure_fees = BrochureFee.objects.filter(school_id=school_id)
        serializer = BrochureFeeSerializer(brochure_fees, many=True)
        return Response(
            {"status": "success", "message": "Brochure fee list retrieved successfully.", "data": serializer.data},
            status=status.HTTP_200_OK
        )
