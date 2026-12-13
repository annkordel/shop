from decimal import Decimal
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import REDIRECT_FIELD_NAME
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from catalog.models import Book
from shop_orders.models import Order, OrderItem


CART_SESSION_KEY = 'shopping_cart'


def _get_cart(request):
    raw_cart = request.session.get(CART_SESSION_KEY, {})
    if not isinstance(raw_cart, dict):
        return {}

    cart = {}
    for raw_book_id, raw_quantity in raw_cart.items():
        try:
            book_id = int(raw_book_id)
        except (TypeError, ValueError):
            continue

        if (
            book_id > 0
            and isinstance(raw_quantity, int)
            and not isinstance(raw_quantity, bool)
            and raw_quantity > 0
        ):
            cart[str(book_id)] = raw_quantity

    return cart


def cart_detail(request):
    cart = _get_cart(request)
    books = (
        Book.objects
        .filter(pk__in=[int(book_id) for book_id in cart])
        .select_related('author')
    )
    books_by_id = {book.pk: book for book in books}

    cart_items = []
    cart_total = Decimal('0.00')

    for raw_book_id, quantity in cart.items():
        book = books_by_id.get(int(raw_book_id))
        if book is None:
            continue

        line_total = book.price * quantity
        cart_items.append({
            'book': book,
            'quantity': quantity,
            'line_total': line_total,
        })
        cart_total += line_total

    return render(request, 'home.html', {
        'page_type': 'cart',
        'page_title': 'Корзина',
        'cart_items': cart_items,
        'cart_total': cart_total,
    })


@require_POST
def cart_add(request, book_id):
    book = get_object_or_404(Book, pk=book_id)
    if not book.in_stock:
        messages.error(request, 'Этой книги сейчас нет в наличии.')
        return redirect('orders:cart')

    cart = _get_cart(request)
    key = str(book.pk)
    cart[key] = cart.get(key, 0) + 1
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    messages.success(request, 'Книга добавлена в корзину.')
    return redirect('orders:cart')


@require_POST
def cart_remove(request, item_id):
    cart = _get_cart(request)
    cart.pop(str(item_id), None)
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    return redirect('orders:cart')


@require_POST
def checkout(request):
    if not request.user.is_authenticated:
        messages.info(request, 'Для оформления заказа сначала войдите в аккаунт.')
        login_url = reverse('accounts:login')
        cart_url = reverse('orders:cart')
        query = urlencode({REDIRECT_FIELD_NAME: cart_url})
        return redirect(f'{login_url}?{query}')

    cart = _get_cart(request)
    if not cart:
        messages.warning(request, 'Нельзя оформить пустую корзину.')
        return redirect('orders:cart')

    book_ids = [int(book_id) for book_id in cart]

    checkout_error = None
    missing_book_ids = []

    with transaction.atomic():
        books = list(
            Book.objects
            .select_for_update()
            .filter(pk__in=book_ids)
        )
        books_by_id = {book.pk: book for book in books}

        missing_book_ids = [
            book_id for book_id in book_ids
            if book_id not in books_by_id
        ]

        if missing_book_ids:
            checkout_error = 'Некоторые книги из корзины больше не существуют. Корзина обновлена.'
        else:
            unavailable_books = [
                book.title for book in books
                if not book.in_stock
            ]
            if unavailable_books:
                checkout_error = (
                    'Нельзя оформить заказ: нет в наличии — '
                    + ', '.join(unavailable_books)
                )
            else:
                order = Order.objects.create(user=request.user)
                OrderItem.objects.bulk_create([
                    OrderItem(
                        order=order,
                        book=books_by_id[int(book_id)],
                        quantity=quantity,
                        unit_price=books_by_id[int(book_id)].price,
                    )
                    for book_id, quantity in cart.items()
                ])

    if checkout_error:
        for book_id in missing_book_ids:
            cart.pop(str(book_id), None)
        request.session[CART_SESSION_KEY] = cart
        request.session.modified = True
        messages.error(request, checkout_error)
        return redirect('orders:cart')

    request.session.pop(CART_SESSION_KEY, None)
    request.session.modified = True
    messages.success(request, f'Заказ №{order.pk} успешно оформлен.')
    return redirect('accounts:profile')


def order_list(request):
    if not request.user.is_authenticated:
        login_url = reverse('accounts:login')
        query = urlencode({REDIRECT_FIELD_NAME: reverse('accounts:profile')})
        return redirect(f'{login_url}?{query}')
    return redirect('accounts:profile')


def order_detail(request, order_id):
    if not request.user.is_authenticated:
        login_url = reverse('accounts:login')
        query = urlencode({REDIRECT_FIELD_NAME: reverse('accounts:profile')})
        return redirect(f'{login_url}?{query}')

    get_object_or_404(Order, pk=order_id, user=request.user)
    return redirect('accounts:profile')
