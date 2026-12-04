from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
import base64
import os


def _xor_encrypt(text: str, key: str) -> str:
    """Simple reversible XOR encryption for API keys stored in DB."""
    if not text:
        return ""
    key_bytes = (key * (len(text) // len(key) + 1)).encode()[:len(text)]
    encrypted = bytes(a ^ b for a, b in zip(text.encode(), key_bytes))
    return base64.b64encode(encrypted).decode()


def _xor_decrypt(cipher: str, key: str) -> str:
    if not cipher:
        return ""
    try:
        encrypted = base64.b64decode(cipher.encode())
        key_bytes = (key * (len(encrypted) // len(key) + 1)).encode()[:len(encrypted)]
        return bytes(a ^ b for a, b in zip(encrypted, key_bytes)).decode()
    except Exception:
        return ""


_ENC_KEY = "BorrowBuddy2026SecretXorKey!@#"


class User(AbstractUser):
    email = models.EmailField(unique=True, verbose_name="Email Address")
    phone_number = models.CharField(max_length=20, blank=True, default="")
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)
    bio = models.TextField(blank=True, default="")
    city = models.CharField(max_length=100, default="Phagwara")
    general_location = models.CharField(max_length=200, default="LPU Campus, Punjab")
    is_email_verified = models.BooleanField(default=False)
    is_phone_verified = models.BooleanField(default=False)
    trust_score = models.PositiveIntegerField(
        default=85,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Reputation score from 0 to 100 calculated transparently."
    )
    # Encrypted Gemini API key — never stored in plain text
    _gemini_api_key_enc = models.TextField(blank=True, default="", db_column="gemini_api_key_enc")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_joined']

    def __str__(self):
        return self.get_full_name() or self.username

    # --- Gemini API Key property (transparent encryption/decryption) ---
    @property
    def gemini_api_key(self):
        """Return plaintext key (decrypted on the fly). Never exposed in templates."""
        return _xor_decrypt(self._gemini_api_key_enc, _ENC_KEY)

    @gemini_api_key.setter
    def gemini_api_key(self, value):
        self._gemini_api_key_enc = _xor_encrypt(value or "", _ENC_KEY)

    @property
    def has_gemini_key(self):
        return bool(self._gemini_api_key_enc)

    @property
    def gemini_key_masked(self):
        key = self.gemini_api_key
        if not key:
            return ""
        return key[:6] + "••••••••" + key[-4:] if len(key) > 10 else "••••••••"

    # --- Display helpers ---
    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def avatar_url(self):
        if self.avatar and hasattr(self.avatar, 'url'):
            try:
                if self.avatar.storage.exists(self.avatar.name):
                    return self.avatar.url
            except Exception:
                pass
        initials = (self.first_name[:1] + self.last_name[:1]) if self.first_name else self.username[:2]
        return f"https://ui-avatars.com/api/?name={initials}&background=244B3C&color=F8F7F2&size=128"

    @property
    def trust_level(self):
        if self.trust_score >= 95:
            return "Exceptional"
        elif self.trust_score >= 85:
            return "Excellent"
        elif self.trust_score >= 70:
            return "Good Standing"
        elif self.trust_score >= 50:
            return "Building Trust"
        else:
            return "Under Review"

    def recalculate_trust_score(self):
        score = 65
        if self.is_email_verified:
            score += 10
        if self.is_phone_verified:
            score += 10
        completed_borrows = self.borrow_requests_made.filter(status='returned').count()
        score += min(completed_borrows * 2, 10)
        completed_lent = self.items.filter(borrow_requests__status='returned').distinct().count()
        score += min(completed_lent * 2, 10)
        from reviews.models import Review
        reviews = Review.objects.filter(reviewee=self)
        if reviews.exists():
            avg_rating = reviews.aggregate(models.Avg('rating'))['rating__avg'] or 5.0
            rating_bonus = int((avg_rating - 3.0) * 5)
            score += max(rating_bonus, 0)
        disputes_count = self.borrow_requests_made.filter(status='disputed').count()
        score -= (disputes_count * 15)
        self.trust_score = max(20, min(100, score))
        self.save(update_fields=['trust_score'])
        return self.trust_score


class EmailOTP(models.Model):
    """One-time password for email verification at registration."""
    email = models.EmailField()
    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"OTP for {self.email}"

    @property
    def is_expired(self):
        return (timezone.now() - self.created_at).total_seconds() > 600  # 10 min

    @property
    def is_valid(self):
        return not self.is_used and not self.is_expired and self.attempts < 5
