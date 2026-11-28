from django.urls import path
from . import views
urlpatterns = [
    path('admission_create/',views.AdmissionFormCreateView.as_view(), name='admission_create'),
    path('admission_retrieve/',views.AdmissionFormRetrieveView.as_view(), name='admission_retrieve'),
    path('admission_update/',views.AdmissionFormUpdateView.as_view(), name='admission_update'),
    path('admission_delete/',views.AdmissionFormDeleteView.as_view(), name='admission_delete'),
    path('admission_retrieve_All/',views.AdmissionRetrieveBySchoolView.as_view(), name='admission_retrieve'),
]
