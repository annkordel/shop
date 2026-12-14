from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Author, Book
from shop_orders.models import Order, OrderItem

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


class AuthenticationViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = 'OriginalSafePassword!123'
        cls.user = User.objects.create_user(
            username='backend-reader',
            email='backend-reader@example.com',
            password=cls.password,
        )

    def test_login_with_valid_credentials_uses_default_redirect(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'backend-reader',
            'password': self.password,
        })

        self.assertRedirects(response, reverse('catalog:book_list'))
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_login_respects_safe_relative_next_parameter(self):
        response = self.client.post(
            f"{reverse('accounts:login')}?next=/favorites/",
            {
                'username': 'backend-reader',
                'password': self.password,
            },
        )

        self.assertRedirects(response, '/favorites/')

    def test_login_rejects_external_next_parameter(self):
        response = self.client.post(
            f"{reverse('accounts:login')}?next=https://malicious.example/",
            {
                'username': 'backend-reader',
                'password': self.password,
            },
        )

        self.assertRedirects(response, reverse('catalog:book_list'))

    def test_login_with_invalid_credentials_renders_form_again(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'backend-reader',
            'password': 'WrongPassword!123',
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertTrue(response.context['form'].errors)

    def test_invalid_registration_does_not_create_user(self):
        response = self.client.post(reverse('accounts:register'), {
            'username': 'invalid-reader',
            'email': 'invalid-reader@example.com',
            'password1': 'SafePassword!123',
            'password2': 'DifferentPassword!456',
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='invalid-reader').exists())
        self.assertTrue(response.context['form'].errors)

    def test_profile_requires_authentication(self):
        response = self.client.get(reverse('accounts:profile'))

        expected_url = f"{reverse('accounts:login')}?next=/accounts/profile/"
        self.assertRedirects(response, expected_url)

    def test_profile_shows_only_current_users_orders_and_calculates_total(self):
        author = Author.objects.create(name='Автор заказов профиля')
        book = Book.objects.create(
            title='Книга для истории заказов',
            slug='profile-order-book',
            author=author,
            price=Decimal('99.00'),
            description='Цена в заказе должна быть сохранена отдельно.',
            in_stock=True,
        )
        own_order = Order.objects.create(user=self.user)
        own_item = OrderItem.objects.create(
            order=own_order,
            book=book,
            quantity=3,
            unit_price=Decimal('12.50'),
        )
        other_user = User.objects.create_user(
            username='another-reader',
            password='AnotherSafePassword!123',
        )
        Order.objects.create(user=other_user)

        self.client.force_login(self.user)
        response = self.client.get(reverse('accounts:profile'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['order_count'], 1)
        self.assertEqual(list(response.context['orders']), [own_order])
        self.assertEqual(response.context['orders'][0].total_amount, Decimal('37.50'))
        self.assertContains(response, book.title)
        self.assertEqual(own_item.unit_price, Decimal('12.50'))

    def test_password_change_updates_current_users_password(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse('accounts:password_change'), {
            'old_password': self.password,
            'new_password1': 'NewSafePassword!456',
            'new_password2': 'NewSafePassword!456',
        })

        self.assertRedirects(response, reverse('accounts:password_change_done'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewSafePassword!456'))

    def test_password_change_requires_authentication(self):
        response = self.client.get(reverse('accounts:password_change'))

        expected_url = f"{reverse('accounts:login')}?next=/accounts/password/change/"
        self.assertRedirects(response, expected_url)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_sends_email_to_matching_account(self):
        mail.outbox.clear()

        response = self.client.post(reverse('accounts:password_reset'), {
            'email': 'backend-reader@example.com',
        })

        self.assertRedirects(response, reverse('accounts:password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['backend-reader@example.com'])
        self.assertIn('восстановление пароля', mail.outbox[0].body.lower())
