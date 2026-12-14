"""Atomic, unpaid fee assignment for an explicitly selected classroom."""
from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from marksheet.models import AcademicYear
from school_attendance.academic_year import same_year
from school_classroom.models import Classroom
from school_profile.models import schoolDetails
from student_profile.models import StudentProfile
from .models import FeeRecordDetail, FeeStructure


class BulkFeeAssignmentSerializer(serializers.Serializer):
    school = serializers.IntegerField(min_value=1)
    classroom_id = serializers.IntegerField(min_value=1)
    Year = serializers.IntegerField(min_value=1)
    fee_structure = serializers.IntegerField(min_value=1)
    assign_all = serializers.BooleanField(default=False)
    student_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, allow_empty=False, max_length=5000)
    remark = serializers.CharField(required=False, allow_blank=True, max_length=200, default='')

    def validate(self, attrs):
        ids = attrs.get('student_ids', [])
        if attrs['assign_all'] == bool(ids):
            raise serializers.ValidationError('Choose assign_all or student_ids, not both.')
        attrs['student_ids'] = list(dict.fromkeys(ids))
        return attrs


class BulkFeeAssignAPIView(APIView):
    @transaction.atomic
    def post(self, request):
        serializer = BulkFeeAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        # Same lock order as individual assignment. The scoped managers and role policy
        # enforce school access; all lookups also explicitly constrain the school.
        school = get_object_or_404(schoolDetails.objects.select_for_update(), pk=data['school'])
        year = get_object_or_404(AcademicYear.objects, pk=data['Year'], school=school)
        structure = get_object_or_404(FeeStructure.objects.select_for_update(), pk=data['fee_structure'], school=school)
        room = get_object_or_404(Classroom.objects, pk=data['classroom_id'], school=school)
        if structure.year_id != year.pk or not same_year(room.academic_year, year.year_range):
            raise ValidationError({'Year': 'Classroom and fee structure must match the selected academic year.'})
        if not structure.standard or structure.standard.strip().casefold() != room.standard.strip().casefold():
            raise ValidationError({'fee_structure': 'Fee structure must match the classroom standard.'})
        total = structure.Total_amount
        if total is None or total < 0:
            raise ValidationError({'fee_structure': 'Fee total must be defined and non-negative.'})
        roster = StudentProfile.objects.filter(school=school, classroom=room, is_active=True)
        if not data['assign_all']:
            roster = roster.filter(pk__in=data['student_ids'])
        ids = list(roster.order_by('pk').values_list('pk', flat=True))
        if not data['assign_all'] and set(ids) != set(data['student_ids']):
            raise ValidationError({'student_ids': 'Every selected student must be active and belong to this classroom and school.'})
        if not ids:
            raise ValidationError({'student_ids': 'No eligible students in this classroom.'})
        # Include legacy records without school metadata in duplicate detection.
        existing = set(FeeRecordDetail.all_objects.filter(
            student_id__in=ids, fee_structure=structure).values_list('student_id', flat=True))
        new_ids = [pk for pk in ids if pk not in existing]
        FeeRecordDetail.objects.bulk_create([
            FeeRecordDetail(student_id=pk, fee_structure=structure, Year=year, school=school,
                            paying_amount=Decimal('0.00'), pending_fee=total,
                            is_paid=total == 0, status='complete' if total == 0 else 'incomplete',
                            remark=data['remark'])
            for pk in new_ids
        ], batch_size=500)
        return Response({'message': 'Bulk fee assignment completed.', 'data': {
            'assigned_count': len(new_ids), 'skipped_count': len(existing),
            'assigned_student_ids': new_ids, 'skipped_student_ids': sorted(existing),
            'total_students': len(ids),
        }}, status=status.HTTP_201_CREATED if new_ids else status.HTTP_200_OK)
