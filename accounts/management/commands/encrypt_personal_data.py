"""
Batch 7: encrypt the Aadhaar numbers already in the database.

    python manage.py encrypt_personal_data            # needs FIELD_ENCRYPTION_KEY in .env

Safe to run more than once (already-encrypted values stay the same).
Take a database backup first and keep FIELD_ENCRYPTION_KEY safe: without it the
numbers cannot be read back.
"""
from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from school_attendance.fields import EncryptedCharField, encryption_enabled


class Command(BaseCommand):
    help = 'Encrypt existing values of every EncryptedCharField (Aadhaar numbers).'

    def handle(self, *args, **options):
        if not encryption_enabled():
            raise CommandError('Set FIELD_ENCRYPTION_KEY first (see .env.example).')
        total = 0
        for model in apps.get_models():
            fields = [f for f in model._meta.concrete_fields if isinstance(f, EncryptedCharField)]
            if not fields or model._meta.proxy:
                continue
            manager = model._base_manager
            for field in fields:
                done = 0
                rows = manager.exclude(**{f'{field.attname}__isnull': True}).exclude(**{field.attname: ''})
                for pk, value in rows.values_list('pk', field.attname).iterator(chunk_size=500):
                    with transaction.atomic():
                        manager.filter(pk=pk).update(**{field.attname: value})  # saved encrypted
                    done += 1
                total += done
                self.stdout.write(f'{model._meta.label}.{field.name}: {done} row(s)')
        self.stdout.write(self.style.SUCCESS(f'Done: {total} value(s) encrypted.'))
