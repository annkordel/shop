# Backend regression tests for the session-based cart.
# Testing: checkout/order tests intentionally assert 501 until the DB team
# supplies approved Order/OrderItem models and their ownership rules.

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.models import Author, Book


class SessionCartTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        author = Author.objects.create(name='Автор корзины')
        cls.book = Book.objects.create(
            title='Книга для корзины',
            slug='cart-book',
            author=author,
            price=Decimal('12.50'),
            description='Тестовая книга',
            in_stock=True,
        )

    def test_add_book_increments_session_quantity(self):
        response = self.client.post(reverse('orders:cart_add', args=[self.book.pk]))
        self.assertRedirects(response, reverse('orders:cart'))
        self.assertEqual(self.client.session['shopping_cart'][str(self.book.pk)], 1)

        self.client.post(reverse('orders:cart_add', args=[self.book.pk]))
        self.assertEqual(self.client.session['shopping_cart'][str(self.book.pk)], 2)

    def test_cart_view_calculates_total_from_database_price(self):
        self.client.post(reverse('orders:cart_add', args=[self.book.pk]))
        response = self.client.get(reverse('orders:cart'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['cart_total'], Decimal('12.50'))

    def test_remove_book_clears_session_item(self):
        self.client.post(reverse('orders:cart_add', args=[self.book.pk]))
        response = self.client.post(reverse('orders:cart_remove', args=[self.book.pk]))
        self.assertRedirects(response, reverse('orders:cart'))
        self.assertNotIn(str(self.book.pk), self.client.session['shopping_cart'])

    def test_add_requires_post(self):
        response = self.client.get(reverse('orders:cart_add', args=[self.book.pk]))
        self.assertEqual(response.status_code, 405)

    def test_checkout_is_explicitly_not_implemented_until_order_schema_exists(self):
        response = self.client.post(reverse('orders:checkout'))
        self.assertEqual(response.status_code, 501)

    def test_order_history_is_explicitly_not_implemented(self):
        response = self.client.get(reverse('orders:order_list'))
        self.assertEqual(response.status_code, 501)
