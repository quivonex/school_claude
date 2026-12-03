"""
Batch 9 - sports: sports / grounds, availability, bookings (overlaps), teams and players,
tournaments, participants, fixtures, scheduling conflicts, scores, draws, standings, winners,
achievements, history and reports.
"""
from datetime import date

from sports_management.models import (Ground, GroundBooking, GroundMaintenance, MatchResult, MatchResultRevision,
                                      SportMaster, SportsMatch, SportsTeam, TeamMember, Tournament, TournamentAward,
                                      TournamentTeamRegistration)

from .batch9_helpers import Batch9Base


class SportsBase(Batch9Base):

    def setUp(self):
        super().setUp()
        self.football = SportMaster.objects.create(school=self.school, sport_name='Football', sport_code='FB',
                                                   participation_type='TEAM', scoring_format='GOALS',
                                                   minimum_players=1, maximum_players=3)
        self.ground = Ground.objects.create(school=self.school, ground_name='Main ground', ground_code='MAIN')

    def team(self, code, members=(), category='SCHOOL', **extra):
        team = SportsTeam.objects.create(school=self.school, academic_year=self.year, sport=self.football,
                                         team_name=f'Team {code}', team_code=code, team_category=category,
                                         is_external=category == 'EXTERNAL', **extra)
        for student in members:
            TeamMember.objects.create(school=self.school, academic_year=self.year, team=team, student=student,
                                      joining_date=date(2026, 6, 10))
        return team

    def tournament(self, ttype='LEAGUE', status='SCHEDULED', **extra):
        return Tournament.objects.create(school=self.school, academic_year=self.year, sport=self.football,
                                         tournament_name='Inter-house', tournament_code=f'T{ttype[:3]}',
                                         tournament_type=ttype, start_date=date(2026, 12, 1),
                                         end_date=date(2026, 12, 20), status=status, coordinator=self.t1,
                                         tie_breakers=['points', 'score_difference', 'score_for'], **extra)

    def enter(self, tournament, team):
        return TournamentTeamRegistration.objects.create(school=self.school, academic_year=self.year,
                                                         tournament=tournament, team=team,
                                                         registration_status='APPROVED', roster_confirmed=True)

    def book(self, start, end, day='2026-12-05', user=('adm', 'Admin@12345')):
        return self.post('/sports_management/booking/create/', {
            'ground_id': self.ground.id, 'booking_date': day, 'start_time': start, 'end_time': end}, user)


class GroundAndBookingTests(SportsBase):

    def test_sport_and_ground_creation(self):
        res = self.post('/sports_management/sport/create/', {'sport_name': 'Kabaddi', 'sport_code': 'kbd',
                                                             'scoring_format': 'POINTS', 'minimum_players': 7,
                                                             'maximum_players': 12}, ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        res = self.client.post('/sports_management/sport/create/', {'sport_name': 'Kabaddi 2', 'sport_code': 'KBD'},
                               format='json')
        self.assertEqual(res.status_code, 409)
        res = self.client.post('/sports_management/sport/create/', {'sport_name': 'Bad', 'sport_code': 'BAD',
                                                                    'minimum_players': 5, 'maximum_players': 2},
                               format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post('/sports_management/ground/create/', {'ground_name': 'Hall', 'ground_code': 'hall',
                                                                     'ground_type': 'INDOOR',
                                                                     'supported_sport_ids': [self.football.id]},
                               format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['supported_sports'][0]['sport_name'], 'Football')

    def test_overlapping_bookings_are_refused(self):
        self.assertEqual(self.book('16:00', '17:00').status_code, 201)
        res = self.book('16:30', '17:30')
        self.assertEqual(res.status_code, 409)
        self.assertIn('start_time', res.data['errors'])
        self.assertEqual(self.book('17:00', '18:00').status_code, 201)     # back-to-back is fine
        self.assertEqual(self.book('18:00', '17:00').status_code, 400)     # end before start
        self.assertEqual(GroundBooking.objects.filter(booking_status='CONFIRMED').count(), 2)

    def test_pending_teacher_booking_is_checked_again_on_confirmation(self):
        res = self.book('10:00', '11:00', user=('t1', 'Teach@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['booking_status'], 'PENDING')
        pending_id = res.data['data']['id']
        self.assertEqual(self.book('10:30', '11:30').status_code, 201)      # admin takes the slot
        res = self.client.post('/sports_management/booking/confirm/', {'id': pending_id}, format='json')
        self.assertEqual(res.status_code, 409)

    def test_maintenance_and_unavailable_grounds_cannot_be_booked(self):
        GroundMaintenance.objects.create(school=self.school, ground=self.ground, start_date=date(2026, 12, 4),
                                         end_date=date(2026, 12, 6), reason='Re-turfing')
        res = self.book('09:00', '10:00')
        self.assertEqual(res.status_code, 409)
        res = self.client.post('/sports_management/ground/availability/', {'ground_id': self.ground.id,
                                                                          'date': '2026-12-05'}, format='json')
        self.assertFalse(res.data['data']['available'])
        Ground.objects.filter(pk=self.ground.pk).update(availability_status='UNAVAILABLE')
        self.assertEqual(self.book('09:00', '10:00', day='2026-12-10').status_code, 409)

    def test_calendar_and_utilization(self):
        self.book('16:00', '18:00')
        res = self.client.post('/sports_management/booking/calendar/', {'date_from': '2026-12-01',
                                                                        'date_to': '2026-12-31'}, format='json')
        self.assertEqual(len(res.data['data']['days']['2026-12-05']), 1)
        res = self.client.post('/sports_management/report/ground-utilization/', {
            'date_from': '2026-12-01', 'date_to': '2026-12-31'}, format='json')
        self.assertEqual(res.data['data']['results'][0]['booked_hours'], 2.0)
        self.login_as('s1', 'Stud@12345')
        self.assertEqual(self.client.post('/sports_management/booking/calendar/', {
            'date_from': '2026-12-01', 'date_to': '2026-12-31'}, format='json').status_code, 403)


class TeamTests(SportsBase):

    def test_team_categories_are_validated(self):
        self.as_admin()
        base = {'academic_year_id': self.year.id, 'sport_id': self.football.id, 'team_name': 'X'}
        res = self.client.post('/sports_management/team/create/', {**base, 'team_code': 'D8', 'team_category':
                                                                   'DIVISION', 'standard': '8'}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('division', res.data['errors'])
        res = self.client.post('/sports_management/team/create/', {**base, 'team_code': 'EXT', 'team_category':
                                                                   'EXTERNAL'}, format='json')
        self.assertIn('external_institution', res.data['errors'])
        res = self.client.post('/sports_management/team/create/', {**base, 'team_code': 'U14', 'team_category':
                                                                   'AGE_GROUP', 'age_group': 'Under 14',
                                                                   'coach_id': self.t1.id}, format='json')
        self.assertEqual(res.status_code, 201, res.data)

    def test_players_duplicates_eligibility_jersey_and_size(self):
        team = self.team('D8A', category='DIVISION', standard='8', division='A', coach=self.t1)
        url = '/sports_management/team-member/add/'
        res = self.post(url, {'team_id': team.id, 'players': [{'student_id': self.s1.id, 'jersey_number': '7'}]},
                        ('t1', 'Teach@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        res = self.client.post(url, {'team_id': team.id, 'players': [{'student_id': self.s1.id}]}, format='json')
        self.assertEqual(res.status_code, 400)                                   # already in the team
        res = self.client.post(url, {'team_id': team.id, 'players': [
            {'student_id': self.s2.id, 'jersey_number': '7'}]}, format='json')
        self.assertEqual(res.status_code, 400)                                   # jersey taken
        res = self.client.post(url, {'team_id': team.id, 'players': [{'student_id': self.s3.id}]}, format='json')
        self.assertEqual(res.status_code, 400)                                   # 8B student in an 8A team
        self.assertEqual(self.post(url, {'team_id': team.id, 'players': [{'student_id': self.s2.id}]},
                                   ('t2', 'Teach@12345')).status_code, 403)       # not the coach
        Team = SportsTeam   # noqa: N806
        Team.objects.filter(pk=team.pk).update(team_category='SCHOOL')
        SportMaster.objects.filter(pk=self.football.pk).update(maximum_players=2)
        res = self.post(url, {'team_id': team.id, 'players': [{'student_id': self.s2.id}, {'student_id': self.s3.id}]},
                        ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 400)                                   # squad too large

    def test_external_team_has_no_students(self):
        team = self.team('OPP', category='EXTERNAL', external_institution='City School')
        res = self.post('/sports_management/team-member/add/', {'team_id': team.id, 'players': [
            {'student_id': self.s1.id}]}, ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 409)

    def test_captain_assignment_and_history_after_removal(self):
        team = self.team('HOUSE', [self.s1, self.s2], category='HOUSE', house_name='Red')
        self.as_admin()
        res = self.client.post('/sports_management/team/roles/', {'id': team.id, 'captain_id': self.s3.id},
                               format='json')
        self.assertEqual(res.status_code, 400)                                   # not a member
        res = self.client.post('/sports_management/team/roles/', {'id': team.id, 'captain_id': self.s1.id,
                                                                  'vice_captain_id': self.s2.id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(TeamMember.objects.get(team=team, student=self.s1).player_role, 'CAPTAIN')
        member = TeamMember.objects.get(team=team, student=self.s1)
        res = self.client.post('/sports_management/team-member/remove/', {'id': member.id,
                                                                          'remarks': 'Left the school'}, format='json')
        self.assertEqual(res.status_code, 200)
        member.refresh_from_db()
        team.refresh_from_db()
        self.assertEqual((member.membership_status, team.captain_id), ('REMOVED', None))
        res = self.client.post('/sports_management/team/history/', {'id': team.id}, format='json')
        self.assertEqual(len(res.data['data']['roster']), 2)                     # history kept


class TournamentTests(SportsBase):

    def setUp(self):
        super().setUp()
        self.red = self.team('RED', [self.s1])
        self.blue = self.team('BLUE', [self.s2])
        self.green = self.team('GREEN', [self.s3])

    def test_participant_registration_rules(self):
        tournament = self.tournament(status='REGISTRATION_OPEN')
        url = '/sports_management/tournament/team-register/'
        res = self.post(url, {'tournament_id': tournament.id, 'team_id': self.red.id}, ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(self.client.post(url, {'tournament_id': tournament.id, 'team_id': self.red.id},
                                          format='json').status_code, 409)
        chess = SportMaster.objects.create(school=self.school, sport_name='Chess', sport_code='CH',
                                           participation_type='BOTH')
        other = SportsTeam.objects.create(school=self.school, academic_year=self.year, sport=chess, team_name='C',
                                          team_code='C1')
        self.assertEqual(self.client.post(url, {'tournament_id': tournament.id, 'team_id': other.id},
                                          format='json').status_code, 400)       # another sport
        reg = TournamentTeamRegistration.objects.get(tournament=tournament, team=self.red)
        decide = '/sports_management/tournament/participant-decision/'
        res = self.client.post(decide, {'id': reg.id, 'participant_type': 'TEAM', 'registration_status': 'APPROVED'},
                               format='json')
        self.assertEqual(res.status_code, 409)                                   # roster not confirmed
        member = TeamMember.objects.get(team=self.red)
        self.client.post('/sports_management/tournament/roster-confirm/', {'id': reg.id,
                                                                           'team_member_ids': [member.id]},
                         format='json')
        res = self.client.post(decide, {'id': reg.id, 'participant_type': 'TEAM', 'registration_status': 'APPROVED'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)

    def test_scheduling_conflicts(self):
        tournament = self.tournament()
        a, b, c = self.enter(tournament, self.red), self.enter(tournament, self.blue), self.enter(tournament,
                                                                                                    self.green)
        url = '/sports_management/match/create/'
        body = {'tournament_id': tournament.id, 'team_a_registration_id': a.id, 'team_b_registration_id': a.id}
        self.assertEqual(self.post(url, body, ('adm', 'Admin@12345')).status_code, 400)   # against itself
        slot = {'ground_id': self.ground.id, 'match_date': '2026-12-05', 'start_time': '09:00', 'end_time': '10:00'}
        res = self.client.post(url, {**body, 'team_b_registration_id': b.id, **slot}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(GroundBooking.objects.filter(booking_purpose='MATCH', booking_status='CONFIRMED').exists())
        res = self.client.post(url, {'tournament_id': tournament.id, 'team_a_registration_id': b.id,
                                     'team_b_registration_id': c.id, 'match_date': '2026-12-05',
                                     'start_time': '09:30', 'end_time': '10:30'}, format='json')
        self.assertEqual(res.status_code, 409)                                   # blue already plays
        other_ground = Ground.objects.create(school=self.school, ground_name='Back', ground_code='BACK')
        res = self.client.post(url, {'tournament_id': tournament.id, 'team_a_registration_id': c.id,
                                     'team_b_registration_id': b.id, 'ground_id': self.ground.id,
                                     'match_date': '2026-12-05', 'start_time': '09:30', 'end_time': '10:30'},
                               format='json')
        self.assertEqual(res.status_code, 409)                                   # ground taken
        self.assertTrue(other_ground.pk)

    def test_scores_draws_standings_and_publication(self):
        tournament = self.tournament()
        for team in (self.red, self.blue, self.green):
            self.enter(tournament, team)
        res = self.post('/sports_management/fixture/generate/', {'tournament_id': tournament.id},
                        ('t1', 'Teach@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(SportsMatch.objects.filter(tournament=tournament).count(), 3)
        m1 = SportsMatch.objects.get(tournament=tournament, team_a__in=[self.red, self.blue],
                                     team_b__in=[self.red, self.blue])
        url = '/sports_management/result/score-entry/'
        bad = [
            {'team_a_score': -1, 'team_b_score': 0, 'result_type': 'WIN', 'winner_team_id': m1.team_a_id},
            {'team_a_score': 1, 'team_b_score': 2, 'result_type': 'WIN', 'winner_team_id': m1.team_a_id},
            {'team_a_score': 1, 'team_b_score': 1, 'result_type': 'DRAW', 'winner_team_id': m1.team_a_id},
            {'team_a_score': 2, 'team_b_score': 1, 'result_type': 'WIN', 'winner_team_id': self.green.id},
            {'team_a_score': 2, 'result_type': 'WIN', 'winner_team_id': m1.team_a_id},
        ]
        for body in bad:
            self.assertEqual(self.client.post(url, {'match_id': m1.id, **body}, format='json').status_code, 400, body)
        res = self.client.post(url, {'match_id': m1.id, 'team_a_score': 1, 'team_b_score': 1, 'result_type': 'DRAW'},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        result = MatchResult.objects.get(match=m1)
        standings = self.client.post('/sports_management/tournament/standings/', {'tournament_id': tournament.id},
                                     format='json').data['data']['groups']['ALL']
        self.assertTrue(all(row['played'] == 0 for row in standings))            # draft results do not count
        self.login_as('t1', 'Teach@12345')
        self.assertEqual(self.client.post('/sports_management/result/publish/', {'id': result.id},
                                          format='json').status_code, 403)       # admins verify / publish
        self.as_admin()
        self.assertEqual(self.client.post('/sports_management/result/publish/', {'id': result.id},
                                          format='json').status_code, 409)       # not verified yet
        self.client.post('/sports_management/result/verify/', {'id': result.id}, format='json')
        self.assertEqual(self.client.post('/sports_management/result/publish/', {'id': result.id},
                                          format='json').status_code, 200)
        standings = {row['team_id']: row for row in self.client.post(
            '/sports_management/tournament/standings/', {'tournament_id': tournament.id},
            format='json').data['data']['groups']['ALL']}
        self.assertEqual((standings[self.red.id]['draws'], standings[self.red.id]['points']), (1, 1))
        self.assertEqual(standings[self.green.id]['played'], 0)
        m1.refresh_from_db()
        self.assertEqual(m1.match_status, 'COMPLETED')
        # correction keeps the old version
        res = self.client.post('/sports_management/result/correct/', {
            'id': result.id, 'reason': 'Referee report corrected', 'team_a_score': 2, 'team_b_score': 1,
            'result_type': 'WIN', 'winner_team_id': m1.team_a_id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(MatchResultRevision.objects.get(result=result).previous_snapshot['result_type'], 'DRAW')

    def test_sport_specific_scoring(self):
        cricket = SportMaster.objects.create(school=self.school, sport_name='Cricket', sport_code='CR',
                                             scoring_format='RUNS_WICKETS', maximum_players=15)
        badminton = SportMaster.objects.create(school=self.school, sport_name='Badminton', sport_code='BD',
                                               scoring_format='SETS', maximum_players=2)

        def match_for(sport):
            x = SportsTeam.objects.create(school=self.school, academic_year=self.year, sport=sport, team_name='X',
                                          team_code=f'X{sport.sport_code}')
            y = SportsTeam.objects.create(school=self.school, academic_year=self.year, sport=sport, team_name='Y',
                                          team_code=f'Y{sport.sport_code}')
            return SportsMatch.objects.create(school=self.school, academic_year=self.year, sport=sport, team_a=x,
                                              team_b=y)
        self.as_admin()
        url = '/sports_management/result/score-entry/'
        m = match_for(cricket)
        res = self.client.post(url, {'match_id': m.id, 'detailed_score': {'team_a': {'runs': 140, 'wickets': 11},
                                                                          'team_b': {'runs': 120, 'wickets': 10}},
                                     'winner_team_id': m.team_a_id}, format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post(url, {'match_id': m.id, 'detailed_score': {
            'team_a': {'runs': 140, 'wickets': 6, 'overs': 20}, 'team_b': {'runs': 120, 'wickets': 10, 'overs': 18.4}},
            'winner_team_id': m.team_a_id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['team_a_score'], '140.00')
        m = match_for(badminton)
        res = self.client.post(url, {'match_id': m.id, 'detailed_score': {'sets': [[21, 21]]},
                                     'winner_team_id': m.team_a_id}, format='json')
        self.assertEqual(res.status_code, 400)
        res = self.client.post(url, {'match_id': m.id, 'detailed_score': {'sets': [[21, 15], [18, 21], [21, 19]]},
                                     'winner_team_id': m.team_a_id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['data']['team_a_score'], res.data['data']['team_b_score']), ('2.00', '1.00'))

    def test_knockout_fixture_with_a_bye(self):
        tournament = self.tournament('KNOCKOUT')
        for seed, team in enumerate((self.red, self.blue, self.green), start=1):
            reg = self.enter(tournament, team)
            reg.seed = seed
            reg.save()
        res = self.post('/sports_management/fixture/generate/', {'tournament_id': tournament.id},
                        ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 201, res.data)
        final = SportsMatch.objects.get(tournament=tournament, round_name='Final')
        self.assertEqual(final.team_a_id, self.red.id)                           # seed 1 had the bye
        self.assertEqual(SportsMatch.objects.filter(tournament=tournament, round_name='Semi-final').count(), 2)
        self.assertEqual(self.client.post('/sports_management/fixture/generate/', {'tournament_id': tournament.id},
                                          format='json').status_code, 409)       # no duplicate fixtures

    def test_winners_must_be_participants(self):
        tournament = self.tournament()
        self.enter(tournament, self.red)
        url = '/sports_management/award/create/'
        base = {'academic_year_id': self.year.id, 'tournament_id': tournament.id, 'award_date': '2026-12-20'}
        res = self.post(url, {**base, 'award_category': 'WINNER', 'team_id': self.blue.id}, ('adm', 'Admin@12345'))
        self.assertEqual(res.status_code, 400)                                   # blue did not take part
        res = self.client.post(url, {**base, 'award_category': 'WINNER', 'team_id': self.red.id, 'medal_type': 'GOLD'},
                               format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['data']['position'], 1)
        self.enter(tournament, self.green)
        res = self.client.post(url, {**base, 'award_category': 'WINNER', 'team_id': self.green.id}, format='json')
        self.assertEqual(res.status_code, 409)
        res = self.client.post(url, {**base, 'award_category': 'WINNER', 'team_id': self.green.id,
                                     'allow_shared_position': True}, format='json')
        self.assertEqual(res.status_code, 201)
        res = self.client.post('/sports_management/report/winners/', {'academic_year_id': self.year.id},
                               format='json')
        self.assertEqual(res.data['data']['pagination']['count'], 2)
        self.login_as('t1', 'Teach@12345')
        self.assertEqual(self.client.post(url, {**base, 'award_category': 'RUNNER_UP', 'team_id': self.red.id},
                                          format='json').status_code, 403)

    def test_individual_achievement_and_student_history(self):
        self.as_admin()
        res = self.client.post('/sports_management/achievement/create/', {
            'academic_year_id': self.year.id, 'student_id': self.s1.id, 'achievement_name': 'District 100 m',
            'competition_level': 'DISTRICT', 'position': 2, 'medal_type': 'SILVER', 'achievement_date': '2026-11-20',
            'external_reference': 'DSO letter 44'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.login_as('s1', 'Stud@12345')
        res = self.client.post('/sports_management/student/history/', {'student_id': self.s1.id}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['data']['achievements'][0]['medal_type'], 'SILVER')
        self.assertEqual(len(res.data['data']['team_memberships']), 1)
        res = self.client.post('/sports_management/student/history/', {'student_id': self.s2.id}, format='json')
        self.assertEqual(res.status_code, 403)
        self.login_as('adm2', 'Admin@12345')
        res = self.client.post('/sports_management/team/retrieve/', {'id': self.red.id}, format='json')
        self.assertEqual(res.status_code, 403)
        self.assertEqual(TournamentAward.objects.count(), 0)
