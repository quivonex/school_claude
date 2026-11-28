from django.urls import path
from . import views

urlpatterns = [
    path('help_num_create/',views.PhoneNumberListCreateAPIView.as_view(), name='create_mobile_number'),
    path('help_num_retrive/',views.PhoneNumberRetrieveAPIView.as_view(), name='retrieve_mobile_numbers'),
    path('help_num_update/',views.PhoneNumberUpdateAPIView.as_view(), name='update_mobile_number'),
    path('help_num_delete/',views.PhoneNumberDeleteAPIView.as_view(), name='delete_mobile_number'),
]
