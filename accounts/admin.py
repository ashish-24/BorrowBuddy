from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'trust_score', 'city', 'is_staff')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'city')
    fieldsets = UserAdmin.fieldsets + (
        ('Peer Reputation & Profile', {
            'fields': ('phone_number', 'avatar', 'bio', 'city', 'general_location', 'trust_score', 'is_email_verified', 'is_phone_verified')
        }),
    )
