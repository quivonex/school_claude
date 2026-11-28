from rest_framework import serializers
from .models import Item, ItemMonthlyStock, ItemUsage,DayMenu

class ItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = Item
        fields = '__all__'

class ItemMonthlyStockSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemMonthlyStock
        fields = '__all__'

class ItemUsageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemUsage
        fields = '__all__'

class DayMenuSerializer(serializers.ModelSerializer):
    class Meta:
        model = DayMenu
        fields = '__all__'