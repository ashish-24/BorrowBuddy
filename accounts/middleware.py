import os
from decimal import Decimal
from django.contrib.auth import get_user_model


class VercelSessionUserSyncMiddleware:
    """
    On Vercel without an external DATABASE_URL, each serverless instance has its
    own ephemeral /tmp/db.sqlite3. When a user signs up or creates items on one
    instance and then navigates to another page handled by a different instance,
    we restore the user row and their recent item snapshots from the signed
    session cookie into the local /tmp/db.sqlite3 before views run.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if os.environ.get('VERCEL') and not os.environ.get('DATABASE_URL'):
            user = self._ensure_session_user_exists(request)
            if user is not None:
                self._ensure_session_items_exist(request, user)
        return self.get_response(request)

    def _ensure_session_user_exists(self, request):
        uid = request.session.get('_auth_user_id')
        snap = request.session.get('_bb_user_snapshot')
        if not uid:
            return None

        User = get_user_model()
        try:
            existing_by_pk = User.objects.filter(pk=uid).first()
        except Exception:
            return None

        if not snap:
            return existing_by_pk

        username = snap.get('username')
        email = snap.get('email')
        if not username or not email:
            return existing_by_pk

        if existing_by_pk and existing_by_pk.username == username:
            return existing_by_pk

        user = (
            User.objects.filter(username=username).first()
            or User.objects.filter(email=email).first()
        )
        if not user:
            kwargs = dict(
                username=username,
                email=email,
                password=snap.get('password', ''),
                first_name=snap.get('first_name', ''),
                last_name=snap.get('last_name', ''),
                city=snap.get('city', 'Phagwara'),
                general_location=snap.get('general_location', 'LPU Campus, Punjab'),
                trust_score=snap.get('trust_score', 85),
                is_email_verified=snap.get('is_email_verified', True),
                is_active=snap.get('is_active', True),
            )
            if existing_by_pk is None:
                try:
                    kwargs['pk'] = int(uid)
                except (TypeError, ValueError):
                    pass
            user = User(**kwargs)
            user.save()

        request.session['_auth_user_id'] = str(user.pk)
        request.session['_auth_user_hash'] = user.get_session_auth_hash()
        request.session.setdefault('_auth_user_backend', 'django.contrib.auth.backends.ModelBackend')
        request.session.modified = True
        return user

    def _ensure_session_items_exist(self, request, user):
        item_snaps = request.session.get('_bb_user_items') or []
        if not item_snaps:
            return

        from listings.models import Item, Category

        for snap in item_snaps:
            slug = snap.get('slug')
            if not slug or Item.objects.filter(slug=slug).exists():
                continue
            category = (
                Category.objects.filter(id=snap.get('category_id')).first()
                or Category.objects.first()
            )
            if not category:
                continue
            Item.objects.create(
                owner=user,
                category=category,
                slug=slug,
                title=snap.get('title', 'Shared Item'),
                description=snap.get('description', ''),
                condition=snap.get('condition', 'good'),
                daily_price=Decimal(snap.get('daily_price', '0.00')),
                is_free=bool(snap.get('is_free', False)),
                security_deposit=Decimal(snap.get('security_deposit', '0.00')),
                location_name=snap.get('location_name', 'LPU Campus, Phagwara'),
                distance_km=float(snap.get('distance_km', 1.5)),
                rules=snap.get('rules', ''),
                pickup_instructions=snap.get('pickup_instructions', ''),
                min_duration_days=int(snap.get('min_duration_days', 1)),
                max_duration_days=int(snap.get('max_duration_days', 14)),
                is_available=bool(snap.get('is_available', True)),
                is_paused=bool(snap.get('is_paused', False)),
            )
