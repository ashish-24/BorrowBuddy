from django.contrib import admin
from .models import Community, CommunityMembership, CommunityAnnouncement


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ('name', 'community_type', 'location', 'creator', 'is_private', 'created_at')
    list_filter = ('community_type', 'is_private')
    search_fields = ('name', 'description', 'location')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(CommunityMembership)
class CommunityMembershipAdmin(admin.ModelAdmin):
    list_display = ('community', 'user', 'role', 'joined_at')
    list_filter = ('role',)


@admin.register(CommunityAnnouncement)
class CommunityAnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'community', 'author', 'is_pinned', 'created_at')
    list_filter = ('is_pinned',)
