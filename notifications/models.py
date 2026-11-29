from django.db import models
from django.conf import settings


class Notification(models.Model):
    TYPE_CHOICES = [
        ('request_new', 'New Borrow Request'),
        ('request_accepted', 'Request Accepted'),
        ('request_rejected', 'Request Declined'),
        ('message_new', 'New Message Received'),
        ('handover_ready', 'Ready for Handover'),
        ('return_reminder', 'Upcoming Return Reminder'),
        ('return_confirmed', 'Return Confirmed'),
        ('review_new', 'New Review Received'),
        ('community_invite', 'Community Notification'),
        ('system', 'System Notice'),
    ]

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="sent_notifications")
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='system')
    link_url = models.CharField(max_length=255, blank=True, default="")
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification to {self.recipient.username}: {self.title}"
