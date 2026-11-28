from django.urls import path
from . import views

urlpatterns = [
    # DailyTeacher
    path('dailyteacher/save/', views.DailyTeacherCreateUpdate.as_view()),
    path('dailyteacher/detail/', views.DailyTeacherDetail.as_view()),
    path('dailyteacher/retriveByDate/', views.DailyTeacherretrievebydate.as_view()),
    path('dailyteacher/retriveByDatePDF/', views.DailyTeacherRetrieveByDateReport.as_view()),
    path('dailyteacher/list/', views.DailyTeacherBySchool.as_view()),
    path('dailyteacher/delete/', views.DailyTeacherDelete.as_view()),
    path('dailyteacher/filter/', views.DailyTeacherFilterView.as_view()),

    # DailyTeacherFilterView

]