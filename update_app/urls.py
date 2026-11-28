from django.urls import path
from . import views

urlpatterns = [
    
    # For Teacher
    path('create/',views.create_app_update, name='create_update'),
    path('get_force_update/',views.GetAppUpdateView.as_view(), name='get_update'),


    # For Student
    path('create_student_update/',views.create_student_app_update, name='create_update'),
    path('get_student_update/',views.StudentAppUpdateView.as_view(), name='get_update'),
    

    # For Driver
    path('create_driver_update/',views.create_driver_app_update, name='create_update'),
    path('get_driver_update/',views.DriverAppUpdateView.as_view(), name='get_update'),

    path('save-fcm-token/', views.SaveFCMTokenView.as_view(), name='save-fcm-token'),
]
