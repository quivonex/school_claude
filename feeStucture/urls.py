from django.urls import path
from . import views

urlpatterns = [
    path('fee-structure-create/', views.FeeStructureCreateView.as_view(), name='fee-structure-create'),
    path('fee-structure-retrieve/', views.FeeStructureByClassroomView.as_view(), name='fee-structure-retrieve'),
    path('fee-structure-retrieve-all/', views.FeeStructureRetrieveAllView.as_view(), name='fee-structure-retrieve-all'),
    path('update-fee-structure/', views.FeeStructureUpdateView.as_view(), name='update-fee-structure'),
    path('fee-structure-retrieve-id/', views.FeeStructureRetrieveByIdView.as_view()),
# FeeStructureRetrieveByIdView

    path('fee-record/auto-sync/', views.AutomaticFeeSyncAPIView.as_view(), name='fee-record-auto-sync'),
    path('fee-record/bulk-assign/', views.BulkFeeAssignAPIView.as_view(), name='fee-record-bulk-assign'),
    path('fee-record/create/', views.FeeRecordCreateAPIView.as_view(), name='fee-record-create'),
    path('fee-record/update/', views.UpdateFeeRecordView.as_view(), name='fee-record-update'),
    path('fee-record/retrieve_student/', views.FeeRecordRetrieveByStudentAPIView.as_view(), name='fee-record-retrieve'),
    path('fee-record/retrieveId/', views.FeeRecordDetailRetrieveByIdView.as_view(), name='fee-record-retrieve'),
    path('fee-record/retrieve-all/', views.RetrieveFeeRecordsBySchoolAPIView.as_view()),
    path('fee-records-pdf/', views.FeeRecordPDFAPIView.as_view(), name='student-fee-records'),  #pdf

# FeeRecordRetrieveByStudentAPIView
    path('installment/create/', views.CreateFeeInstallmentView.as_view()),
    path('installment/update/', views.UpdateFeeInstallmentView.as_view()),
    path('installment/get/', views.RetrieveFeeInstallmentView.as_view()),
    path('installment/all/', views.RetrieveAllInstallmentsBySchoolCodeView.as_view()),

    path('fee-history/',views.FeeRecordHistoryAPIView.as_view()),

]