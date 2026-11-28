
from django.urls import path
from . import views

urlpatterns = [
    path('items_create/',views.ItemCreateView.as_view(), name='item-create'),
    path('items_name_retrieve/',views.ItemNameListView.as_view(), name='item-name'),
    path('stock_create/',views.ItemMonthlyStockCreateOrUpdateView.as_view(), name='item-monthly-stock-create'),
    path('waste_create/',views.AddWasteStockView.as_view(), ),
    path('items_retrive/',views.ItemRetrieveOrListView.as_view(), name='items'),
    path('item_update/',views.ItemUpdateView.as_view(), name='item-update'),
    path('item_use/',views.UseItemView.as_view(), name='item-use'),
    path('item_used_data/',views.GetTodayItemUsageView.as_view(), name='item-use'),
    path('item_month_used_data/',views.GetMonthlyItemUsageView.as_view(), name='item-use'),
    
    path('stock_retrieve/',views.AllItemMonthlyStockView.as_view(), name='all-item-stock'),
    path('monthly_stock_pdf/',views.AllItemMonthlyStockPdf.as_view(), name='monthly-stock-pdf'),

    path('item_filter/',views.ItemFilterView.as_view()),
    path('item_monthly_filter/',views.ItemMonthlyFilterView.as_view()),


    path('Daymenu/create/', views.DayMenuCreateAPIView.as_view()),
    path('Daymenu/update/', views.DayMenuUpdateAPIView.as_view()),
    path('Daymenu/retrieve/', views.DayMenuRetrieveAPIView.as_view()),
    path('Daymenu/retrieve_All/', views.DayMenuRetrieveAllAPIView.as_view()),
    
    # DayMenuCreateAPIView
]
 