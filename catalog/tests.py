# Backend regression tests for catalog behavior.
# Testing: these assert the current agreed schema and URL names; extend or adjust
# them when frontend form names, filter rules, or the database contract are finalized.

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Author, Book, Category


class CatalogViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = Author.objects.create(name='Тестовый автор')
        cls.category = Category.objects.create(name='Тестовая категория')
        cls.book = Book.objects.create(
            title='Тестовая книга',
            slug='test-book',
            author=cls.author,
            price=Decimal('19.90'),
            description='Описание для поиска',
            in_stock=True,
        )
        cls.book.categories.add(cls.category)

    def test_catalog_page_returns_books_and_category_filters(self):
        response = self.client.get(reverse('catalog:book_list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['books']), [self.book])
        self.assertContains(response, 'Книжный магазин')

    def test_search_matches_title_and_author(self):
        response = self.client.get(reverse('catalog:search'), {'q': 'тестовый автор'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['books']), [self.book])

        response = self.client.get(reverse('catalog:search'), {'q': 'тестовая книга'})
        self.assertEqual(list(response.context['books']), [self.book])

    def test_search_is_unicode_case_insensitive_for_cyrillic(self):
        response = self.client.get(reverse('catalog:search'), {'q': 'тестовая книга'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['books']), [self.book])

    def test_category_and_price_filters_can_be_combined(self):
        response = self.client.get(reverse('catalog:book_list'), {
            'category': str(self.category.pk),
            'min_price': '10.00',
            'max_price': '20.00',
        })
        self.assertEqual(list(response.context['books']), [self.book])

    def test_invalid_price_is_reported_without_server_error(self):
        response = self.client.get(reverse('catalog:book_list'), {'min_price': 'not-a-price'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['errors'])

    def test_detail_view_loads_requested_book(self):
        response = self.client.get(reverse('catalog:book_detail', args=[self.book.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selected_book'], self.book)

    def test_missing_book_returns_404(self):
        response = self.client.get(reverse('catalog:book_detail', args=[999999]))
        self.assertEqual(response.status_code, 404)

    def test_favorite_toggle_adds_and_removes_book(self):
        toggle_url = reverse('catalog:toggle_favorite', args=[self.book.pk])
        favorites_url = reverse('catalog:favorites')

        response = self.client.post(toggle_url)
        self.assertRedirects(response, favorites_url)
        self.assertIn(self.book.pk, self.client.session['favorite_book_ids'])

        self.client.post(toggle_url)
        self.assertNotIn(self.book.pk, self.client.session['favorite_book_ids'])

    def test_favorite_toggle_accepts_same_host_return_url(self):
        response = self.client.post(
            reverse('catalog:toggle_favorite', args=[self.book.pk]),
            {'next': '/'},
        )
        self.assertRedirects(response, '/')

    def test_favorite_toggle_rejects_get(self):
        response = self.client.get(reverse('catalog:toggle_favorite', args=[self.book.pk]))
        self.assertEqual(response.status_code, 405)

    def test_catalog_paginates_results(self):
        for number in range(13):
            book = Book.objects.create(
                title=f'Дополнительная книга {number}',
                slug=f'extra-book-{number}',
                author=self.author,
                price=Decimal('5.00'),
                description='Для тестирования пагинации',
                in_stock=True,
            )
            book.categories.add(self.category)

        response = self.client.get(reverse('catalog:book_list'), {'page': '2'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_obj'].number, 2)
        self.assertEqual(len(response.context['books']), 2)


    def test_favorites_search_matches_title_and_author(self):
        self.client.post(
            reverse('catalog:toggle_favorite', args=[self.book.pk])
        )

        response = self.client.get(
            reverse('catalog:favorites'),
            {'q': 'тестовая книга'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['books']), [self.book])

        response = self.client.get(
            reverse('catalog:favorites'),
            {'q': 'тестовый автор'},
        )

        self.assertEqual(list(response.context['books']), [self.book])

    def test_favorites_sort_by_title(self):
        second_book = Book.objects.create(
            title='Альфа',
            slug='alpha-book',
            author=self.author,
            price=Decimal('10.00'),
            in_stock=True,
        )

        self.client.post(
            reverse('catalog:toggle_favorite', args=[self.book.pk])
        )
        self.client.post(
            reverse('catalog:toggle_favorite', args=[second_book.pk])
        )

        response = self.client.get(
            reverse('catalog:favorites'),
            {'sort': 'title'},
        )

        self.assertEqual(
            list(response.context['books']),
            [second_book, self.book],
        )

    def test_favorites_paginates_results(self):
        favorite_ids = []

        for number in range(13):
            book = Book.objects.create(
                title=f'Favorite book {number}',
                slug=f'favorite-book-{number}',
                author=self.author,
                price=Decimal('5.00'),
                in_stock=True,
            )
            favorite_ids.append(book.pk)

        session = self.client.session
        session['favorite_book_ids'] = favorite_ids
        session.save()

        response = self.client.get(
            reverse('catalog:favorites'),
            {'page': '2', 'sort': 'title'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_obj'].number, 2)
        self.assertEqual(len(response.context['books']), 1)
        self.assertEqual(
            response.context['pagination_query_string'],
            'sort=title',
        )

    def _create_price_sorted_books(self):
        cheap_book = Book.objects.create(
            title='Дешёвая книга',
            slug='cheap-book',
            author=self.author,
            price=Decimal('5.00'),
            in_stock=True,
        )

        expensive_book = Book.objects.create(
            title='Дорогая книга',
            slug='expensive-book',
            author=self.author,
            price=Decimal('30.00'),
            in_stock=True,
        )

        return cheap_book, expensive_book

    def test_catalog_sort_by_price_ascending(self):
        cheap_book, expensive_book = self._create_price_sorted_books()

        response = self.client.get(
            reverse('catalog:book_list'),
            {'sort': 'price_asc'},
        )

        self.assertEqual(
            list(response.context['books']),
            [cheap_book, self.book, expensive_book],
        )

    def test_catalog_sort_by_price_descending(self):
        cheap_book, expensive_book = self._create_price_sorted_books()

        response = self.client.get(
            reverse('catalog:book_list'),
            {'sort': 'price_desc'},
        )

        self.assertEqual(
            list(response.context['books']),
            [expensive_book, self.book, cheap_book],
        )

    def test_favorites_sort_by_price_ascending(self):
        cheap_book, expensive_book = self._create_price_sorted_books()

        session = self.client.session
        session['favorite_book_ids'] = [
            self.book.pk,
            expensive_book.pk,
            cheap_book.pk,
        ]
        session.save()

        response = self.client.get(
            reverse('catalog:favorites'),
            {'sort': 'price_asc'},
        )

        self.assertEqual(
            list(response.context['books']),
            [cheap_book, self.book, expensive_book],
        )

    def test_favorites_sort_by_price_descending(self):
        cheap_book, expensive_book = self._create_price_sorted_books()

        session = self.client.session
        session['favorite_book_ids'] = [
            self.book.pk,
            expensive_book.pk,
            cheap_book.pk,
        ]
        session.save()

        response = self.client.get(
            reverse('catalog:favorites'),
            {'sort': 'price_desc'},
        )

        self.assertEqual(
            list(response.context['books']),
            [expensive_book, self.book, cheap_book],
        )
