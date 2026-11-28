from django.urls import path
from . import views

urlpatterns = [

    path('staff/create/', views.SchoolStaffCreateView.as_view(), name='school-staff-create'),
    path('staff/update/', views.SchoolStaffUpdateView.as_view(), name='school-staff-update'),
    path('staff/get/', views.SchoolStaffRetrieveOneView.as_view(), name='school-staff-retrieve-one'),
    path('staff/list/', views.SchoolStaffRetrieveAllView.as_view(), name='school-staff-list'),
    path('staff/login/', views.SchoolStaffLoginView.as_view(), name='school-staff-login'),
    # SchoolStaffLoginView
]