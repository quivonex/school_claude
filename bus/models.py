from school_attendance.fields import EncryptedCharField  # batch 7: Aadhaar encrypted at rest
from school_attendance.utils import SchoolScopedManager  # batch 6
from accounts.models import ProfileManager, ScopedProfileManager
import datetime
from django.db import models
from django.conf import settings
from django.db import models
from school_profile.models import schoolDetails

# Bus Model
class Bus(models.Model):
    owner=models.CharField(max_length=200,null=True, blank=True)
    vehicle_type=models.CharField(max_length=200,null=True, blank=True)
    insurance_no=models.CharField(max_length=200,null=True, blank=True)
    Chassis_no=models.CharField(max_length=200,null=True, blank=True)
    tranport_name=models.CharField(max_length=200,null=True, blank=True)
    rcbook_no=models.CharField(max_length=200,null=True, blank=True)
    bus_number = models.CharField(max_length=20)  # Bus number (e.g., "B-123")
    capacity = models.IntegerField(default=50)  # Seating capacity
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="buses")
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return f"Bus {self.bus_number}"
    
    def soft_delete(self):
        """Soft delete the route by setting is_active=False instead of deleting it."""
        self.is_active = False
        self.save()

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



# Driver Model
class Driver(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="drivers",null=True, blank=True,)
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=15)
    alternate_contact = models.CharField(max_length=15, null=True, blank=True)  # New field
    gender = models.CharField(max_length=10, choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')], null=True, blank=True)  # New field
    blood_group = models.CharField(max_length=5, null=True, blank=True)  # New field
    joining_date = models.DateField(null=True, blank=True)  # New field
    pan_number = models.CharField(max_length=10, null=True, blank=True)  # New field
    profile_photo = models.ImageField(upload_to='driver_photos/', null=True, blank=True)  # New field

    aadhar_card_number = EncryptedCharField(max_length=128, plain_max_length=12, null=True, blank=True)  # batch 7: encrypted
    address = models.TextField(null=True, blank=True)  # New field
    license_number = models.CharField(max_length=50)
    # Login account (username/password) lives on accounts.User. Optional for drivers.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='driver_profile',
    )
    objects = ScopedProfileManager()  # batch 6: + scoped to the request's school
    all_objects = ProfileManager()  # batch 6: unscoped (deliberate cross-school queries)
    # assigned_bus = models.ForeignKey(Bus, on_delete=models.SET_NULL, null=True, blank=True, related_name="driver")
    assigned_buses = models.ManyToManyField('Bus', related_name='drivers', blank=True)  # Changed to M2M
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    @property
    def username(self):
        """Login username now lives on accounts.User (read-only here)."""
        return self.user.username if self.user_id else None

    def soft_delete(self):
        """Soft delete the driver by setting is_active=False instead of deleting it."""
        self.is_active = False
        self.save()


class DriverAttendance(models.Model):
    user = models.ForeignKey(Driver, on_delete=models.CASCADE)
    date = models.DateField()
    in_time = models.CharField(max_length=20, blank=True, null=True)
    out_time = models.CharField(max_length=20, blank=True, null=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    photo = models.CharField(max_length=255, blank=True, null=True)
    out_photo = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        unique_together = ('user', 'date')
        db_table = 'attendance_driver'
        indexes = [  # batch 6
            models.Index(fields=["user", "date"]),
        ]

    def convert_to_12hr_format(self, time_str):
        if time_str:
            try:
                time_obj = datetime.strptime(time_str, '%H:%M:%S')
                return time_obj.strftime('%I:%M:%S %p')
            except ValueError:
                return None
        return None

    def __str__(self):
        return f"{self.user.name} - {self.date}"
    

# Route Model

class Route(models.Model):
    pickup_time = models.TimeField(null=True, blank=True,)  # Time the bus follows the route
    drop_time = models.TimeField(null=True, blank=True,)  # Time the bus follows the route
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    route_name = models.CharField(max_length=100)
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="route")
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return self.route_name

    
    def soft_delete(self):
        """Soft delete the route by setting is_active=False instead of deleting it."""
        self.is_active = False
        self.save()

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)



# Bus Stops Model

class BusStop(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    name = models.CharField(max_length=100)
    latitude = models.FloatField()
    longitude = models.FloatField()
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")
    stop_order = models.IntegerField()  # Order of the stop in the route
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    class Meta:
        ordering = ["stop_order"]

    def __str__(self):
        return self.name

    def soft_delete(self):
        """Soft delete the bus stop by setting is_active=False instead of deleting it."""
        self.is_active = False
        self.save()

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


# Real-Time Bus Location Model

class BusLocation(models.Model):
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="locations")
    latitude = models.FloatField()
    longitude = models.FloatField()
    timestamp = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    def __str__(self):
        return f"Location of {self.bus.bus_number} at {self.timestamp}"

    def soft_delete(self):
        """Soft delete the bus location by setting is_active=False instead of deleting it."""
        self.is_active = False
        self.save()