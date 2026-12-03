from django.urls import path
from . import views
urlpatterns = [
    path("student_profile_create/",views.StudentProfileCreateView.as_view(), name="student_profile_create"),
    path("student_retrieve/",views.StudentProfileRetrieveView.as_view(), name="student_retrieve"),
    path("student_prof_retrive/",views.StudentProfileRetrieve.as_view(), name="student_retrieve"),
    path("student_update/",views.UpdateStudentProfileAPIView.as_view(), name="student_update"),
    path("student_retrieveall/",views.RetrieveAllStudentsView.as_view(), name="student_update"),

    path("student_retrievebyGender/",views.StudentsByGenderAPIView.as_view()),
    path("student_filter/",views.StudentFilterView.as_view()),


    
    path("generate_student_qr/",views.GenerateStudentQRCodeView.as_view(), name="generate_student_qr"),
    path("generate_student_br/",views.GenerateStudentBarcodeView.as_view(), name="generate_student_qr"),
    
    # path('school/bar-chart/',views.StudentGenderBarChartView.as_view(), name='student-gender-bar-chart'),
    
    path("generate-roll-number/",views.GenerateRollNumberView.as_view(), name="generate-roll-number"),
    path("generate-bonafide/",views.BonafideCertificateView.as_view()),
    path("former_bonafide_filter/",views.FormerStdBonafideFilterView.as_view()),
    path("bonafide_filter/",views.BonafideEntryFilterView.as_view()),
    path('create-bonafide/', views.FormerStudentBonafideCreateView.as_view(), name='student-bonafide'),

    path("get_student_by_std_div/",views.StudentByStandardDivisionAPIView.as_view()),
    path("generate-TC/",views.TransferCertificateView.as_view()),
    path("generate-RollNo/",views.AssignRollNumberView.as_view()),
    path("getSchoolData/",views.GetAllSchoolDataView.as_view()),
    
# GetAllSchoolDataView
    path('foodlog/create/', views.FoodLogCreateView.as_view()),
    path('foodlog/update/', views.FoodLogUpdateView.as_view()),
    path('foodlog/retrieve/', views.FoodLogRetrieveOneView.as_view()),
    path('foodlog/login/', views.FoodLogRetrieveAllView.as_view()),

    # Batch 4: promotion + class history
    path("promote/", views.PromoteStudentsView.as_view()),
    path("enrollment_history/", views.StudentEnrollmentHistoryView.as_view()),

    # Batch 8: yearly enrollment
    path("enrollment/create/", views.EnrollmentCreateView.as_view()),
    path("enrollment/retrieve/", views.EnrollmentRetrieveView.as_view()),
    path("enrollment/update/", views.EnrollmentUpdateView.as_view()),
    path("enrollment/list/", views.EnrollmentListView.as_view()),
    path("enrollment/history/", views.EnrollmentHistoryView.as_view()),
    path("enrollment/current/", views.EnrollmentCurrentView.as_view()),
    path("enrollment/bulk-create/", views.EnrollmentBulkCreateView.as_view()),
    path("enrollment/transfer-division/", views.EnrollmentTransferDivisionView.as_view()),

    # Batch 8: promotion workflow
    path("promotion/eligible-students/", views.PromotionEligibleStudentsView.as_view()),
    path("promotion/preview/", views.PromotionPreviewView.as_view()),
    path("promotion/create/", views.PromotionCreateView.as_view()),
    path("promotion/bulk/", views.PromotionBulkView.as_view()),
    path("promotion/classroom/", views.PromotionClassroomView.as_view()),
    path("promotion/history/", views.PromotionHistoryView.as_view()),
    path("promotion/summary/", views.PromotionSummaryView.as_view()),
]
