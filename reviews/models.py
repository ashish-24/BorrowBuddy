from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from listings.models import Item
from borrowing.models import BorrowRequest


class Review(models.Model):
    ROLE_CHOICES = [
        ('borrower_to_owner', 'Borrower reviewing Owner & Item'),
        ('owner_to_borrower', 'Owner reviewing Borrower'),
    ]

    borrow_request = models.ForeignKey(BorrowRequest, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews_given")
    reviewee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews_received")
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        default=5
    )
    comment = models.TextField()
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='borrower_to_owner')
    is_reported = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('borrow_request', 'reviewer')

    def __str__(self):
        return f"{self.reviewer.username} gave {self.rating}★ to {self.reviewee.username}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Trigger trustscore update for the person reviewed
        self.reviewee.recalculate_trust_score()
