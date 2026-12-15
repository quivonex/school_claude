from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from marksheet.models import AcademicYear
from rest_framework import serializers
from .models import FeeStructure, FeeInstallment, FeeRecordDetail
from school_profile.models import schoolDetails

FEE_HEADS = ('Donation', 'Exam_fee', 'Tution', 'shoes', 'books', 'bus', 'notebook', 'uniform')
ZERO = Decimal('0.00')


def fee_total(values):
    return sum((values.get(key) or ZERO for key in FEE_HEADS), ZERO)


class FeeStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeStructure
        fields = '__all__'
        read_only_fields = ['Total_amount', 'created_at', 'updated_at']

    def validate(self, attrs):
        instance = self.instance
        school = attrs.get('school', instance.school if instance else None)
        year = attrs.get('year', instance.year if instance else None)
        if school and year and year.school_id != school.pk:
            raise serializers.ValidationError({'year': 'Academic year must belong to the selected school.'})
        for key in FEE_HEADS:
            if attrs.get(key) is not None and attrs[key] < ZERO:
                raise serializers.ValidationError({key: 'Fee cannot be negative.'})
        total = fee_total({key: attrs.get(key, getattr(instance, key, None)) for key in FEE_HEADS})
        if total > Decimal('99999999.99'):
            raise serializers.ValidationError({'Total_amount': 'Total exceeds the supported amount.'})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        school, year = validated_data.get('school'), validated_data.get('year')
        standard = (validated_data.get('standard') or '').strip()
        if not school or not year or not standard:
            raise serializers.ValidationError('School, academic year and standard are required.')
        schoolDetails.objects.select_for_update().get(pk=school.pk)
        if FeeStructure.all_objects.filter(school=school, year=year, standard__iexact=standard).exists():
            raise serializers.ValidationError({'standard': 'A fee structure already exists for this standard and academic year.'})
        validated_data['standard'] = standard
        validated_data['Total_amount'] = fee_total(validated_data)
        return super().create(validated_data)

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.school_id:
            schoolDetails.objects.select_for_update().get(pk=instance.school_id)
        instance = FeeStructure.objects.select_for_update().get(pk=instance.pk)
        year = validated_data.get('year', instance.year)
        standard = (validated_data.get('standard', instance.standard) or '').strip()
        if instance.school_id and year and standard and FeeStructure.all_objects.filter(school_id=instance.school_id, year=year, standard__iexact=standard).exclude(pk=instance.pk).exists():
            raise serializers.ValidationError({'standard': 'Another fee structure already exists for this standard and year.'})
        if 'school' in validated_data and validated_data['school'] != instance.school:
            raise serializers.ValidationError({'school': 'School cannot be changed.'})
        records = FeeRecordDetail.all_objects.filter(fee_structure=instance)
        if not year or year.status != AcademicYear.Status.OPEN or not year.is_active:
            raise serializers.ValidationError({'year': 'Fee revisions require an open academic year.'})
        if records.exists() and (year.pk != instance.year_id or standard != instance.standard):
            raise serializers.ValidationError({'standard': 'Assigned structures cannot change class or academic year.'})
        validated_data['Total_amount'] = fee_total({key: validated_data.get(key, getattr(instance, key)) for key in FEE_HEADS})
        updated = super().update(instance, validated_data)
        for record in records.select_for_update():
            paid = record.paying_amount or ZERO
            record.pending_fee = max(updated.Total_amount - paid, ZERO)
            record.is_paid = paid >= updated.Total_amount
            record.status = 'complete' if record.is_paid else 'incomplete'
            record.updated_at = timezone.now()
            record.save(update_fields=['pending_fee', 'is_paid', 'status', 'updated_at'])
        return updated


class FeeInstallmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeInstallment
        fields = '__all__'

    def validate_amount_paid(self, value):
        if value <= ZERO:
            raise serializers.ValidationError('Payment must be greater than zero.')
        return value

    def _save_payment(self, attrs, instance=None):
        record = attrs.get('fee_record', instance.fee_record if instance else None)
        if record is None or record.school_id is None:
            raise serializers.ValidationError({'fee_record': 'A valid school fee record is required.'})
        # Serialize fee writes for the school, including duplicate transaction checks.
        schoolDetails.objects.select_for_update().get(pk=record.school_id)
        record = FeeRecordDetail.objects.select_for_update().get(pk=record.pk)
        if instance:
            instance = FeeInstallment.objects.select_for_update().get(pk=instance.pk)
            if instance.fee_record_id != record.pk:
                raise serializers.ValidationError({'fee_record': 'Payment cannot be moved to another fee record.'})
        school = attrs.get('school', instance.school if instance else record.school)
        if school is None or school.pk != record.school_id:
            raise serializers.ValidationError({'school': 'Payment must belong to the fee record school.'})
        attrs['school'] = school
        attrs['fee_record'] = record
        txid = (attrs.get('transaction_id', instance.transaction_id if instance else None) or '').strip()
        if txid:
            duplicates = FeeInstallment.all_objects.filter(school_id=record.school_id, transaction_id__iexact=txid)
            if instance:
                duplicates = duplicates.exclude(pk=instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError({'transaction_id': 'This transaction ID is already used in this school.'})
        attrs['transaction_id'] = txid or None
        installments = FeeInstallment.all_objects.filter(fee_record=record)
        recorded = installments.aggregate(total=Sum('amount_paid'))['total'] or ZERO
        if (record.paying_amount or ZERO) != recorded:
            raise serializers.ValidationError({'fee_record': 'Existing paid amount does not match installments. Reconcile this legacy record before changing payments.'})
        other_paid = recorded - (instance.amount_paid if instance else ZERO)
        amount = attrs.get('amount_paid', instance.amount_paid if instance else ZERO)
        if amount <= ZERO or other_paid + amount > (record.fee_structure.Total_amount or ZERO):
            raise serializers.ValidationError({'amount_paid': 'Payment must be positive and cannot exceed the outstanding fee.'})
        return super().update(instance, attrs) if instance else super().create(attrs)

    @transaction.atomic
    def create(self, validated_data):
        return self._save_payment(validated_data)

    @transaction.atomic
    def update(self, instance, validated_data):
        return self._save_payment(validated_data, instance)


class FeeRecordDetailSerializer(serializers.ModelSerializer):
    excess_amount = serializers.SerializerMethodField()

    def get_excess_amount(self, obj):
        return str(max((obj.paying_amount or ZERO) - (obj.fee_structure.Total_amount or ZERO), ZERO))

    installments = FeeInstallmentSerializer(many=True, read_only=True)
    class Meta:
        model = FeeRecordDetail
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class FeeRecordDetailSerializer2(serializers.ModelSerializer):
    excess_amount = serializers.SerializerMethodField()

    def get_excess_amount(self, obj):
        return str(max((obj.paying_amount or ZERO) - (obj.fee_structure.Total_amount or ZERO), ZERO))

    student = serializers.StringRelatedField()
    class Meta:
        model = FeeRecordDetail
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
