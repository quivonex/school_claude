
from rest_framework import serializers
from .models import FeeStructure

class FeeStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeStructure
        fields = '__all__'
        read_only_fields = ['Total_amount', 'created_at', 'updated_at']

    def create(self, validated_data):
        total = sum([
            validated_data.get('Donation') or 0,
            validated_data.get('Exam_fee') or 0,
            validated_data.get('Tution') or 0,
            validated_data.get('shoes') or 0,
            validated_data.get('books') or 0,
            validated_data.get('notebook') or 0,
            validated_data.get('uniform') or 0,
        ])
        validated_data['Total_amount'] = total
        return super().create(validated_data)


# serializers.py
from rest_framework import serializers
from .models import FeeInstallment

class FeeInstallmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeInstallment
        fields = '__all__'

from rest_framework import serializers
from .models import FeeRecordDetail

class FeeRecordDetailSerializer(serializers.ModelSerializer):
    installments = FeeInstallmentSerializer(many=True, read_only=True)
    class Meta:
        model = FeeRecordDetail
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class FeeRecordDetailSerializer2(serializers.ModelSerializer):
    student=serializers.StringRelatedField()
   
    class Meta:
        model = FeeRecordDetail
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']




