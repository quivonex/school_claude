from django.urls import path # type: ignore
from . import views
from . import views

urlpatterns = [
    path('tech_att_create/', views.AttendanceCreateView.as_view()),
    path('tech_att_retrive_by_date/', views.AttendanceRetrivebydateView.as_view()),
    path('tech_att_update/', views.AttendanceUpdateView.as_view()), 
    path('tech_att_retrive_by_month/', views.AttendanceRetrieveView.as_view()),
    path('tech_att_filter/', views.TeacherAttendaceFilterView.as_view()),

    path('tech_att_retrive_all/', views.RetrieveAllTeacherAttendanceView.as_view()),

    # 
]