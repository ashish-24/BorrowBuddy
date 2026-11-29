from django.db import models
from django.conf import settings


class AiSearchQuery(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_queries")
    query_text = models.TextField(blank=True)
    image_search = models.ImageField(upload_to="ai_scans/%Y/%m/", blank=True, null=True)
    extracted_keywords = models.CharField(max_length=255, blank=True)
    detected_category = models.CharField(max_length=100, blank=True)
    response_text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"AI Query: {self.query_text[:40] or 'Image Scan'}"


class ChatMessage(models.Model):
    """Persistent chat history for the BorrowBuddy Smart Assistant widget."""
    ROLE_CHOICES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assistant_chats")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    content_html = models.TextField(blank=True, default="")  # HTML-rendered version for assistant replies
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"[{self.role}] {self.user.username}: {self.content[:40]}"
