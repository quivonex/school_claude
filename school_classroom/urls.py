from django.urls import path
from . import views

urlpatterns = [
    
    path('create_classroom/',views.ClassroomCreateAPIView.as_view(), name='create-classroom'),
    path('retrieve_classroom/',views.ClassroomRetrieveAPIView.as_view(), name='classroom-retrieve'),
    path('retrieve_all_classroom/',views.AllClassroomRetrieveAPIView.as_view(), name='classroom-retrieve'),
    path('update_classroom/',views.ClassroomUpdateAPIView.as_view(), name='classroom-update'),
    path('classroom_filter/',views.ClassroomFilterView.as_view()),
# 

    path('retrive_std/',views.StandardSchoolAPIView.as_view(), ),
    path('retrive_div/',views.DivisionByStandardAPIView.as_view(), ),
    path('retrive_roll_num/',views.RollNumbersAPIView.as_view(), ),


    path('event_create/',views.EventCreateView.as_view(), ),
    path('event_retrieve/',views.EventRetrieveView.as_view(),),
    path('event_update/',views.EventUpdateView.as_view(), ),
    path('event_retrieveAll/',views.EventListView.as_view(),),
    path('event_softdelete/',views.EventSoftDeleteView.as_view()),
    path('event_filters/',views.EventFilterView.as_view()),

    # 


   
]
