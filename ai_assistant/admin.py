from django.contrib import admin
from .models import AiSearchQuery

@admin.register(AiSearchQuery)
class AiSearchQueryAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'query_text', 'detected_category', 'created_at')
