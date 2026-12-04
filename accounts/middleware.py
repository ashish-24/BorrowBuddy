import os
from django.contrib.auth import get_user_model


class VercelSessionUserSyncMiddleware:
    """
    On Vercel without an external DATABASE_URL, each serverless instance has its
    own ephemeral /tmp/db.sqlite3. When a user signs up on one instance and then
    clicks to another page handled by a different instance, the signed session
    cookie holds their _auth_user_id and _bb_user_snapshot so we can restore
    the user row in the local /tmp/db.sqlite3 before AuthenticationMiddleware runs.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if os.environ.get('VERCEL') and not os.environ.get('DATABASE_URL'):
            self._ensure_session_user_exists(request)
        return self.get_response(request)

    def _ensure_session_user_exists(self, request):
        uid = request.session.get('_auth_user_id')
        snap = request.session.get('_bb_user_snapshot')
        if not uid or not snap:
            return

        User = get_user_model()
        try:
            if User.objects.filter(pk=uid).exists():
                return
        except Exception:
            return

        username = snap.get('username')
        email = snap.get('email')
        if not username or not email:
            return

        user = User.objects.filter(username=username).first() or User.objects.filter(email=email).first()
        if not user:
            user = User(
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
            user.save()

        request.session['_auth_user_id'] = str(user.pk)
        request.session['_auth_user_hash'] = user.get_session_auth_hash()
