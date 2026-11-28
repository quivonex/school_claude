from django.urls import path
from . import views

urlpatterns = [
    path('create/', views.SchoolLeaveCalendarCreateView.as_view(), name="create_leave"),
    path('retrieve/', views.SchoolLeaveCalendarRetrieveView.as_view(), name="retrieve_by_id"),
    path('retrieve_all/', views.SchoolLeaveCalendarRetrieveAllView.as_view(), name="retrieve_all"),
    path('update/', views.SchoolLeaveCalendarUpdateView.as_view(), name="update_leave"),
    path('soft_delete/', views.SchoolLeaveCalendarSoftDeleteView.as_view(), name="delete_leave"), 
    path('schoolLeave_filter/', views.SchoolleaveFilterView.as_view()), 
    # SchoolleaveFilterView   
]
