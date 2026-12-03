from school_attendance.utils import SchoolScopedManager  # batch 6
from django.db import models
from marksheet.models import AcademicYear
from school_profile.models import schoolDetails
from student_profile.models import StudentProfile
from school_classroom.models import Classroom

# Create your models here.

class FeeStructure(models.Model):
    
    # Batch 8: PROTECT (was CASCADE) - deleting an academic year must not delete fee data
    year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT,null=True, blank=True,)
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    standard = models.CharField(max_length=100, null=True, blank=True)
    Donation = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    Exam_fee = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    Tution = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    shoes = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    books = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    bus = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)  
    notebook = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    uniform = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    Total_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)  
    remark = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    
   
    def __str__(self):
        return f"{self.standard} - Fee Structure"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)




class FeeRecordDetail(models.Model):
    STATUS_CHOICES = [
        ('complete', 'Complete'),
        ('incomplete', 'Incomplete'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('online', 'Online'),
        ('offline', 'Offline'),
    ]

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='fee_records')
    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.CASCADE, related_name='fee_records')
    # Batch 8: PROTECT (was CASCADE) - deleting an academic year must not delete fee records
    Year =  models.ForeignKey(AcademicYear, on_delete=models.PROTECT,null=True, blank=True)
    is_paid = models.BooleanField(default=False)
    paid_on = models.DateField(blank=True, null=True) #rvm
    paid_via = models.CharField(max_length=10, choices=PAYMENT_METHOD_CHOICES, blank=True, null=True) #rvm
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    paying_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00,blank=True, null=True) #rvm
    pending_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    transaction_id = models.CharField(max_length=100, blank=True, null=True)    #rvm
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='incomplete')
    remark = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.student.first_name} -  {self.status}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

    class Meta:
        indexes = [  # batch 6
            models.Index(fields=["student", "Year"]),
        ]
    

class FeeInstallment(models.Model):
    school = models.ForeignKey(schoolDetails, on_delete=models.CASCADE, null=True, blank=True,)
    fee_record = models.ForeignKey(FeeRecordDetail, on_delete=models.CASCADE, related_name='installments')
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    paid_on = models.DateField()
    paid_via = models.CharField(max_length=10, choices=FeeRecordDetail.PAYMENT_METHOD_CHOICES)
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    remark = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

        # After saving installment, recalculate total paid and update pending fee
        fee_record = self.fee_record
        total_paid = fee_record.installments.aggregate(total=models.Sum('amount_paid'))['total'] or 0
        total_fee = fee_record.fee_structure.Total_amount or 0
        
        # Update FeeRecordDetail
        fee_record.paying_amount = total_paid
        fee_record.pending_fee = total_fee - total_paid
        fee_record.is_paid = fee_record.pending_fee <= 0
        fee_record.status = 'complete' if fee_record.is_paid else 'incomplete'
        fee_record.save()
    
    def __str__(self):
        return f"Installment of {self.amount_paid} on {self.paid_on} for {self.fee_record.student.first_name}"

    objects = SchoolScopedManager()  # batch 6: only the request's school
    all_objects = models.Manager()  # batch 6: unscoped (deliberate cross-school queries)

