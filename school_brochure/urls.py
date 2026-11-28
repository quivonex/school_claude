from django.urls import path
from .views import AdmissionBrochureFilterView,SoftDeleteAdmissionBrochure,AdmissionBrochureUpdateView,AdmissionBrochureRetrieveView,AdmissionBrochureListView,AdmissionBrochureView, AdminApprovalView, PendingRequestsView,ParentBrochureStatusView,GetBrochureByContactView
from . import views
urlpatterns = [
    
    path("create_brochure/", AdmissionBrochureView.as_view(), name="admission_brochure"),
    path("add_brochure_adm_approve/", AdminApprovalView.as_view(), name="admin_approval"),
    path("add_brochure_adm_approve_list/", views.AdminApprovalListView.as_view(), name="admin_approval_list"),
    path("add_brochure_adm_pending/", PendingRequestsView.as_view(), name="pending_requests"),  
    path("add_brochure_status/", ParentBrochureStatusView.as_view(), name="parent_brochure_status"),

    path("retrieve_brochure_id/", GetBrochureByContactView.as_view(), name="get_brochure_by_contact"),
    path("retrieve_brochure_all/", AdmissionBrochureListView.as_view()),

    path("retrieve_single/", AdmissionBrochureRetrieveView.as_view()),
    path("update_brochure/", AdmissionBrochureUpdateView.as_view()),
    path("brochure_filter/", AdmissionBrochureFilterView.as_view()),
    path("delete_brochure/", SoftDeleteAdmissionBrochure.as_view()),


    path("payment_retrieve_ID/", views.RetrievePaymentByIdAPIView.as_view()),
    path("payment_retrieve_BID/", views.RetrievePayByBroucherIdAPIView.as_view()),
    path("payment_create/", views.CreatePaymentAPIView.as_view()),
    path("payment_update", views.UpdatePaymentAPIView.as_view()),
    path("payment_update_list/", views.UpdatePaymentListAPIView.as_view()),
    path("payment_retrieveAll/", views.RetrieveAllPaymentsAPIView.as_view()),
# 
    path('school_qr/', views.GenerateSchoolUPIQRView.as_view(), name='school_upi_qr'),

    path('send-otp/', views.SendOTPView.as_view(), name='send-otp'),
    path('verify-otp/', views.VerifyOTPView.as_view(), name='verify-otp'),

    path('pf_deduction/create/', views.pf_deductionCreateView.as_view(), name='pf_deduction-create'),
    path('pf_deduction/retrieve/', views.pf_deductionRetrieveView.as_view(), name='pf_deduction-retrieve'),
    path('pf_deduction/update/', views.pf_deductionUpdateView.as_view(), name='pf_deduction-update'),
    path('pf_deduction/delete/', views.pf_deductionDeleteView.as_view(), name='pf_deduction-delete'),

    path("broucherFee_retrieve_ID/", views.BrochureFeeRetrieveIdView.as_view()),
    path("broucherFee_retrieve_std/", views.BrochureFeeRetrieveStdView.as_view()),
    path("broucherFee_create/", views.BrochureFeeCreateView.as_view()),
    path("broucherFee_update", views.BrochureFeeUpdateView.as_view()),
    path("broucherFee_retrieveAll/", views.BrochureFeeListView.as_view()),


    
]

