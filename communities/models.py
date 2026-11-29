from django.db import models
from django.conf import settings
from django.utils.text import slugify


class Community(models.Model):
    TYPE_CHOICES = [
        ('college', 'College & University'),
        ('hostel', 'Hostel & Residence Hall'),
        ('apartment', 'Apartment Community'),
        ('neighborhood', 'Local Neighbourhood'),
        ('workplace', 'Workplace & Co-working'),
    ]

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    description = models.TextField()
    community_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='college')
    location = models.CharField(max_length=200, default="LPU Campus, Phagwara")
    cover_image = models.ImageField(upload_to="communities/covers/", blank=True, null=True)
    logo = models.ImageField(upload_to="communities/logos/", blank=True, null=True)
    is_private = models.BooleanField(default=False)
    access_code = models.CharField(max_length=50, blank=True, default="")
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_communities")
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through="CommunityMembership", related_name="joined_communities")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Communities"
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Community.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def member_count(self):
        return self.members.count()

    @property
    def items_count(self):
        return self.items.filter(is_available=True, is_paused=False).count()


class CommunityMembership(models.Model):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('moderator', 'Moderator'),
        ('member', 'Member'),
    ]

    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_memberships")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='member')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('community', 'user')
        ordering = ['-joined_at']

    def __str__(self):
        return f"{self.user.username} ({self.role}) in {self.community.name}"


class CommunityAnnouncement(models.Model):
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="announcements")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    content = models.TextField()
    is_pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return f"{self.title} - {self.community.name}"
