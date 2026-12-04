from django.db import models
from django.conf import settings
from django.utils.text import slugify
from communities.models import Community


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    icon = models.CharField(max_length=50, default="package", help_text="Lucide icon name")
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def item_count(self):
        return self.items.filter(is_available=True, is_paused=False).count()


class Item(models.Model):
    CONDITION_CHOICES = [
        ('new', 'Brand New'),
        ('like_new', 'Like New'),
        ('good', 'Good Condition'),
        ('fair', 'Fair & Functional'),
    ]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="items")
    community = models.ForeignKey(Community, on_delete=models.SET_NULL, null=True, blank=True, related_name="items")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="items")
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=240, unique=True, blank=True)
    description = models.TextField()
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='good')
    daily_price = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    is_free = models.BooleanField(default=False)
    security_deposit = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    
    # Location
    location_name = models.CharField(max_length=200, default="LPU Campus, Phagwara")
    distance_km = models.FloatField(default=1.5, help_text="Approximate distance indicator")
    latitude = models.FloatField(default=31.2536, blank=True, null=True)
    longitude = models.FloatField(default=75.7037, blank=True, null=True)
    
    # Borrowing Rules & Guidelines
    rules = models.TextField(blank=True, default="Please handle with care and return promptly on the agreed date.")
    pickup_instructions = models.TextField(blank=True, default="Meet at campus entrance or message via chat to arrange.")
    min_duration_days = models.PositiveIntegerField(default=1)
    max_duration_days = models.PositiveIntegerField(default=14)
    
    # State
    is_available = models.BooleanField(default=True)
    is_paused = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Item.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        if self.is_free:
            self.daily_price = 0.00
        super().save(*args, **kwargs)

    @property
    def display_price(self):
        if self.is_free or self.daily_price == 0:
            return "Free"
        return f"₹{int(self.daily_price)}/day"

    @property
    def primary_image_url(self):
        primary = self.images.filter(is_primary=True).first()
        if not primary:
            primary = self.images.first()
        if primary and primary.image:
            try:
                if primary.image.storage.exists(primary.image.name):
                    return primary.image.url
            except Exception:
                pass
        # Category-based fallback high-res realistic product photos
        fallbacks = {
            'electronics': 'https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=800&q=80',
            'books-education': 'https://images.unsplash.com/photo-1497633762265-9d179a990aa6?auto=format&fit=crop&w=800&q=80',
            'tools-equipment': 'https://images.unsplash.com/photo-1504148455328-c376907d081c?auto=format&fit=crop&w=800&q=80',
            'sports-fitness': 'https://images.unsplash.com/photo-1626224583764-f87db24ac4ea?auto=format&fit=crop&w=800&q=80',
            'photography': 'https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=800&q=80',
            'home-essentials': 'https://images.unsplash.com/photo-1583847268964-b28dc8f51f92?auto=format&fit=crop&w=800&q=80',
            'event-accessories': 'https://images.unsplash.com/photo-1511556532299-8f662fc26c06?auto=format&fit=crop&w=800&q=80',
        }
        return fallbacks.get(self.category.slug, 'https://images.unsplash.com/photo-1526170375885-4d8ecf77b99f?auto=format&fit=crop&w=800&q=80')

    @property
    def average_rating(self):
        from reviews.models import Review
        reviews = Review.objects.filter(item=self)
        if reviews.exists():
            avg = reviews.aggregate(models.Avg('rating'))['rating__avg']
            return round(avg, 1)
        return 4.8  # initial friendly benchmark for new peer listings

    @property
    def review_count(self):
        from reviews.models import Review
        return Review.objects.filter(item=self).count()


class ItemImage(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="items/%Y/%m/")
    is_primary = models.BooleanField(default=False)
    caption = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_primary', 'id']

    def __str__(self):
        return f"Image for {self.item.title}"


class SavedItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_items")
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'item')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} saved {self.item.title}"
