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
        
        
class PincodeLookupSerializer(serializers.Serializer):
    pin_code = serializers.RegexField(
        regex=r'^[1-9][0-9]{5}$',
        error_messages={
            "invalid": "Please enter a valid 6-digit PIN code."
        }
    )


class LocalityCoordinatesSerializer(PincodeLookupSerializer):
    locality = serializers.CharField(
        max_length=255
    )        
    
    
    
from rest_framework import serializers
from .models import LocationMaster


class LocationMasterSerializer(serializers.ModelSerializer):

    state_id = serializers.IntegerField(read_only=True)
    district_id = serializers.IntegerField(read_only=True)
    taluka_id = serializers.IntegerField(read_only=True)

    state_name = serializers.CharField(
        source="state.state_name",
        read_only=True,
        allow_null=True
    )

    district_name = serializers.CharField(
        source="district.district_name",
        read_only=True,
        allow_null=True
    )

    taluka_name = serializers.CharField(
        source="taluka.taluka_name",
        read_only=True,
        allow_null=True
    )

    class Meta:
        model = LocationMaster

        fields = [
            "id",
            "pincode",
            "office_name",
            "locality",
            "office_type",
            "country",
            "state_id",
            "state_name",
            "district_id",
            "district_name",
            "taluka_id",
            "taluka_name",
            "latitude",
            "longitude",
        ]    