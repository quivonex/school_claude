from django.urls import path
from . import views

urlpatterns = [
    path('state_create/',views.StateCreateAPIView.as_view()),
    path('state_retrieve/',views.StateRetrieveAPIView.as_view()),
    path('state_update/',views.StateUpdateAPIView.as_view()),
    path('state_delete/',views.StateDeleteAPIView.as_view()),
    path('state_retrieveAll/',views.StateListAPIView.as_view()),
    path('state_retrieveAll_Active/',views.StateListActiveAPIView.as_view()),


    path('distict_create/',views.DistrictCreateAPIView.as_view()),
    path('distict_retrieve/',views.DistrictRetrieveAPIView.as_view()),
    path('distict_update/',views.DistrictUpdateAPIView.as_view()),
    path('distict_delete/',views.DistrictDeleteAPIView.as_view()),
    path('distict_retrieveAll/',views.DistrictListAPIView.as_view()),
    path('distict_retrieveAll_Active/',views.DistrictListActiveAPIView.as_view()),


    path('taluka_create/',views.TalukaCreateAPIView.as_view()),
    path('taluka_retrieve/',views.TalukaRetrieveAPIView.as_view()),
    path('taluka_update/',views.TalukaUpdateAPIView.as_view()),
    path('taluka_delete/',views.TalukaDeleteAPIView.as_view()),
    path('taluka_retrieveAll/',views.TalukaListAPIView.as_view()),
    path('taluka_retrieveAll_Active/',views.TalukaListActiveAPIView.as_view()),
    
    
    path("location/create/", views.ManualLocationCreateAPIView.as_view(), name="manual_location_create"),
    path("pincode/",views.PincodeLookupAPIView.as_view(),name="pincode_lookup"),
    path("pincode/search/",views.PincodeSearchAPIView.as_view(),name="pincode_search"),
 

# StateListActiveAPIView

]