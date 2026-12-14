from django.db import models
from django.core.validators import (
    RegexValidator,
    MinValueValidator,
    MaxValueValidator
)


# ==============================
# STATE MASTER
# ==============================

class State(models.Model):

    state_code = models.CharField(
        max_length=5,
        unique=True,
        help_text="Example: MH for Maharashtra"
    )

    state_name = models.CharField(
        max_length=100,
        unique=True
    )

    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'state_master'
        verbose_name = 'State'
        verbose_name_plural = 'States'
        ordering = ['state_name']

    def __str__(self):
        return f"{self.state_name} ({self.state_code})"


# ==============================
# DISTRICT MASTER
# ==============================

class District(models.Model):

    district_name = models.CharField(
        max_length=100
    )

    state = models.ForeignKey(
        State,
        on_delete=models.CASCADE,
        related_name='districts'
    )

    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'district_master'
        verbose_name = 'District'
        verbose_name_plural = 'Districts'
        ordering = ['district_name']

        constraints = [
            models.UniqueConstraint(
                fields=['state', 'district_name'],
                name='unique_district_per_state'
            )
        ]

    def __str__(self):
        return f"{self.district_name} ({self.state.state_name})"


# ==============================
# TALUKA MASTER
# ==============================

class Taluka(models.Model):

    taluka_name = models.CharField(
        max_length=100
    )

    state = models.ForeignKey(
        State,
        on_delete=models.CASCADE,
        related_name='talukas'
    )

    district = models.ForeignKey(
        District,
        on_delete=models.CASCADE,
        related_name='talukas'
    )

    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'taluka_master'
        verbose_name = 'Taluka'
        verbose_name_plural = 'Talukas'
        ordering = ['taluka_name']

        constraints = [
            models.UniqueConstraint(
                fields=['district', 'taluka_name'],
                name='unique_taluka_per_district'
            )
        ]

    def __str__(self):
        return (
            f"{self.taluka_name} - "
            f"{self.district.district_name}, "
            f"{self.state.state_name}"
        )


# ==============================
# LOCATION MASTER
# ==============================

class LocationMaster(models.Model):

    # Original CSV Record ID

    source_id = models.BigIntegerField(
        unique=True
    )

    pincode = models.CharField(
        max_length=6,
        db_index=True,
        validators=[
            RegexValidator(
                regex=r'^[1-9][0-9]{5}$',
                message="Enter valid 6-digit PIN code."
            )
        ]
    )

    office_name = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    locality = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    office_type = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    office_type_label = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    is_delivery = models.BooleanField(
        null=True,
        blank=True
    )

    country = models.CharField(
        max_length=100,
        default="India"
    )

    state = models.ForeignKey(
        State,
        on_delete=models.PROTECT,
        related_name='locations',
        null=True,
        blank=True
    )

    district = models.ForeignKey(
        District,
        on_delete=models.PROTECT,
        related_name='locations',
        null=True,
        blank=True
    )

    taluka = models.ForeignKey(
        Taluka,
        on_delete=models.PROTECT,
        related_name='locations',
        null=True,
        blank=True
    )

    head_office = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    division = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    region = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    circle = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-90),
            MaxValueValidator(90)
        ]
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(-180),
            MaxValueValidator(180)
        ]
    )

    is_active = models.BooleanField(
        default=True
    )

    flag = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:

        db_table = 'location_master'

        verbose_name = 'Location Master'

        verbose_name_plural = 'Location Masters'

        ordering = ['pincode', 'locality']

    def __str__(self):

        return (
            f"{self.pincode} - "
            f"{self.locality or self.office_name}"
        )