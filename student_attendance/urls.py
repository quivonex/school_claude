from django.urls import path
#from .views import StudentAttendanceView, StudentAttendanceRetriveView
from . import views

urlpatterns = [
   
    path('mark_attendance/',views.LiveGroupPhotoAttendanceView.as_view({'post': 'mark_attendance'}), name='mark_attendance'),
    path('retrieve_attendance/',views.StudentAttendanceRetrieveView.as_view(), name='retrieve_attendance'),
    path('student_att_retrive_all/', views.RetrieveAllStudentAttendanceView.as_view()),
    path('student_filter/', views.StudentFilterView.as_view()),
    
    path('student_att_by_std_div/', views.StudentAttendanceRetrievebystdView.as_view()),
    path('attendance/summary/',views. AttendanceSummaryAPIView.as_view(), name='attendance-summary'),
    
    # RetrieveAllStudentAttendanceView
]
  