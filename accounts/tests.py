# Backend regression tests for registration and authentication boundaries.
# Testing: add email-delivery and password-reset integration tests after an SMTP
# test backend and final frontend forms are agreed.

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .forms import RegistrationForm


User = get_user_model()


class RegistrationFormTests(TestCase):
    def test_valid_registration_data_is_accepted(self):
        form = RegistrationForm(data={
            'username': 'reader1',
            'email': 'reader@example.com',
            'password1': 'SafePassword!123',
            'password2': 'SafePassword!123',
        })
        self.assertTrue(form.is_valid(), form.errors)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username='existing-reader',
            email='reader@example.com',
            password='SafePassword!123',
        )
        form = RegistrationForm(data={
            'username': 'new-reader',
            'email': 'READER@example.com',
            'password1': 'AnotherSafePassword!123',
            'password2': 'AnotherSafePassword!123',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_successful_registration_creates_user_and_logs_them_in(self):
        response = self.client.post(reverse('accounts:register'), {
            'username': 'new-reader',
            'email': 'new-reader@example.com',
            'password1': 'SafePassword!123',
            'password2': 'SafePassword!123',
        })
        self.assertRedirects(response, reverse('catalog:book_list'))
        self.assertTrue(User.objects.filter(username='new-reader').exists())
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_logout_requires_post(self):
        response = self.client.get(reverse('accounts:logout'))
        self.assertEqual(response.status_code, 405)
