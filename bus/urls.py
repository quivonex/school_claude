from django.urls import path
from . import views

urlpatterns = [
    path('bus_create/',views.BusCreateView.as_view(), name='bus_create'),
    path('bus_retrieve/',views.BusRetrieveView.as_view(), name='bus_retrieve'),
    path('bus_update/',views.BusUpdateView.as_view(), name='bus_update'),
    path('bus_delete/',views.SoftDeleteBusView.as_view(), name='bus_delete'),
    path('bus_retrieveAll_by_school/',views.BusRetrieveBySchoolView.as_view(), name='bus_retrieveAll'),
    path('bus_filter/',views.BusFilterView.as_view()),
#
    path('driver_login/',views.DriverLoginView.as_view()),
    path('driver_create/',views.CreateDriverView.as_view()),
    path('driver_retrieve/',views.RetrieveDriverByIdView.as_view()),
    path('driver_update/',views.UpdateDriverView.as_view()),
    path('driver_delete/',views.SoftDeleteDriverView.as_view()),
    path('driver_retrieveAll_by_school/',views.RetrieveAllDriversView.as_view()),
    path('driver_buses/',views.DriverAssignedBusListView.as_view()),
    path('driver_filter/',views.DriverFilterView.as_view()),
# 
    path('route_create/',views.CreateRouteView.as_view()),
    path('route_retrieve/',views.RetrieveSingleRouteView.as_view()),
    path('route_update/',views.UpdateRouteView.as_view()),
    path('route_delete/',views.SoftDeleteRouteView.as_view()),
    path('route_retrieveAll/',views.RetrieveAllRoutesView.as_view()),
    path('route_filter/',views.RouteFilterView.as_view()),
# 
    path('busstop_create/',views.CreateBusStopView.as_view()),
    path('busstop_retrieve/',views.RetrieveSingleBusStopView.as_view()),
    path('busstop_update/',views.UpdateBusStopView.as_view()),
    path('busstop_delete/',views.SoftDeleteBusStopView.as_view()),
    path('busstop_retrieveAll/',views.RetrieveAllBusStopsView.as_view()),
    path('busstop_filter/',views.BusStopFilterView.as_view()),
# BusStopFilterView

    path('buslocation_create/',views.CreateOrUpdateBusLocationView.as_view()),
    path('buslocation_retrieve/',views.RetrieveBusLocationByBusIdView.as_view()),
    path('buslocation_retrieve_busid/',views.GetLiveBusLocationView.as_view()),
    path('buslocation_update/',views.UpdateBusLocationView.as_view()),
    path('buslocation_delete/',views.SoftDeleteBusLocationView.as_view()),
    path('buslocation_filter/',views.BusLocationFilterView.as_view()),
    path('buslocation_retrieveAll_by_school/',views.RetrieveAllBusLocationsView.as_view()),

# 

#    For Driver Attendace 

    path('driver_atte_create/', views.AttendanceCreateView.as_view()),
    path('driver_atte_retrive_by_date/', views.AttendanceRetrivebydateView.as_view()),
    path('driver_atte_update/', views.AttendanceUpdateView.as_view()), 
    path('driver_atte_retrive_by_month/', views.AttendanceRetrieveView.as_view()),
    path('driver_attendance_filter/', views.DriverAttendanceFilterView.as_view()),


# DriverAttendanceFilterView
]