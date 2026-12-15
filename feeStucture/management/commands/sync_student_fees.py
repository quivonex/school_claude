from django.core.management.base import BaseCommand
from feeStucture.automatic import sync_structure
from feeStucture.models import FeeStructure


class Command(BaseCommand):
    help = 'Create missing annual fee records for eligible active students in open academic years.'

    def add_arguments(self, parser):
        parser.add_argument('--school', type=int)
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        structures = FeeStructure.all_objects.filter(year__status='OPEN', school__isnull=False)
        if options['school']:
            structures = structures.filter(school_id=options['school'])
        if not options['apply']:
            self.stdout.write(f'{structures.count()} open-year structures to check. Use --apply to create missing records.')
            return
        count = sum(sync_structure(pk) for pk in structures.values_list('pk', flat=True))
        self.stdout.write(self.style.SUCCESS(f'{count} missing fee records created; existing balances unchanged.'))
