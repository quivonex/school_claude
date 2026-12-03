
from django.urls import path
from . import views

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
]
