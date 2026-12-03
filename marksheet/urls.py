
from django.urls import path
from . import history_views, views

from .views import test_generate_marksheet_pdf

urlpatterns = [
    path('exam_create/',views.CreateExamMasterView.as_view()),
    path('exam_retrieve/',views.RetrieveExamMasterView.as_view()),
    path('exam_retrieveAll/',views.ListActiveExamMastersView.as_view()),
    path('exam_retrieveAllBYyear/',views.RetrieveAllExamByYearView.as_view()),
    path('exam_update/',views.UpdateExamMasterView.as_view()),


    path('examsub_create/',views.ExamSubjectCreateView.as_view()),
    path('examsub_retrieve/',views.ExamSubjectRetrieveByIdView.as_view()),
    path('examsub_retrieveAll/',views.ExamSubjectRetrieveActiveView.as_view()),
    path('examsub_update/',views.ExamSubjectUpdateView.as_view()),
    path('examsub_delete/',views.ExamSubjectSoftDeleteView.as_view()),
   

    path('year_create/',views.AcademicYearCreateView.as_view()),
    path('year_retrieve/',views.AcademicYearRetrieveView.as_view()),
    path('year_retrieveAll/',views.AcademicYearRetrieveAllView.as_view()),
    path('year_update/',views.AcademicYearUpdateView.as_view()),
    path('year_delete/',views.AcademicYearDeleteView.as_view()),

    path('marksheet_retrieveAll/',views.MarksheetTableView.as_view()),
    path('marksheet_update/',views.MarksBulkEntryView.as_view()),
    path('get_student_marksheet/',views.StudentMarksheetPdfView.as_view()),
    path('get_pdf_std_marksheet/',test_generate_marksheet_pdf),


    path('timetable_create/',views.TimetableCreateAPIView.as_view()),
    path('timetable_retrieve/',views.TimetableRetrieveAPIView.as_view()),
    path('timetable_retrieveAll/',views.TimetableListAPIView.as_view()),
    path('timetable_update/',views.TimetableUpdateAPIView.as_view()),
    path('examsub_retrieve_by_sub/',views.ExamSubjectretriveBySubView.as_view()),
    path('exam_timetable_filter/',views.ExamTimetableFilterView.as_view()),


    # ExamTimetableFilterView
    
   
    # Batch 4: current academic year
    path('year_set_current/', views.AcademicYearSetCurrentView.as_view()),
    path('year_current/', views.AcademicYearCurrentView.as_view()),

    # Batch 8: academic-year lifecycle
    path('year_open/', views.AcademicYearOpenView.as_view()),
    path('year_close/', views.AcademicYearCloseView.as_view()),
    path('year_archive/', views.AcademicYearArchiveView.as_view()),
    path('year_reopen/', views.AcademicYearReopenView.as_view()),
    path('year_summary/', views.AcademicYearSummaryView.as_view()),

    # Batch 9: historical results, alumni, imports, marksheet documents, reports
    path('history/grading/create/', history_views.GradingCreateView.as_view()),
    path('history/grading/update/', history_views.GradingUpdateView.as_view()),
    path('history/grading/list/', history_views.GradingListView.as_view()),
    path('history/result/preview/', history_views.FinalizePreviewView.as_view()),
    path('history/result/finalize/', history_views.FinalizeView.as_view()),
    path('history/result/finalize-annual/', history_views.FinalizeAnnualView.as_view()),
    path('history/result/subject-update/', history_views.SubjectUpdateView.as_view()),
    path('history/result/verify/', history_views.VerifyView.as_view()),
    path('history/result/publish/', history_views.PublishView.as_view()),
    path('history/result/withhold/', history_views.WithholdView.as_view()),
    path('history/result/correct/', history_views.CorrectView.as_view()),
    path('history/result/revisions/', history_views.RevisionsView.as_view()),
    path('history/result/list/', history_views.ResultListView.as_view()),
    path('history/result/retrieve/', history_views.ResultRetrieveView.as_view()),
    path('history/result/subject-list/', history_views.SubjectListView.as_view()),
    path('history/result/student-history/', history_views.StudentResultHistoryView.as_view()),
    path('history/result/merit-list/', history_views.MeritListView.as_view()),
    path('history/alumni/search/', history_views.AlumniSearchView.as_view()),
    path('history/student/complete-history/', history_views.StudentCompleteHistoryView.as_view()),
    path('history/marksheet/upload/', history_views.DocumentUploadView.as_view()),
    path('history/marksheet/generate/', history_views.DocumentGenerateView.as_view()),
    path('history/marksheet/list/', history_views.DocumentListView.as_view()),
    path('history/marksheet/download/', history_views.DocumentDownloadView.as_view()),
    path('history/import/template/', history_views.ImportTemplateView.as_view()),
    path('history/import/upload/', history_views.ImportUploadView.as_view()),
    path('history/import/preview/', history_views.ImportPreviewView.as_view()),
    path('history/import/confirm/', history_views.ImportConfirmView.as_view()),
    path('history/import/status/', history_views.ImportStatusView.as_view()),
    path('history/import/list/', history_views.ImportListView.as_view()),
    path('history/import/error-report/', history_views.ImportErrorReportView.as_view()),
    path('history/report/academic-performance/', history_views.AcademicPerformanceView.as_view()),
    path('history/report/subject-performance/', history_views.SubjectPerformanceView.as_view()),
    path('history/report/comparison/', history_views.ComparisonView.as_view()),
    path('history/report/export/', history_views.ResultExportView.as_view()),
    path('history/dashboard/', history_views.DashboardView.as_view()),
]
