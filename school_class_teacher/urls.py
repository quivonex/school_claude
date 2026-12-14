from django.urls import path
from . import views

urlpatterns = [
    path('teacher_create/',views.TeacherProfileCreateView.as_view(), name='teacher_create'),
    path('teacher_retrieve/',views.TeacherProfileRetrieveView.as_view(), name='teacher_retrieve'),
    path('teacher_update/',views.TeacherProfileUpdateView.as_view(), name='teacher_update'),
    path('teacher_delete/',views.TeacherProfileDeleteView.as_view(), name='teacher_delete'),
    path('teacher_document_upload/',views.TeacherDocumentUploadView.as_view(), name='teacher_document_upload'),
    path('teacher_document_retrieve/',views.TeacherDocumentRetrieveView.as_view(), name='teacher_document_retrieve'),
    path('admin/teachers/list/',views.SchoolAdminTeacherListView.as_view(),name='school-admin-teacher-list'),# 

    path("teachers-by-school/",views.TeacherProfileListBySchoolView.as_view(), name="teachers-by-school"),
    path('teacher_login/',views.TeacherLoginView.as_view(), name='teacher_login'),
    path('Student_login/',views.StudentLoginView.as_view(), name='Student_login'),
    
    path('Teacher/filter/', views.TeacherFilterView.as_view()),

    path('retrieveAll_teacher_name/',views.TeacherListBySchoolView.as_view(), name='teachers-by-school'),
    path('School_retrieveAll_teacher_name/',views.TeacherListAllBySchoolView.as_view(), name='teachers-by-school'),

    path('teacher_payment/create/',views.teacher_paymentCreateView.as_view(), name='teacher_payment-create'),
    path('teacher_payment/retrieve/',views.teacher_paymentRetrieveView.as_view(), name='teacher_payment-retrieve'),
    path('teacher_payment/update/',views.teacher_paymentUpdateView.as_view(), name='teacher_payment-update'),
    path('teacher_payment/delete/',views.teacher_paymentDeleteView.as_view(), name='teacher_payment-delete'),


    path('teacher_payment_report/create/',views.teacher_payment_report.as_view(), name='teacher_payment-create'),
    path('teacher_report/create/',views.TeacherPaymentPDFView.as_view(), name='teacher_payment-create'),


    # Batch 4: teacher year rollover + leave history
    path('year_rollover/', views.TeacherYearRolloverView.as_view()),
    path('leave_history/', views.TeacherLeaveHistoryView.as_view()),
]
