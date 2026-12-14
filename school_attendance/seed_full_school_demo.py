"""School ERP additive demo seeder for an existing DEBUG database. Run: python manage.py shell -c "exec(open('school_attendance/seed_complete_school_demo.py',encoding='utf-8').read())"
Uses Django's installed models and produces a model-by-model coverage report. Not a substitute for API workflow tests.
"""
import os, random, uuid, traceback
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models, transaction, connection
from django.utils import timezone

if os.getenv('ALLOW_SCHOOL_DEMO_SEED') != 'YES' or not settings.DEBUG:
    raise RuntimeError('Only isolated DEBUG test DB allowed. Set ALLOW_SCHOOL_DEMO_SEED=YES.')
User = get_user_model()
from school_profile.models import Trust, schoolDetails
if os.getenv('CONFIRM_EXISTING_DB_BACKUP') != 'YES':
    raise RuntimeError('Backup your database first, then set CONFIRM_EXISTING_DB_BACKUP=YES.')
if os.getenv('RUN_SCHOOL_DEMO_SEED') != 'YES':
    print('DRY RUN: no data changed. To insert new records, set RUN_SCHOOL_DEMO_SEED=YES.')
    print('Target DB:', connection.settings_dict.get('NAME'))
    raise SystemExit(0)
if Trust.objects.filter(registration_number='SAFE-DEMO-TRUST-2026').exists() or schoolDetails.objects.filter(register_number='SAFEDEMO2026').exists():
    raise RuntimeError('This demo school already exists. Refusing to run again to avoid duplicates.')
random.seed(47)
counts = Counter()
failures = {}
created_objects = {}

# Institution and 2026-27 baseline; no S3 uploads.
with transaction.atomic():
    trust = Trust.objects.create(name='Safe Demo Education Trust', registration_number='SAFE-DEMO-TRUST-2026',
        established_date=date(2010, 6, 1), trustee_name='Demo Trustee', address='Satara, Maharashtra',
        contact_email='trust@example.com', flag=True, is_active=True)
    school = schoolDetails.objects.create(school_name='Safe Demo School', register_number='SAFEDEMO2026',
        email_id='school@example.com', contact_number='9000000000', address='Satara, Maharashtra',
        pin_code='415001', affilation_number='12345678901', school_index_number='1234567',
        trust_name=trust.name, trust=trust, school_establish_year=2010, principle_name='Demo Principal',
        board_name='State Board', school_type='Private', flag=True, is_active=True)
    created_objects[Trust] = [trust]
    created_objects[schoolDetails] = [school]
    counts['school_profile.Trust'] += 1
    counts['school_profile.schoolDetails'] += 1

roles = [('superadmin','SUPERADMIN',1),('admin','ADMIN',2),('teacher','TEACHER',6),
         ('student','STUDENT',30),('staff','STAFF',3),('driver','DRIVER',2)]
users_by_role = {}
for label, role, number in roles:
    users_by_role[role] = []
    for i in range(number):
        username = f'safedemo_{label}' if i == 0 else f'safedemo_{label}{i+1:03d}'
        user = User(username=username, role=role, full_name=f'Demo {label.title()} {i+1}',
            email=f'{username}@example.com', school=None if role=='SUPERADMIN' else school,
            is_active=True, flag=True, is_staff=role=='SUPERADMIN', is_superuser=role=='SUPERADMIN')
        user.set_password(f'{label}@123')
        if User.objects.filter(username=username).exists():
            raise RuntimeError(f'Username already exists: {username}. No existing user was changed.')
        user.save()
        users_by_role[role].append(user)
        counts['accounts.User'] += 1
created_objects[User] = [u for v in users_by_role.values() for u in v]

# Never fabricate authentication, consent, audit, OTP, payment gateway or destructive records.
SKIP_APPS = {'admin','auth','contenttypes','sessions','authtoken','token_blacklist'}
SKIP_PARTS = ('audit','otp','token','consent','erasure','passwordreset','emailotp',
              'historicalimportjob','revision','appupdate','fcmdevice')
# Leave financial transactions and immutable history to official workflows.
WORKFLOW_PARTS = ('payment','refund','transaction','feeinstallment','feerecorddetail',
                  'marksentry','finalacademicresult','paperresult','examresult','matchresult')

def manager(model):
    return getattr(model, 'all_objects', model._base_manager)

def candidates_for(model):
    if model in created_objects:
        return created_objects[model]
    # Never attach synthetic demo records to existing real records.
    return []

def choose_relation(field, i):
    target = field.remote_field.model
    if target is User:
        name = (field.name + ' ' + field.model.__name__).lower()
        role = next((r for n,r in [('teacher','TEACHER'),('student','STUDENT'),('driver','DRIVER'),
                  ('staff','STAFF'),('admin','ADMIN')] if n in name), None)
        options = users_by_role.get(role) if role else users_by_role['ADMIN']
    else:
        options = candidates_for(target)
    if not options:
        return None
    # For one-to-one user links, allocate unique users.
    if isinstance(field, models.OneToOneField):
        used = set()
        try:
            used = set(manager(field.model).exclude(**{field.name:None}).values_list(field.attname, flat=True))
        except Exception:
            pass
        options = [o for o in options if o.pk not in used]
    return options[i % len(options)] if options else None

def sample(field, i, model):
    name = field.name.lower()
    mx = getattr(field,'max_length',None)
    if isinstance(field,(models.ForeignKey,models.OneToOneField)):
        return choose_relation(field,i)
    if field.choices:
        options = [v for v, label in field.flatchoices if v not in (None,'')]
        if options: return options[i%len(options)]
    if isinstance(field,models.BooleanField): return name in ('is_active','flag','active','is_available','available')
    if isinstance(field,models.DateTimeField): return timezone.now()-timedelta(days=i%20)
    if isinstance(field,models.DateField):
        if 'birth' in name: return date(2012, 1, 1)+timedelta(days=i%2000)
        if 'end' in name or 'due' in name or 'return' in name: return date(2027, 3, 31)
        return date(2026, 7, 1)+timedelta(days=i%100)
    if isinstance(field,models.TimeField): return time(9+(i%7),0)
    if isinstance(field,models.DurationField): return timedelta(minutes=45)
    if isinstance(field,models.DecimalField):
        if 'latitude' in name: return Decimal('17.680500')
        if 'longitude' in name: return Decimal('74.018300')
        return Decimal('100.00')
    if isinstance(field,models.FloatField): return 10.0
    if isinstance(field,models.PositiveIntegerField): return i+1
    if isinstance(field,models.IntegerField): return i+1
    if isinstance(field,models.JSONField): return []
    if isinstance(field,models.UUIDField): return uuid.uuid4()
    if isinstance(field,models.EmailField): return f'demo{i+1}.{model.__name__.lower()}@example.com'[:mx]
    if isinstance(field,models.URLField): return 'https://example.com'
    if isinstance(field,(models.FileField,models.ImageField)): return None
    if isinstance(field,(models.CharField,models.TextField)):
        if 'aadhaar' in name or 'aadhar' in name: s=f'{900000000000+i:012d}'
        elif 'email' in name: s=f'demo{i+1}@example.com'
        elif 'phone' in name or 'mobile' in name or 'contact' in name: s=f'{9000000000+i%999999999}'
        elif 'pin_code' in name or 'pincode' in name: s='415001'
        elif 'gender' in name: s='Male' if i%2 else 'Female'
        elif 'academic_year' in name or 'year_range' in name: s='2026-2027'
        elif 'isbn' in name: s=f'978{i+1000000000:010d}'
        elif 'registration' in name or 'register' in name or 'code' in name or 'number' in name: s=f'TEST{i+100000:08d}'
        elif 'standard' in name: s=str(1+i%10)
        elif 'division' in name: s='A' if i%2==0 else 'B'
        elif 'roll' in name: s=str(1+i%50)
        elif 'first_name' in name: s=['Aarav','Isha','Rohan','Siya','Ved','Anaya'][i%6]
        elif 'last_name' in name: s=['Patil','Jadhav','Shinde','Pawar'][i%4]
        elif 'name' in name or 'title' in name: s=f'Demo {model.__name__} {i+1}'
        elif 'status' in name: s='Active'
        else: s=f'Demo {model.__name__} {i+1}'
        return s[:mx] if mx else s
    return None

# Parent-first seeding with repeated passes for FK dependencies.
models_to_seed = []
for model in apps.get_models():
    label = model._meta.label_lower
    if model in (User,Trust,schoolDetails) or model._meta.proxy or model._meta.auto_created or not model._meta.managed: continue
    if model._meta.app_label in SKIP_APPS or any(x in label for x in SKIP_PARTS+WORKFLOW_PARTS): continue
    models_to_seed.append(model)

# A larger demo dataset for the key UI screens, modest counts elsewhere.
def target_count(model):
    name = model.__name__.lower()
    if name in ('studentprofile','admission','studentenrollment'): return 30
    if name in ('teacherprofile',): return 6
    if name in ('schoolstaffprofile',): return 3
    if name in ('driver',): return 2
    if name in ('classroom',): return 6
    if name in ('subjectmaster','book','studentattendance','teacherattendance','homeworkdetails'): return 12
    if name == 'academicyear': return 1
    return 2

for attempt in range(12):
    made_this_round = 0
    for model in models_to_seed:
        label = model._meta.label
        goal = target_count(model)
        existing = created_objects.get(model, [])
        if len(existing) >= goal: continue
        # Each model is seeded once after its dependencies are available.
        if existing: continue
        batch = []
        for i in range(goal):
            values = {}
            blocked = []
            for f in model._meta.concrete_fields:
                if f.primary_key and isinstance(f,(models.AutoField,models.BigAutoField)): continue
                if f.auto_created or getattr(f,'generated',False): continue
                if isinstance(f,(models.FileField,models.ImageField)):
                    if not f.blank and not f.null: blocked.append(f.name)
                    continue
                if f.has_default() and not f.unique and not isinstance(f,(models.ForeignKey,models.OneToOneField)):
                    continue
                value = sample(f,i+5000,model)
                if value is None:
                    if not f.null and not f.blank and not f.has_default(): blocked.append(f.name)
                    continue
                values[f.name] = value
            if blocked:
                failures[label] = 'Unresolved required fields: '+', '.join(blocked)
                break
            try:
                with transaction.atomic():
                    obj = model(**values)
                    obj.full_clean()
                    obj.save(force_insert=True)
                batch.append(obj)
                counts[label] += 1
            except Exception as exc:
                failures[label] = f'{type(exc).__name__}: {str(exc)[:220]}'
                break
        if batch:
            created_objects[model] = batch
            made_this_round += len(batch)
            if len(batch)==goal: failures.pop(label,None)
    if not made_this_round: break

# Clear and honest coverage report.
print('\n'+'='*80)
print('SCHOOL ERP TEST DATABASE SEED REPORT')
print('Database:', connection.settings_dict.get('NAME'))
print('CREATED total:',sum(counts.values()),'records in',len(counts),'models')
for label, n in sorted(counts.items()): print(f'CREATED {label}: {n}')
print('\nUNPOPULATED / PARTIAL models:')
for model in models_to_seed:
    label=model._meta.label
    actual=len(created_objects.get(model,[]))
    if actual<target_count(model): print(f'PARTIAL {label}: {actual}/{target_count(model)} - {failures.get(label,"not created")}')
print('\nINTENTIONALLY EXCLUDED: auth tokens, OTP, audit, consent, payment/financial transactions, revisions, and result workflows.')
print('All data is synthetic. Existing rows were not deliberately updated or deleted.')
print('This is BEST-EFFORT model coverage, NOT a guarantee of fully functional module workflows.')
print('Demo usernames begin with safedemo_; password is <role>@123 (local test only).')
