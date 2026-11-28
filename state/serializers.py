from rest_framework import serializers
from .models import State,District,Taluka

class StateSerializer(serializers.ModelSerializer):
    class Meta:
        model = State
        fields = [
            'id',
            'state_code',
            'state_name',
            'is_active',
            'created_at',
            'updated_at',
        ]



class DistrictSerializer(serializers.ModelSerializer):
    class Meta:
        model = District
        fields = '__all__'

class TalukaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Taluka
        fields = '__all__'