from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from catalog.models import Author, Book
from shop_orders.models import Order, OrderItem

User = get_user_model()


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


class CheckoutViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='checkout-reader',
            email='checkout-reader@example.com',
            password='CheckoutSafePassword!123',
        )
        author = Author.objects.create(name='Автор заказа')
        cls.book = Book.objects.create(
            title='Книга для оформления',
            slug='checkout-book',
            author=author,
            price=Decimal('12.50'),
            description='Основная книга для тестирования оформления.',
            in_stock=True,
        )
        cls.second_book = Book.objects.create(
            title='Вторая книга для оформления',
            slug='checkout-second-book',
            author=author,
            price=Decimal('7.25'),
            description='Вторая книга для тестирования оформления.',
            in_stock=True,
        )
        cls.unavailable_book = Book.objects.create(
            title='Книга не в наличии',
            slug='checkout-unavailable-book',
            author=author,
            price=Decimal('5.00'),
            description='Книга временно недоступна.',
            in_stock=False,
        )

    def setUp(self):
        self.client.force_login(self.user)

    def set_cart(self, cart):
        session = self.client.session
        session['shopping_cart'] = cart
        session.save()

    def test_checkout_is_post_only(self):
        response = self.client.get(reverse('orders:checkout'))

        self.assertEqual(response.status_code, 405)
        self.assertEqual(Order.objects.count(), 0)

    def test_checkout_requires_login_and_preserves_cart(self):
        self.client.logout()
        self.set_cart({str(self.book.pk): 2})

        response = self.client.post(reverse('orders:checkout'))

        expected_url = f"{reverse('accounts:login')}?next=%2Fcart%2F"
        self.assertRedirects(response, expected_url)
        self.assertEqual(
            self.client.session['shopping_cart'],
            {str(self.book.pk): 2},
        )
        self.assertEqual(Order.objects.count(), 0)

    def test_empty_cart_cannot_be_checked_out(self):
        response = self.client.post(reverse('orders:checkout'))

        self.assertRedirects(response, reverse('orders:cart'))
        self.assertEqual(Order.objects.count(), 0)
        self.assertTrue(
            any('пустую корзину' in str(message).lower()
                for message in get_messages(response.wsgi_request))
        )

    def test_successful_checkout_creates_order_items_and_clears_cart(self):
        self.set_cart({
            str(self.book.pk): 2,
            str(self.second_book.pk): 3,
        })

        response = self.client.post(reverse('orders:checkout'))

        self.assertRedirects(response, reverse('accounts:profile'))
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.get()
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.status, 'pending')
        self.assertEqual(order.items.count(), 2)

        first_item = order.items.get(book=self.book)
        second_item = order.items.get(book=self.second_book)
        self.assertEqual(first_item.quantity, 2)
        self.assertEqual(first_item.unit_price, Decimal('12.50'))
        self.assertEqual(second_item.quantity, 3)
        self.assertEqual(second_item.unit_price, Decimal('7.25'))
        self.assertNotIn('shopping_cart', self.client.session)

        self.assertTrue(
            any('успешно оформлен' in str(message).lower()
                for message in get_messages(response.wsgi_request))
        )

    def test_order_item_keeps_price_from_checkout_time(self):
        self.set_cart({str(self.book.pk): 1})

        response = self.client.post(reverse('orders:checkout'))
        self.assertRedirects(response, reverse('accounts:profile'))

        self.book.price = Decimal('99.99')
        self.book.save(update_fields=['price'])

        item = OrderItem.objects.get(order__user=self.user, book=self.book)
        self.assertEqual(item.unit_price, Decimal('12.50'))
        self.assertEqual(item.book.price, Decimal('99.99'))

    def test_unavailable_book_prevents_checkout_and_keeps_cart(self):
        self.set_cart({
            str(self.book.pk): 1,
            str(self.unavailable_book.pk): 1,
        })

        response = self.client.post(reverse('orders:checkout'))

        self.assertRedirects(response, reverse('orders:cart'))
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(
            self.client.session['shopping_cart'],
            {
                str(self.book.pk): 1,
                str(self.unavailable_book.pk): 1,
            },
        )
        self.assertTrue(
            any('нет в наличии' in str(message).lower()
                for message in get_messages(response.wsgi_request))
        )

    def test_deleted_book_is_removed_from_cart_without_creating_order(self):
        deleted_book_id = self.second_book.pk
        self.set_cart({
            str(self.book.pk): 2,
            str(deleted_book_id): 1,
        })
        Book.objects.filter(pk=deleted_book_id).delete()

        response = self.client.post(reverse('orders:checkout'))

        self.assertRedirects(response, reverse('orders:cart'))
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(
            self.client.session['shopping_cart'],
            {str(self.book.pk): 2},
        )

    def test_checkout_ignores_invalid_session_cart_values(self):
        self.set_cart({
            str(self.book.pk): 2,
            'not-an-id': 1,
            str(self.second_book.pk): 0,
            str(self.unavailable_book.pk): True,
        })

        response = self.client.post(reverse('orders:checkout'))

        self.assertRedirects(response, reverse('accounts:profile'))
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.get()
        self.assertEqual(order.items.count(), 1)
        item = order.items.get()
        self.assertEqual(item.book, self.book)
        self.assertEqual(item.quantity, 2)

    def test_cart_view_skips_invalid_and_deleted_session_items(self):
        self.set_cart({
            str(self.book.pk): 2,
            'not-an-id': 4,
            str(self.second_book.pk): 0,
            str(self.unavailable_book.pk): True,
            '99999999': 1,
        })

        response = self.client.get(reverse('orders:cart'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['cart_items']), 1)
        item = response.context['cart_items'][0]
        self.assertEqual(item['book'], self.book)
        self.assertEqual(item['quantity'], 2)
        self.assertEqual(item['line_total'], Decimal('25.00'))
        self.assertEqual(response.context['cart_total'], Decimal('25.00'))

    def test_adding_unavailable_book_does_not_change_cart(self):
        response = self.client.post(
            reverse('orders:cart_add', args=[self.unavailable_book.pk])
        )

        self.assertRedirects(response, reverse('orders:cart'))
        self.assertNotIn('shopping_cart', self.client.session)


class OrderHistoryEndpointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username='order-owner',
            password='OrderOwnerSafePassword!123',
        )
        cls.other_user = User.objects.create_user(
            username='other-order-owner',
            password='OtherOwnerSafePassword!123',
        )
        author = Author.objects.create(name='Автор истории заказов')
        book = Book.objects.create(
            title='Книга для истории',
            slug='order-history-book',
            author=author,
            price=Decimal('10.00'),
            description='Книга для проверки доступа к заказам.',
            in_stock=True,
        )
        cls.own_order = Order.objects.create(user=cls.owner)
        OrderItem.objects.create(
            order=cls.own_order,
            book=book,
            quantity=1,
            unit_price=Decimal('10.00'),
        )
        cls.foreign_order = Order.objects.create(user=cls.other_user)

    def test_order_list_redirects_authenticated_user_to_profile_history(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse('orders:order_list'))

        self.assertRedirects(response, reverse('accounts:profile'))

    def test_order_list_redirects_anonymous_user_to_login(self):
        response = self.client.get(reverse('orders:order_list'))

        expected_url = f"{reverse('accounts:login')}?next=/accounts/profile/"
        self.assertRedirects(response, expected_url)

    def test_order_detail_redirects_owner_to_profile_history(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse('orders:order_detail', args=[self.own_order.pk])
        )

        self.assertRedirects(response, reverse('accounts:profile'))

    def test_order_detail_does_not_disclose_another_users_order(self):
        self.client.force_login(self.owner)

        response = self.client.get(
            reverse('orders:order_detail', args=[self.foreign_order.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_order_detail_requires_authentication(self):
        response = self.client.get(
            reverse('orders:order_detail', args=[self.own_order.pk])
        )

        expected_url = f"{reverse('accounts:login')}?next=/accounts/profile/"
        self.assertRedirects(response, expected_url)
