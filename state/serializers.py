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

class ManualLocationSerializer(serializers.Serializer):
    pincode = serializers.RegexField(r"^[1-9][0-9]{5}$")
    locality = serializers.CharField(max_length=255)
    state_id = serializers.PrimaryKeyRelatedField(
        source="state", queryset=State.objects.filter(is_active=True, flag=True)
    )
    district_name = serializers.CharField(max_length=100)
    taluka_name = serializers.CharField(max_length=100)

    def validate(self, attrs):
        for key in ("locality", "district_name", "taluka_name"):
            attrs[key] = " ".join(attrs[key].split())
            if not attrs[key]:
                raise serializers.ValidationError({key: "Name is required."})
        return attrs

    @staticmethod
    def active_master(model, name_field, name, **scope):
        # Never silently reactivate a deleted master or overwrite imported data.
        existing = model.objects.filter(**scope, **{name_field + "__iexact": name}).first()
        if existing:
            if not existing.is_active or not existing.flag:
                raise serializers.ValidationError({name_field: "This master is inactive. Contact the super admin."})
            return existing
        return model.objects.create(**scope, **{name_field: name})

    def create(self, validated_data):
        from django.db import transaction
        import uuid

        with transaction.atomic():
            state = State.objects.select_for_update().get(pk=validated_data["state"].pk)
            if not state.is_active or not state.flag:
                raise serializers.ValidationError({"state_id": "State is inactive."})
            district = self.active_master(
                District, "district_name", validated_data["district_name"], state=state
            )
            taluka = self.active_master(
                Taluka, "taluka_name", validated_data["taluka_name"], district=district, state=state
            )
            if district.state_id != state.pk or taluka.state_id != state.pk or taluka.district_id != district.pk:
                raise serializers.ValidationError({"taluka_name": "District and taluka must belong to the selected state."})
            scope = dict(pincode=validated_data["pincode"], state=state, district=district, taluka=taluka)
            from django.db.models import Q
            existing = LocationMaster.objects.filter(**scope).filter(
                Q(locality__iexact=validated_data["locality"]) | Q(office_name__iexact=validated_data["locality"], locality__isnull=True)
            ).order_by("id").first()
            if existing:
                if not existing.is_active or not existing.flag:
                    raise serializers.ValidationError({"locality": "This location is inactive."})
                return existing
            # Negative IDs distinguish manually created records from imported CSV IDs.
            # Exact school GPS is saved on schoolDetails, not the shared postal master.
            source_id = -(uuid.uuid4().int % (2**63 - 1) + 1)
            return LocationMaster.objects.create(
                **scope, source_id=source_id, locality=validated_data["locality"],
                country="India"
            )
