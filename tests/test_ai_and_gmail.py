import json
from unittest.mock import patch
from django.test import TestCase, Client
from django.urls import reverse
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from datetime import timedelta

from accounts.models import User, EmailOTP
from ai_assistant.models import ChatMessage, AiSearchQuery
from listings.models import Category, Item


class GeminiApiKeyManagementTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="keyuser",
            email="keyuser@gmail.com",
            password="Password123!",
            is_email_verified=True
        )

    def test_key_encryption_and_masking(self):
        # Plaintext key should not be stored directly in db column
        raw_key = "AIzaSyDUMMYKEY1234567890TESTING"
        self.user.gemini_api_key = raw_key
        self.user.save()
        self.user.refresh_from_db()

        # Database column must not contain raw key in plaintext
        self.assertNotEqual(self.user._gemini_api_key_enc, raw_key)
        # Decrypted getter returns original key
        self.assertEqual(self.user.gemini_api_key, raw_key)
        # Masked key format check
        masked = self.user.gemini_key_masked
        self.assertTrue(masked.startswith("AIzaSy"))
        self.assertTrue("••••••••" in masked)
        self.assertTrue(masked.endswith("TING"))

    @patch('ai_assistant.services.call_gemini_text')
    def test_api_key_save_and_persist(self, mock_gemini):
        mock_gemini.return_value = "OK"
        self.client.login(username="keyuser", password="Password123!")

        valid_key = "AIzaSyFakeValidKey123456789"
        res = self.client.post(
            reverse('ai_assistant:key_save'),
            data=json.dumps({'action': 'save', 'gemini_key': valid_key}),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data['status'], 'saved')

        # Check persistence
        self.user.refresh_from_db()
        self.assertTrue(self.user.has_gemini_key)
        self.assertEqual(self.user.gemini_api_key, valid_key)

    def test_api_key_remove(self):
        self.user.gemini_api_key = "AIzaSyTestKey123"
        self.user.save()
        self.client.login(username="keyuser", password="Password123!")

        res = self.client.post(
            reverse('ai_assistant:key_save'),
            data=json.dumps({'action': 'remove'}),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.has_gemini_key)
        self.assertEqual(self.user.gemini_api_key, "")


class SmartAssistantAndChatTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="chatuser",
            email="chatuser@gmail.com",
            password="Password123!",
            is_email_verified=True
        )
        self.category = Category.objects.create(name="Photography", slug="photography")
        self.item = Item.objects.create(
            owner=self.user,
            category=self.category,
            title="Canon EOS 200D DSLR Camera",
            slug="canon-eos-200d-dslr-camera",
            daily_price=200.00,
            is_available=True
        )

    def test_off_topic_query_politely_rejected(self):
        self.client.login(username="chatuser", password="Password123!")
        res = self.client.post(
            reverse('ai_assistant:chat_api'),
            data=json.dumps({'query': 'Write python code to reverse a binary tree'}),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        # Polite redirection message
        self.assertTrue("BorrowBuddy" in data['reply_html'] or "BorrowBuddy" in data['reply'])

    def test_inventory_search_returns_real_listings(self):
        self.client.login(username="chatuser", password="Password123!")
        res = self.client.post(
            reverse('ai_assistant:chat_api'),
            data=json.dumps({'query': 'I need a Canon DSLR camera for 2 days'}),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(data['count'], 1)
        self.assertIn("Canon EOS 200D DSLR Camera", data['reply_html'])
        self.assertIn("/listings/item/canon-eos-200d-dslr-camera/", data['reply_html'])

    def test_chat_history_persistence_and_reset(self):
        self.client.login(username="chatuser", password="Password123!")

        # Send a message
        self.client.post(
            reverse('ai_assistant:chat_api'),
            data=json.dumps({'query': 'Do you have cameras available?'}),
            content_type='application/json'
        )
        # Check ChatMessage records exist for this user
        messages = ChatMessage.objects.filter(user=self.user)
        self.assertEqual(messages.count(), 2)  # 1 user + 1 assistant

        # Fetch history via API
        history_res = self.client.get(reverse('ai_assistant:chat_history'))
        self.assertEqual(history_res.status_code, 200)
        self.assertEqual(len(history_res.json()['messages']), 2)

        # Reset chat history
        reset_res = self.client.post(reverse('ai_assistant:chat_reset'))
        self.assertEqual(reset_res.status_code, 200)
        self.assertEqual(ChatMessage.objects.filter(user=self.user).count(), 0)


class AiModulesTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="moduser",
            email="moduser@gmail.com",
            password="Password123!",
            is_email_verified=True
        )
        self.category = Category.objects.create(name="Books & Education", slug="books-education")
        self.calc_item = Item.objects.create(
            owner=self.user,
            category=self.category,
            title="Casio ClassWiz FX-991CW Calculator",
            slug="casio-classwiz-fx-991cw",
            daily_price=40.00,
            is_available=True
        )

    def test_scan_and_find_api(self):
        self.client.login(username="moduser", password="Password123!")
        # Create a tiny 1x1 dummy image file with calculator in filename
        img_content = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
        uploaded = SimpleUploadedFile("casio_calculator.png", img_content, content_type="image/png")

        res = self.client.post(
            reverse('ai_assistant:scan_api'),
            {'scan_image': uploaded}
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data['detected_item'], 'Scientific Calculator')
        self.assertGreaterEqual(len(data['matches']), 1)
        self.assertEqual(data['matches'][0]['title'], "Casio ClassWiz FX-991CW Calculator")

    def test_listing_writer_api(self):
        self.client.login(username="moduser", password="Password123!")
        res = self.client.post(
            reverse('ai_assistant:listing_writer'),
            data=json.dumps({
                'title': 'Sony Alpha A6400 Camera',
                'category_id': self.category.id,
                'condition': 'like_new',
                'custom_instructions': 'Emphasize that 2 batteries and 16-50mm lens are included',
                'conversation_history': [],
                'user_message': 'generate'
            }),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data.get('success'))
        self.assertIn('description', data['data'])
        self.assertIn('suggested_price', data['data'])

    def test_price_calculator_api(self):
        res = self.client.post(
            reverse('ai_assistant:price_calculator'),
            data=json.dumps({
                'item_title': 'DSLR Camera',
                'retail_price': 50000,
                'days': 4,
                'daily_rate': 250
            }),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data['borrow_cost'], 1000)
        self.assertEqual(data['money_saved'], 49000)
        self.assertGreater(data['co2_saved'], 0)


class GmailRegistrationAndVerificationTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_reject_non_gmail_addresses(self):
        # Non-gmail addresses must be rejected
        invalid_emails = [
            'student@yahoo.com',
            'user@outlook.com',
            'test@hotmail.com',
            'college@lpu.in',
            'fake@gmail.com.co',
            'invalid@gmail',
        ]
        for em in invalid_emails:
            res = self.client.post(reverse('accounts:register'), {
                'username': f'user_{em[:5]}',
                'first_name': 'Test',
                'last_name': 'User',
                'email': em,
                'password': 'ComplexPassword123!',
                'password2': 'ComplexPassword123!'
            })
            # Form should fail and not redirect to OTP page
            self.assertNotEqual(res.status_code, 302)
            self.assertEqual(User.objects.filter(email=em).count(), 0)

    def test_valid_gmail_registration_triggers_otp(self):
        valid_email = "borrowbuddy.test@gmail.com"
        res = self.client.post(reverse('accounts:register'), {
            'username': 'gooduser',
            'first_name': 'Good',
            'last_name': 'User',
            'email': valid_email,
            'password1': 'ComplexPassword123!',
            'password2': 'ComplexPassword123!'
        })
        self.assertEqual(res.status_code, 302)
        self.assertRedirects(res, reverse('accounts:verify_otp'))

        # User is created but unverified and inactive
        user = User.objects.get(email=valid_email)
        self.assertFalse(user.is_email_verified)
        self.assertFalse(user.is_active)

        # Email OTP was generated
        otp_record = EmailOTP.objects.filter(email=valid_email, is_used=False).first()
        self.assertIsNotNone(otp_record)
        self.assertEqual(len(otp_record.otp), 6)

        # Email was dispatched
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(otp_record.otp, mail.outbox[0].body)

    def test_unverified_user_cannot_login(self):
        # Register user
        user = User.objects.create_user(
            username="unverifiedguy",
            email="unverifiedguy@gmail.com",
            password="Password123!",
            is_email_verified=False,
            is_active=False
        )

        res = self.client.post(reverse('accounts:login'), {
            'username': 'unverifiedguy',
            'password': 'Password123!'
        })
        # Must redirect to verify-otp and NOT log in
        self.assertEqual(res.status_code, 302)
        self.assertRedirects(res, reverse('accounts:verify_otp'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_correct_otp_verifies_and_logs_in_user(self):
        user = User.objects.create_user(
            username="otpverifyme",
            email="otpverifyme@gmail.com",
            password="Password123!",
            is_email_verified=False,
            is_active=False
        )
        otp = EmailOTP.objects.create(email=user.email, otp="765432")

        # Set session as if redirected from register
        session = self.client.session
        session['pending_user_id'] = user.id
        session.save()

        # Submit wrong OTP
        wrong_res = self.client.post(reverse('accounts:verify_otp'), {'otp': '111111'})
        self.assertEqual(wrong_res.status_code, 200)
        user.refresh_from_db()
        self.assertFalse(user.is_email_verified)

        # Submit correct OTP
        correct_res = self.client.post(reverse('accounts:verify_otp'), {'otp': '765432'})
        self.assertEqual(correct_res.status_code, 302)
        self.assertRedirects(correct_res, reverse('accounts:dashboard'))

        user.refresh_from_db()
        self.assertTrue(user.is_email_verified)
        self.assertTrue(user.is_active)
        otp.refresh_from_db()
        self.assertTrue(otp.is_used)

        # User is authenticated in session
        self.assertEqual(int(self.client.session['_auth_user_id']), user.id)
