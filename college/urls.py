from django.urls import path
from . import views

urlpatterns = [
    # DailyTeacher
    path('Department/save/', views.DepartmentCreateAPIView.as_view()),
    path('Department/update/', views.DepartmentUpdateAPIView.as_view()),
    path('Department/retrive/', views.DepartmentRetrieveAPIView.as_view()),
    path('Department/retriveAll/', views.DepartmentListAPIView.as_view()),
    # path('Department/retriveAll/', views.DailyTeacherRetrieveByDateReport.as_view()),
    # path('dailyteacher/list/', views.DailyTeacherBySchool.as_view()),
    # path('dailyteacher/delete/', views.DailyTeacherDelete.as_view()),
    # path('dailyteacher/filter/', views.DailyTeacherFilterView.as_view()),

    # DepartmentRetrieveAPIView

]