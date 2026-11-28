from django.urls import path
from . import views

urlpatterns = [
    path('contact_us_create/', views.ContactUsListCreateAPIView.as_view(), name='contact_us_create'),
    path('contact_us_update/', views.UpdateContactDetailsAPIView.as_view(), name='contact_us_update'),
    path('contact_us_retrieve/', views.ContactUsRetrieveUpdateAPIView.as_view(), name='contact_us_retrieve'),
    path('contact_us_delete/', views.DeleteContactDetailsAPIView.as_view(), name='contact_us_delete'),
]
