from school_attendance.utils import SchoolScopedManager  # batch 6

from datetime import timezone
from django.db import models

from school_profile.models import schoolDetails

class Item(models.Model):
    name = models.CharField(max_length=100)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)

    def __str__(self):
        return self.name

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

class ItemMonthlyStock(models.Model):
    MONTH_CHOICES = [
        ("Jan", "January"), ("Feb", "February"), ("Mar", "March"), ("Apr", "April"),
        ("May", "May"), ("Jun", "June"), ("Jul", "July"), ("Aug", "August"),
        ("Sep", "September"), ("Oct", "October"), ("Nov", "November"), ("Dec", "December"),
    ]
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='monthly_stocks')
    month = models.CharField(max_length=3, choices=MONTH_CHOICES)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    year = models.IntegerField(null=True, blank=True)
    quantity = models.FloatField()

    class Meta:
        unique_together = ('item', 'month', 'year')

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class ItemWasteMonthlyStock(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    month = models.CharField(max_length=10)
    year = models.IntegerField(null=True, blank=True)
    quantity = models.FloatField(default=0)

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)


class ItemUsage(models.Model):
    item = models.ForeignKey('Item', on_delete=models.CASCADE, related_name='usages')
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    quantity_used = models.FloatField()
    date = models.CharField(max_length=20)  
    time = models.CharField(max_length=20)  

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

from django.db import models

class DayMenu(models.Model):
    DAY_CHOICES = [
        ('Monday', 'Monday'),
        ('Tuesday', 'Tuesday'),
        ('Wednesday', 'Wednesday'),
        ('Thursday', 'Thursday'),
        ('Friday', 'Friday'),
        ('Saturday', 'Saturday'),
    ]
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    day = models.CharField(max_length=10, choices=DAY_CHOICES, unique=True)
    english_menu = models.TextField(blank=True,null=True)
    hindi_menu = models.TextField(blank=True,null=True)

    def __str__(self):
        return f"{self.day} Menu"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

# 