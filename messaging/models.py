from django.db import models
from django.conf import settings
from listings.models import Item
from borrowing.models import BorrowRequest


class Conversation(models.Model):
    user1 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations_started")
    user2 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations_received")
    item = models.ForeignKey(Item, on_delete=models.SET_NULL, null=True, blank=True, related_name="conversations")
    borrow_request = models.ForeignKey(BorrowRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name="conversations")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"Chat: {self.user1.username} & {self.user2.username}"

    def get_other_user(self, current_user):
        if self.user1 == current_user:
            return self.user2
        return self.user1

    @property
    def latest_message(self):
        return self.messages.first()


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages")
    content = models.TextField()
    attachment = models.ImageField(upload_to="chat_attachments/%Y/%m/", blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.sender.username}: {self.content[:30]}"
