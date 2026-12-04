from django.test import TestCase, Client
from django.urls import reverse
from datetime import date, timedelta
from accounts.models import User
from listings.models import Category, Item
from borrowing.models import BorrowRequest, HandoverVerification
from communities.models import Community, CommunityMembership
from reviews.models import Review


class BorrowBuddyWorkflowTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.category = Category.objects.create(name="Electronics", slug="electronics", icon="laptop")

        # Create two test users
        self.owner = User.objects.create_user(
            username="testowner",
            email="owner@test.com",
            password="password123",
            first_name="Test",
            last_name="Owner",
            trust_score=85
        )
        self.borrower = User.objects.create_user(
            username="testborrower",
            email="borrower@test.com",
            password="password123",
            first_name="Test",
            last_name="Borrower",
            trust_score=80
        )

        # Create a test item
        self.item = Item.objects.create(
            owner=self.owner,
            category=self.category,
            title="Sony Alpha A6400 Camera",
            slug="sony-alpha-a6400-camera",
            daily_price=150.00,
            distance_km=1.5,
            is_available=True
        )

    def test_homepage_loads(self):
        response = self.client.get(reverse('core:home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "BorrowBuddy")
        self.assertContains(response, "Why buy something")

    def test_explore_marketplace_and_search(self):
        response = self.client.get(reverse('listings:explore'), {'q': 'Sony'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sony Alpha A6400 Camera")

    def test_user_authentication_flow(self):
        # Login borrower
        login_success = self.client.login(username="testborrower", password="password123")
        self.assertTrue(login_success)

        # Access dashboard
        response = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome back, Test!")

    def test_borrowing_request_and_double_booking_prevention(self):
        self.client.login(username="testborrower", password="password123")
        
        start = date.today() + timedelta(days=2)
        end = date.today() + timedelta(days=4)

        # 1. Send borrow request
        response = self.client.post(reverse('borrowing:create_request', kwargs={'slug': self.item.slug}), {
            'start_date': start.strftime('%Y-%m-%d'),
            'end_date': end.strftime('%Y-%m-%d'),
            'collection_preference': 'pickup',
            'message': 'Testing borrow request workflow'
        })
        self.assertEqual(response.status_code, 302)

        req = BorrowRequest.objects.filter(item=self.item, borrower=self.borrower).first()
        self.assertIsNotNone(req)
        self.assertEqual(req.status, 'pending')

        # 2. Owner accepts the request
        self.client.login(username="testowner", password="password123")
        response = self.client.post(reverse('borrowing:request_action', kwargs={'request_id': req.id, 'action': 'accept'}))
        self.assertEqual(response.status_code, 302)
        req.refresh_from_db()
        self.assertEqual(req.status, 'accepted')

        # 3. Test double-booking prevention: another user tries to book overlapping dates
        other_user = User.objects.create_user(username="otheruser", email="other@test.com", password="password123")
        self.client.login(username="otheruser", password="password123")
        response = self.client.post(reverse('borrowing:create_request', kwargs={'slug': self.item.slug}), {
            'start_date': (start + timedelta(days=1)).strftime('%Y-%m-%d'),
            'end_date': (end + timedelta(days=1)).strftime('%Y-%m-%d'),
            'collection_preference': 'pickup',
            'message': 'Overlap test'
        })
        # Should redirect back to detail page and NOT create a new request
        self.assertEqual(response.status_code, 302)
        self.assertEqual(BorrowRequest.objects.filter(borrower=other_user).count(), 0)

    def test_handover_return_and_review_flow(self):
        # Create an accepted request
        start = date.today()
        end = date.today() + timedelta(days=2)
        req = BorrowRequest.objects.create(
            item=self.item,
            borrower=self.borrower,
            start_date=start,
            end_date=end,
            status='accepted'
        )

        # 1. Confirm Handover
        self.client.login(username="testowner", password="password123")
        response = self.client.post(reverse('borrowing:confirm_handover', kwargs={'request_id': req.id}))
        self.assertEqual(response.status_code, 302)
        req.refresh_from_db()
        self.assertEqual(req.status, 'borrowed')
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_available)

        # 2. Confirm Return
        response = self.client.post(reverse('borrowing:confirm_return', kwargs={'request_id': req.id}))
        self.assertEqual(response.status_code, 302)
        req.refresh_from_db()
        self.assertEqual(req.status, 'returned')
        self.item.refresh_from_db()
        self.assertTrue(self.item.is_available)

        # 3. Submit Review
        self.client.login(username="testborrower", password="password123")
        response = self.client.post(reverse('reviews:leave_review', kwargs={'request_id': req.id}), {
            'rating': 5,
            'comment': 'Item was in fantastic condition and owner was punctual.'
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Review.objects.filter(borrow_request=req).count(), 1)

    def test_peer_chat_messaging_flow(self):
        # 1. Start chat with owner
        self.client.login(username="testborrower", password="password123")
        response = self.client.get(reverse('messaging:start_chat', kwargs={'username': self.owner.username}), {'item': self.item.id})
        self.assertEqual(response.status_code, 302)

        from messaging.models import Conversation
        conv = Conversation.objects.filter(user1=self.borrower, user2=self.owner).first()
        self.assertIsNotNone(conv)

        # 2. Send AJAX message
        send_res = self.client.post(reverse('messaging:send_api', kwargs={'conversation_id': conv.id}), {
            'content': 'Hi! Can we meet at Central Library entrance for handover?'
        })
        self.assertEqual(send_res.status_code, 200)
        data = send_res.json()
        self.assertEqual(data.get('status'), 'sent')
        self.assertIn('Central Library', data.get('message', {}).get('content', ''))

        # 3. Owner polls for new messages
        self.client.login(username="testowner", password="password123")
        poll_res = self.client.get(reverse('messaging:poll_api', kwargs={'conversation_id': conv.id}))
        self.assertEqual(poll_res.status_code, 200)
        poll_data = poll_res.json()
        self.assertEqual(len(poll_data.get('messages', [])), 1)

    def test_login_with_email_and_case_insensitive_username_persists_on_refresh(self):
        # Login using email (case-insensitive)
        res = self.client.post(reverse('accounts:login'), {
            'username': 'OWNER@TEST.COM',
            'password': 'password123',
        })
        self.assertEqual(res.status_code, 302)
        self.assertRedirects(res, reverse('accounts:dashboard'))

        # Simulate page refreshes on dashboard and home
        dash1 = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(dash1.status_code, 200)
        self.assertContains(dash1, "Welcome back, Test!")
        home1 = self.client.get(reverse('core:home'))
        self.assertEqual(home1.status_code, 200)
        self.assertContains(home1, self.owner.username)
        dash2 = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(dash2.status_code, 200)

        # GET to logout should NOT log user out
        self.client.get(reverse('accounts:logout'))
        dash3 = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(dash3.status_code, 200)

        # POST to logout DOES log user out
        self.client.post(reverse('accounts:logout'))
        dash4 = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(dash4.status_code, 302)

        # Login with case-insensitive username + next redirect
        next_url = reverse('listings:create')
        res2 = self.client.post(reverse('accounts:login'), {
            'username': 'TestOwner',
            'password': 'password123',
            'next': next_url,
        })
        self.assertEqual(res2.status_code, 302)
        self.assertRedirects(res2, next_url)

    def test_empty_inbox_and_toggle_save_without_referer(self):
        self.client.login(username="testborrower", password="password123")
        inbox_res = self.client.get(reverse('messaging:inbox'))
        self.assertEqual(inbox_res.status_code, 200)

        save_res = self.client.get(reverse('listings:toggle_save', kwargs={'slug': self.item.slug}))
        self.assertEqual(save_res.status_code, 302)
        self.assertRedirects(save_res, reverse('listings:detail', kwargs={'slug': self.item.slug}))

    def test_vercel_serverless_instance_switch_keeps_new_user_logged_in(self):
        import os
        from unittest.mock import patch
        from django.test import override_settings

        with patch.dict(os.environ, {'VERCEL': '1'}, clear=False), \
             override_settings(SESSION_ENGINE='django.contrib.sessions.backends.signed_cookies'):
            os.environ.pop('DATABASE_URL', None)
            reg_res = self.client.post(reverse('accounts:register'), {
                'username': 'verceluser',
                'first_name': 'Vercel',
                'last_name': 'Tester',
                'email': 'verceluser@example.com',
                'password1': 'ComplexPass123!',
                'password2': 'ComplexPass123!',
            })
            self.assertEqual(reg_res.status_code, 302)

            # Simulate hitting a fresh serverless instance whose /tmp/db.sqlite3 doesn't have the new user
            User.objects.filter(username='verceluser').delete()

            # Clicking front page / explore / dashboard should restore the user & stay logged in
            home_res = self.client.get(reverse('core:home'))
            self.assertEqual(home_res.status_code, 200)
            self.assertContains(home_res, 'verceluser')

            explore_res = self.client.get(reverse('listings:explore'))
            self.assertEqual(explore_res.status_code, 200)
            self.assertContains(explore_res, 'verceluser')

            dash_res = self.client.get(reverse('accounts:dashboard'))
            self.assertEqual(dash_res.status_code, 200)
            self.assertContains(dash_res, 'Welcome back, Vercel!')

            # Simulate pk collision on another serverless instance (different user occupies pk)
            u = User.objects.get(username='verceluser')
            old_pk = u.pk
            u.delete()
            User.objects.create_user(
                id=old_pk,
                username='collision_user',
                email='collision@example.com',
                password='password123',
            )
            home_res2 = self.client.get(reverse('core:home'))
            self.assertEqual(home_res2.status_code, 200)
            self.assertContains(home_res2, 'verceluser')

            # Create an item on Instance A, then wipe user & item to simulate Instance B
            create_res = self.client.post(reverse('listings:create'), {
                'title': 'iPhone 15',
                'category': self.category.id,
                'description': 'Mint condition iPhone 15.',
                'condition': 'like_new',
                'daily_price': '200',
                'location_name': 'LPU Campus',
            })
            self.assertEqual(create_res.status_code, 302)
            Item.objects.filter(slug='iphone-15').delete()
            User.objects.filter(username='verceluser').delete()

            # View Product / My Listings / Explore on Instance B should succeed (200 OK)
            detail_res = self.client.get(reverse('listings:detail', kwargs={'slug': 'iphone-15'}))
            self.assertEqual(detail_res.status_code, 200)
            self.assertContains(detail_res, 'iPhone 15')
            my_res = self.client.get(reverse('listings:my_listings'))
            self.assertEqual(my_res.status_code, 200)
            self.assertContains(my_res, 'iPhone 15')
            exp_res = self.client.get(reverse('listings:explore'))
            self.assertEqual(exp_res.status_code, 200)
            self.assertContains(exp_res, 'iPhone 15')

    def test_contact_form_and_item_validation(self):
        res = self.client.post(reverse('core:contact'), {
            'name': 'Ashish',
            'email': 'ashish@example.com',
            'topic': 'General Support',
            'message': 'Testing contact form submission.',
        })
        self.assertEqual(res.status_code, 302)
        self.assertRedirects(res, reverse('core:contact'))

        self.client.login(username='testowner', password='password123')
        bad_item_res = self.client.post(reverse('listings:create'), {
            'title': 'Bad Duration Item',
            'category': self.category.id,
            'description': 'Test description',
            'condition': 'good',
            'daily_price': '50',
            'security_deposit': '100',
            'location_name': 'LPU Campus',
            'distance_km': '1.0',
            'min_duration_days': '5',
            'max_duration_days': '2',
        })
        self.assertEqual(bad_item_res.status_code, 200)
        self.assertContains(bad_item_res, 'Maximum duration must be greater than or equal to minimum duration.')

    def test_create_and_edit_item_with_image_and_default_durations(self):
        import io
        import tempfile
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        buf = io.BytesIO()
        Image.new('RGB', (10, 10), color='green').save(buf, format='PNG')
        img_file = SimpleUploadedFile('test_cam.png', buf.getvalue(), content_type='image/png')

        with tempfile.TemporaryDirectory() as tmpdir, override_settings(MEDIA_ROOT=tmpdir):
            self.client.login(username='testowner', password='password123')
            # Create item without explicitly passing min/max duration days, with image upload
            res = self.client.post(reverse('listings:create'), {
                'title': 'TI-84 Graphing Calculator',
                'category': self.category.id,
                'description': 'Great calculator for engineering exams.',
                'condition': 'like_new',
                'location_name': 'LPU Campus',
                'primary_image': img_file,
            })
            self.assertEqual(res.status_code, 302)
            created = Item.objects.get(title='TI-84 Graphing Calculator')
            self.assertEqual(created.min_duration_days, 1)
            self.assertEqual(created.max_duration_days, 14)
            self.assertEqual(created.images.count(), 1)
            self.assertTrue(created.primary_image_url.startswith('/media/'))

            # Edit item (and verify edit form renders min/max duration fields)
            edit_get = self.client.get(reverse('listings:edit', kwargs={'slug': created.slug}))
            self.assertEqual(edit_get.status_code, 200)
            self.assertContains(edit_get, 'name="min_duration_days"')
            self.assertContains(edit_get, 'name="max_duration_days"')

            edit_post = self.client.post(reverse('listings:edit', kwargs={'slug': created.slug}), {
                'title': 'TI-84 Plus CE Calculator',
                'category': self.category.id,
                'description': 'Updated description.',
                'condition': 'good',
                'daily_price': '40',
                'location_name': 'BH-4, LPU Campus',
            })
            self.assertEqual(edit_post.status_code, 302)
            created.refresh_from_db()
            self.assertEqual(created.title, 'TI-84 Plus CE Calculator')
            self.assertEqual(created.min_duration_days, 1)
            self.assertEqual(created.max_duration_days, 14)
