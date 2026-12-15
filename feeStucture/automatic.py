"""Create missing unpaid fee records without rewriting any existing balance."""
from decimal import Decimal
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from marksheet.models import AcademicYear
from school_attendance.academic_year import year_variants
from school_classroom.models import Classroom
from school_profile.models import schoolDetails
from student_profile.models import StudentProfile
from .models import FeeStructure, FeeRecordDetail


@transaction.atomic
def sync_structure(structure_id, student_id=None, classroom_id=None):
    initial = FeeStructure.all_objects.filter(pk=structure_id).first()
    if not initial or not initial.school_id or not initial.year_id:
        return 0
    # Coordinate with both old assignment endpoints and payment writes.
    schoolDetails.all_objects.select_for_update().get(pk=initial.school_id)
    structure = FeeStructure.all_objects.select_for_update().get(pk=structure_id)
    year = AcademicYear.all_objects.filter(pk=structure.year_id, school_id=structure.school_id,
                                           status=AcademicYear.Status.OPEN, is_active=True).first()
    if not year or not structure.standard or structure.Total_amount is None or structure.Total_amount < 0:
        return 0
    # Never guess between multiple legacy structures or silently bill a student twice.
    if FeeStructure.all_objects.filter(school_id=structure.school_id, year=year,
            standard__iexact=structure.standard).exclude(pk=structure.pk).exists():
        return 0
    roster = StudentProfile.all_objects.filter(school_id=structure.school_id, is_active=True,
        classroom__school_id=structure.school_id, classroom__standard__iexact=structure.standard,
        classroom__academic_year__in=year_variants(year.year_range))
    if student_id is not None:
        roster = roster.filter(pk=student_id)
    if classroom_id is not None:
        roster = roster.filter(classroom_id=classroom_id)
    ids = list(roster.values_list('pk', flat=True))
    # One automatic annual fee per student. Preserve old/manual balances even after a class change.
    existing = set(FeeRecordDetail.all_objects.filter(student_id__in=ids).filter(
        Q(Year=year) |
        Q(fee_structure__year=year)
    ).values_list('student_id', flat=True))
    total = structure.Total_amount
    records = [FeeRecordDetail(student_id=pk, school_id=structure.school_id, Year=year,
        fee_structure=structure, paying_amount=Decimal('0.00'), pending_fee=total,
        is_paid=total == 0, status='complete' if total == 0 else 'incomplete')
        for pk in ids if pk not in existing]
    FeeRecordDetail.all_objects.bulk_create(records, batch_size=500)
    return len(records)


def student_saved(sender, instance, **kwargs):
    if kwargs.get('raw') or not instance.is_active or not instance.classroom_id:
        return
    if kwargs.get('update_fields') is not None and not set(kwargs['update_fields']) & {
        'classroom', 'classroom_id', 'school', 'school_id', 'is_active', 'academic_year'
    }:
        return
    room = Classroom.all_objects.filter(pk=instance.classroom_id, school_id=instance.school_id).first()
    if not room:
        return
    structures = FeeStructure.all_objects.filter(school_id=instance.school_id,
        year__school_id=instance.school_id, year__year_range__in=year_variants(room.academic_year),
        year__status=AcademicYear.Status.OPEN, standard__iexact=room.standard)
    for pk in structures.values_list('pk', flat=True):
        sync_structure(pk, student_id=instance.pk)


def structure_saved(sender, instance, **kwargs):
    if not kwargs.get('raw'):
        sync_structure(instance.pk)


class SyncRequest(serializers.Serializer):
    school = serializers.IntegerField(min_value=1)
    classroom_id = serializers.IntegerField(min_value=1)
    Year = serializers.IntegerField(min_value=1)


class AutomaticFeeSyncAPIView(APIView):
    @transaction.atomic
    def post(self, request):
        serializer = SyncRequest(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        school = get_object_or_404(schoolDetails.objects.select_for_update(), pk=data['school'])
        room = get_object_or_404(Classroom.objects, school=school, pk=data['classroom_id'])
        year = get_object_or_404(AcademicYear.objects, school=school, pk=data['Year'])
        if room.academic_year not in year_variants(year.year_range):
            raise serializers.ValidationError({'Year': 'Classroom must match the academic year.'})
        structures = list(FeeStructure.objects.filter(school=school, year=year, standard__iexact=room.standard))
        if len(structures) > 1:
            return Response({'message': 'Multiple fee structures exist for this class and year. Existing records were preserved.', 'data': {'created_count': 0, 'ambiguous': True}})
        count = sync_structure(structures[0].pk, classroom_id=room.pk) if structures else 0
        return Response({'message': 'Automatic fee synchronization completed.', 'data': {'created_count': count, 'ambiguous': False}})
