from school_attendance.utils import SchoolScopedManager  # batch 6
import secrets
from django.db import models
from school_profile.models import schoolDetails,AdminProfile  # ✅ Ensure correct model import

class AdmissionBrochure(models.Model):
    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Approved", "Approved"),
        ("Rejected", "Rejected"),
    ]
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Pending")
    
    rejection_reason = models.TextField(blank=True, null=True)
    # School Details
    brochure_id = models.CharField(max_length=20, unique=True, editable=False)  
    school_id = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="admissions")  # ✅ Corrected FK

    # Student Information
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True, null=True)  # Optional
    last_name = models.CharField(max_length=100)
    
    previous_school_name = models.CharField(max_length=255, blank=True, null=True)  # If applicable
    previous_standard = models.CharField(max_length=50, blank=True, null=True)  # If applicable
    
    last_year_marksheet = models.FileField(upload_to="admissions/marksheets/", blank=True, null=True)
    last_year_percentage = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    grade = models.CharField(max_length=10, blank=True, null=True)

    dob = models.DateField()
    gender = models.CharField(max_length=10, choices=[("Male", "Male"), ("Female", "Female"), ("Other", "Other")])
    religion = models.CharField(max_length=50)
    caste = models.CharField(max_length=50)
    category = models.CharField(max_length=50)
    mother_tongue = models.CharField(max_length=50)

    # Parent Details
    parents_full_name = models.CharField(max_length=255)
    parents_occupation = models.CharField(max_length=255)
    email = models.EmailField(null=True, blank=True)  # <- Added email field
    # Contact Details
    contact_number = models.CharField(max_length=15)
    alt_contact_number = models.CharField(max_length=15, blank=True, null=True)

    # Address
    permanent_address = models.TextField()
    pin_code = models.CharField(max_length=10)

    # Documents
    transfer_certificate = models.FileField(upload_to="admissions/transfer_certificates/", blank=True, null=True)
    class_applying_for = models.CharField(max_length=50)
    student_photo = models.ImageField(upload_to="admissions/photos/",blank=True, null=True)

    # Agreements
    confirm_information = models.BooleanField(default=True)  # ✅ Checkbox
    agree_to_rules = models.BooleanField(default=True)  # ✅ Checkbox

    # Signature
    parent_signature = models.FileField(upload_to="admissions/signatures/", blank=True, null=True)

    created_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, related_name='admissions_created_by', null=True, blank=True)  # batch 6: was default=1
    is_paydone=models.BooleanField(default=False)
    payment=models.CharField(max_length=10,null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True,null=True, blank=True,)
    updated_by = models.ForeignKey(
        AdminProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='admissions_updated_by')
    updated_at = models.DateTimeField(auto_now=True,null=True, blank=True,)
    is_active = models.BooleanField(default=True)
    flag = models.BooleanField(default=True)


    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.class_applying_for}"
    
    def save(self, *args, **kwargs):
        if not self.brochure_id:
            last_entry = AdmissionBrochure.objects.order_by("-id").first()
            if last_entry and last_entry.brochure_id.startswith("brochure00"):
                last_number = int(last_entry.brochure_id.replace("brochure00", ""))
                new_number = last_number + 1
            else:
                new_number = 1
            self.brochure_id = f"brochure00{new_number:04d}"  
        super().save(*args, **kwargs)


# ///////////////////////////////////////////////////////////////////////////////////////


class Payment(models.Model):
    school= models.ForeignKey(schoolDetails, on_delete=models.CASCADE,null=True,blank=True)  # ✅ Corrected FK
    broucher = models.CharField(max_length=100,null=True,blank=True)  
    fee_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,blank=True)
    payment_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,blank=True)
    payment_date = models.DateField()
    payment_method = models.CharField(max_length=50)  # e.g., 'Cash', 'Card', 'Online'
    transaction_id = models.CharField(max_length=100, unique=True,null=True)
    payment_status = models.CharField(max_length=20, default='Pending')  # Pending, Completed, Failed

    def __str__(self):
        return f"Payment of {self.payment_amount} by ({self.transaction_id})"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

# /////////////////////////////////////////////////////////////////////////////////////////

from django.db import models
import random

class EmailOTP(models.Model):
    email = models.EmailField()
    otp = models.CharField(max_length=6, blank=True)  # <-- allow blank
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)  # batch 5: wrong tries (max 5)

    def save(self, *args, **kwargs):
        if not self.otp:
            self.otp = f"{secrets.randbelow(10 ** 6):06d}"  # batch 5: secure random
        super().save(*args, **kwargs)



# ////////////////////////////////////////////////////////////////////////



class pf_deductionDetails(models.Model):
    pf = models.FloatField(default=0.0, help_text="Provident Fund percentage")
    esic = models.FloatField(default=0.0, help_text="ESIC percentage")
    mlwf = models.FloatField(default=0.0, help_text="MLWF percentage")
    prof_tax = models.FloatField(default=0.0, help_text="Professional Tax percentage")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name="deductions",null=True)

    def __str__(self):
        return f"PF: {self.pf}%, ESIC: {self.esic}%, MLWF: {self.mlwf}%, Prof Tax: {self.prof_tax}%"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)
    
# /////////////////////////////////////////////////////////////////////////////////////////////////////////////


class BrochureFee(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, related_name='brochure_fees')
    standard = models.CharField(max_length=50)  # e.g., "Nursery", "10th Std"
    fee = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('school', 'standard')  # optional: to prevent duplicates

    def __str__(self):
        return f"{self.school.school_name} - {self.standard} : ₹{self.fee}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)