"""
Batch 9: school performance reports, multi-year comparison and the historical dashboard.

All numbers come from verified database rows (VERIFIED / PUBLISHED / CORRECTED results,
published match results, recorded awards). "Unavailable" is reported as null together with
"data_available": false - never as 0.
"""
from decimal import Decimal

from django.db.models import Avg, Count, Max, Min, Q

from .history_models import FinalAcademicResult, FinalAcademicResultSubject
from .history_services import VERIFIED_OR_LATER, q2, statistics
from .models import AcademicYear
from .services import label_start


def _results(school_id, year, result_type=None, examination_id=None, standard=None, division=None):
    queryset = FinalAcademicResult.all_objects.filter(school_id=school_id, academic_year=year,
                                                      publication_status__in=VERIFIED_OR_LATER)
    if result_type:
        queryset = queryset.filter(result_type=result_type)
    if examination_id:
        queryset = queryset.filter(examination_id=examination_id)
    if standard:
        queryset = queryset.filter(standard_snapshot__iexact=standard)
    if division:
        queryset = queryset.filter(division_snapshot__iexact=division)
    return queryset


def academic_performance(school_id, year, result_type=None, examination_id=None, standard=None, division=None):
    queryset = _results(school_id, year, result_type, examination_id, standard, division)
    groups = []
    keys = queryset.order_by('standard_snapshot', 'division_snapshot').values_list(
        'standard_snapshot', 'division_snapshot').distinct()
    for std, div in keys:
        groups.append({'standard': std, 'division': div,
                       **statistics(queryset.filter(standard_snapshot=std, division_snapshot=div))})
    standards = []
    for std in sorted({k[0] for k in keys}):
        standards.append({'standard': std, **statistics(queryset.filter(standard_snapshot=std))})
    return {'academic_year_id': year.id, 'year_range': year.year_range, 'school': statistics(queryset),
            'by_standard': standards, 'by_division': groups}


def subject_performance(school_id, year, result_type=None, examination_id=None, standard=None, division=None):
    results = _results(school_id, year, result_type, examination_id, standard, division)
    rows = (FinalAcademicResultSubject.all_objects.filter(final_result__in=results).order_by()
            .values('subject_name_snapshot')
            .annotate(entries=Count('id'), passed=Count('id', filter=Q(result_status='PASS')),
                      failed=Count('id', filter=Q(result_status='FAIL')),
                      absent=Count('id', filter=Q(is_absent=True)),
                      average_marks=Avg('obtained_marks'), highest=Max('obtained_marks'),
                      lowest=Min('obtained_marks'), maximum=Max('maximum_marks')))
    out = []
    for row in rows.order_by('subject_name_snapshot'):
        appeared = row['passed'] + row['failed']
        out.append({'subject': row['subject_name_snapshot'], 'entries': row['entries'], 'appeared': appeared,
                    'passed': row['passed'], 'failed': row['failed'], 'absent': row['absent'],
                    'pass_percentage': q2(Decimal(row['passed']) * 100 / appeared) if appeared else None,
                    'average_marks': q2(row['average_marks']) if row['average_marks'] is not None else None,
                    'highest': row['highest'], 'lowest': row['lowest'], 'maximum_marks': row['maximum']})
    return out


def years_for(school_id, from_year=None, to_year=None, last=None):
    """Academic years of the school by label: a custom range, or the last N up to the current year."""
    years = sorted(AcademicYear.all_objects.filter(school_id=school_id, is_active=True),
                   key=lambda y: label_start(y.year_range) or 0)
    if from_year is not None or to_year is not None:
        low = label_start(from_year.year_range) if from_year else 0
        high = label_start(to_year.year_range) if to_year else 10 ** 4
        return [y for y in years if low <= (label_start(y.year_range) or 0) <= high]
    current = next((y for y in years if y.is_current), years[-1] if years else None)
    if current is None:
        return []
    upto = [y for y in years if (label_start(y.year_range) or 0) <= label_start(current.year_range)]
    return upto[-(last or 5):]


def comparison(school_id, years, result_type=None):
    from competitive_exam.models import CompetitiveExamRegistration, CompetitiveExamResult
    from sports_management.models import SportsAchievement, TournamentAward
    rows = []
    for year in years:
        academic = statistics(FinalAcademicResult.all_objects.filter(school_id=school_id, academic_year=year,
                                                                     **({'result_type': result_type}
                                                                        if result_type else {})))
        regs = CompetitiveExamRegistration.all_objects.filter(school_id=school_id, academic_year=year) \
            .exclude(registration_status__in=('CANCELLED', 'REJECTED'))
        results = CompetitiveExamResult.all_objects.filter(school_id=school_id, academic_year=year,
                                                           result_status__in=('PUBLISHED', 'CORRECTED'))
        awards = TournamentAward.all_objects.filter(school_id=school_id, academic_year=year, is_active=True)
        achievements = SportsAchievement.all_objects.filter(school_id=school_id, academic_year=year, is_active=True)
        reg_count, res_count = regs.count(), results.count()
        medal_count = awards.exclude(medal_type='').count() + achievements.exclude(medal_type='').count()
        rows.append({
            'academic_year_id': year.id, 'year_range': year.year_range, 'status': year.status,
            'academic': academic,
            'competitive': {'data_available': reg_count > 0, 'registered': reg_count if reg_count else None,
                            'published_results': res_count if reg_count else None,
                            'qualified': results.filter(qualification_status='QUALIFIED').count() if res_count
                            else None},
            'sports': {'data_available': awards.exists() or achievements.exists(),
                       'winners': awards.filter(award_category='WINNER').count() if awards.exists() else None,
                       'medals': medal_count if (awards.exists() or achievements.exists()) else None},
        })
    return rows


def dashboard(school_id):
    from competitive_exam.models import CompetitiveExamResult
    from sports_management.models import SportsAchievement, TournamentAward
    from student_profile.models import StudentEnrollment, StudentProfile
    years = sorted(AcademicYear.all_objects.filter(school_id=school_id), key=lambda y: label_start(y.year_range) or 0)
    results = FinalAcademicResult.all_objects.filter(school_id=school_id)
    by_year = dict(results.order_by().values('academic_year_id').annotate(n=Count('id'))
                   .values_list('academic_year_id', 'n'))
    alumni = StudentProfile.all_objects.select_related(None).filter(school_id=school_id).filter(
        Q(is_active=False) | Q(pk__in=StudentEnrollment.all_objects.filter(
            status__in=('LEFT', 'TRANSFERRED', 'COMPLETED')).values('student_id'))).count()
    trends = comparison(school_id, years[-10:])
    return {
        'available_academic_years': [{'academic_year_id': y.id, 'year_range': y.year_range, 'status': y.status,
                                      'is_current': y.is_current, 'results': by_year.get(y.id, 0)} for y in years],
        'total_historical_results': results.count(),
        'published_results': results.filter(publication_status__in=('PUBLISHED', 'CORRECTED')).count(),
        'draft_or_verified_results': results.filter(publication_status__in=('DRAFT', 'VERIFIED')).count(),
        'alumni_records': alumni,
        'academic_performance_trend': [{'year_range': t['year_range'], 'pass_percentage':
                                        t['academic']['pass_percentage'], 'data_available':
                                        t['academic']['data_available']} for t in trends],
        'competitive_exam_trend': [{'year_range': t['year_range'], **t['competitive']} for t in trends],
        'sports_achievement_trend': [{'year_range': t['year_range'], **t['sports']} for t in trends],
        'totals': {
            'competitive_results_published': CompetitiveExamResult.all_objects.filter(
                school_id=school_id, result_status__in=('PUBLISHED', 'CORRECTED')).count(),
            'tournament_awards': TournamentAward.all_objects.filter(school_id=school_id, is_active=True).count(),
            'sports_achievements': SportsAchievement.all_objects.filter(school_id=school_id, is_active=True).count(),
        },
    }
