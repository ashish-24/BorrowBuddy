from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid
from listings.models import Item


class BorrowRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('accepted', 'Accepted'),
        ('rejected', 'Declined'),
        ('cancelled', 'Cancelled'),
        ('ready_for_pickup', 'Ready for Pickup'),
        ('borrowed', 'Item In Use (Active)'),
        ('return_requested', 'Return Requested'),
        ('returned', 'Returned & Completed'),
        ('disputed', 'Disputed'),
    ]

    COLLECTION_CHOICES = [
        ('pickup', 'Self Pick-up from Owner'),
        ('meetup', 'Campus / Community Meet-up'),
        ('hostel', 'Hostel / Block Handover'),
    ]

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="borrow_requests")
    borrower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="borrow_requests_made")
    start_date = models.DateField()
    end_date = models.DateField()
    collection_preference = models.CharField(max_length=20, choices=COLLECTION_CHOICES, default='pickup')
    message = models.TextField(blank=True, default="Hi, I would love to borrow this item and will return it with care!")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    daily_rate_at_booking = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    total_price = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    
    # Secure Handover & Return QR Tokens
    handover_code = models.CharField(max_length=64, unique=True, blank=True)
    return_code = models.CharField(max_length=64, unique=True, blank=True)
    
    handover_confirmed_at = models.DateTimeField(null=True, blank=True)
    return_confirmed_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.borrower.username} -> {self.item.title} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if not self.handover_code:
            self.handover_code = f"BB-PICK-{uuid.uuid4().hex[:12].upper()}"
        if not self.return_code:
            self.return_code = f"BB-RET-{uuid.uuid4().hex[:12].upper()}"
            
        if self.start_date and self.end_date:
            days = max((self.end_date - self.start_date).days, 1)
            self.daily_rate_at_booking = self.item.daily_price
            self.total_price = self.daily_rate_at_booking * days
            
        super().save(*args, **kwargs)

    @property
    def duration_days(self):
        if self.start_date and self.end_date:
            return max((self.end_date - self.start_date).days, 1)
        return 1

    @property
    def is_active(self):
        return self.status in ['accepted', 'ready_for_pickup', 'borrowed', 'return_requested']


class HandoverVerification(models.Model):
    borrow_request = models.OneToOneField(BorrowRequest, on_delete=models.CASCADE, related_name="verification")
    pickup_photo = models.ImageField(upload_to="handovers/pickup/", blank=True, null=True)
    pickup_notes = models.TextField(blank=True, default="Handed over in good working condition.")
    pickup_verified_by_owner = models.BooleanField(default=False)
    pickup_verified_by_borrower = models.BooleanField(default=False)
    
    return_photo = models.ImageField(upload_to="handovers/return/", blank=True, null=True)
    return_notes = models.TextField(blank=True, default="Returned safely in good condition.")
    return_verified_by_owner = models.BooleanField(default=False)
    return_verified_by_borrower = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Verification for Request #{self.borrow_request.id}"


class BorrowPassport(models.Model):
    EVENT_CHOICES = [
        ('registered', 'Item Registered on BorrowBuddy'),
        ('handover', 'Handover Completed'),
        ('return', 'Safe Return Verified'),
        ('inspection', 'Condition Inspection'),
        ('maintenance', 'Maintenance Completed'),
    ]

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="passport_entries")
    borrow_request = models.ForeignKey(BorrowRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name="passport_entries")
    event_type = models.CharField(max_length=20, choices=EVENT_CHOICES, default='handover')
    title = models.CharField(max_length=200)
    description = models.TextField()
    condition_at_event = models.CharField(max_length=20, choices=Item.CONDITION_CHOICES, default='good')
    photo = models.ImageField(upload_to="passport/", blank=True, null=True)
    logged_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-logged_at']

    def __str__(self):
        return f"Passport: {self.item.title} - {self.get_event_type_display()}"
