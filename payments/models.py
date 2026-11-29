from django.db import models
from django.conf import settings
from borrowing.models import BorrowRequest


class PaymentTransaction(models.Model):
    STATUS_CHOICES = [
        ('disabled', 'Payment Gateway Disabled (MVP Free Peer Mode)'),
        ('pending', 'Pending Payment'),
        ('escrowed', 'Security Deposit Escrowed'),
        ('released', 'Released to Owner'),
        ('refunded', 'Refunded to Borrower'),
    ]

    borrow_request = models.ForeignKey(BorrowRequest, on_delete=models.CASCADE, related_name="payments")
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payments_made")
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    security_deposit = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    transaction_reference = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='disabled')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Payment #{self.id} for Request #{self.borrow_request_id} ({self.status})"
