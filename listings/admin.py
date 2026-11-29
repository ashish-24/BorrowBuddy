from django.contrib import admin
from .models import Category, Item, ItemImage, SavedItem


class ItemImageInline(admin.TabularInline):
    model = ItemImage
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'icon', 'order')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'category', 'daily_price', 'is_free', 'is_available', 'is_paused', 'views_count')
    list_filter = ('category', 'is_available', 'is_paused', 'condition')
    search_fields = ('title', 'description', 'owner__username', 'location_name')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [ItemImageInline]


@admin.register(SavedItem)
class SavedItemAdmin(admin.ModelAdmin):
    list_display = ('user', 'item', 'created_at')
