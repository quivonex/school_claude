"""Batch 9: competitive examination URLs (also served under /api/v1/competitive_exam/)."""
from django.urls import path

from . import views

urlpatterns = [
    path('master/create/', views.MasterCreateView.as_view()),
    path('master/retrieve/', views.MasterRetrieveView.as_view()),
    path('master/list/', views.MasterListView.as_view()),
    path('master/update/', views.MasterUpdateView.as_view()),
    path('master/status/', views.MasterStatusView.as_view()),

    path('exam/create/', views.ExamCreateView.as_view()),
    path('exam/retrieve/', views.ExamRetrieveView.as_view()),
    path('exam/list/', views.ExamListView.as_view()),
    path('exam/update/', views.ExamUpdateView.as_view()),
    path('exam/status/', views.ExamStatusView.as_view()),

    path('paper/create/', views.PaperCreateView.as_view()),
    path('paper/retrieve/', views.PaperRetrieveView.as_view()),
    path('paper/list/', views.PaperListView.as_view()),
    path('paper/update/', views.PaperUpdateView.as_view()),

    path('registration/eligible-students/', views.EligibleStudentsView.as_view()),
    path('registration/create/', views.RegistrationCreateView.as_view()),
    path('registration/bulk-create/', views.RegistrationBulkView.as_view()),
    path('registration/list/', views.RegistrationListView.as_view()),
    path('registration/retrieve/', views.RegistrationRetrieveView.as_view()),
    path('registration/approve/', views.RegistrationApproveView.as_view()),
    path('registration/cancel/', views.RegistrationCancelView.as_view()),
    path('registration/fee/', views.RegistrationFeeView.as_view()),
    path('registration/attendance/', views.RegistrationAttendanceView.as_view()),

    path('hall-ticket/generate/', views.HallTicketGenerateView.as_view()),
    path('hall-ticket/retrieve/', views.HallTicketRetrieveView.as_view()),
    path('hall-ticket/download/', views.HallTicketDownloadView.as_view()),
    path('hall-ticket/upload/', views.HallTicketUploadView.as_view()),

    path('marks/entry/', views.MarksEntryView.as_view()),
    path('marks/bulk-entry/', views.MarksEntryView.as_view()),
    path('marks/list/', views.MarksListView.as_view()),

    path('result/preview/', views.ResultPreviewView.as_view()),
    path('result/calculate/', views.ResultCalculateView.as_view()),
    path('result/verify/', views.ResultVerifyView.as_view()),
    path('result/publish/', views.ResultPublishView.as_view()),
    path('result/correct/', views.ResultCorrectView.as_view()),
    path('result/withhold/', views.ResultWithholdView.as_view()),
    path('result/external/', views.ResultExternalView.as_view()),
    path('result/document-upload/', views.ResultDocumentUploadView.as_view()),
    path('result/document-download/', views.ResultDocumentDownloadView.as_view()),
    path('result/list/', views.ResultListView.as_view()),
    path('result/retrieve/', views.ResultRetrieveView.as_view()),
    path('result/revisions/', views.ResultRevisionsView.as_view()),
    path('merit-list/', views.MeritListView.as_view()),

    path('achievement/create/', views.AchievementCreateView.as_view()),
    path('achievement/update/', views.AchievementUpdateView.as_view()),
    path('achievement/list/', views.AchievementListView.as_view()),
    path('achievement/certificate-upload/', views.CertificateUploadView.as_view()),
    path('achievement/certificate-download/', views.CertificateDownloadView.as_view()),

    path('student/history/', views.StudentExamHistoryView.as_view()),
    path('report/year/', views.YearReportView.as_view()),
    path('dashboard/', views.DashboardView.as_view()),
]
