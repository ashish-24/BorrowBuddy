from django.contrib import admin
from .models import Review

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'reviewer', 'reviewee', 'item', 'rating', 'role', 'is_reported', 'created_at')
    list_filter = ('rating', 'role', 'is_reported')
