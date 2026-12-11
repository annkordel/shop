from decimal import Decimal

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.models import Book


CART_SESSION_KEY = 'shopping_cart'


def _get_cart(request):
    """Return a sanitized {book_id: quantity} cart from the session."""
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
    """Render current session cart and calculate totals from current DB prices."""
    cart = _get_cart(request)
    books = Book.objects.filter(pk__in=[int(book_id) for book_id in cart]).select_related('author')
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
    """Add one available book to the session cart; no Order model is needed."""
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
    """Remove a book from the session cart. item_id is the Book primary key."""
    cart = _get_cart(request)
    cart.pop(str(item_id), None)
    request.session[CART_SESSION_KEY] = cart
    request.session.modified = True
    return redirect('orders:cart')


def checkout(request):
    """Checkout is intentionally blocked until order tables are approved."""
    # TODO (DATABASE): implement Order/OrderItem creation in a transaction after
    # the database developer supplies the approved schema and deletion rules.
    # TODO (FRONTEND): provide the checkout form/confirmation contract.
    return HttpResponse(
        'Оформление заказа временно недоступно: ожидается согласованная структура заказов.',
        status=501,
    )


def order_list(request):
    """Order history cannot be queried until an Order model exists."""
    # TODO (DATABASE): provide Order and OrderItem models, including user ownership.
    return HttpResponse(
        'История заказов станет доступна после добавления моделей заказов.',
        status=501,
    )


def order_detail(request, order_id):
    """Order detail awaits the approved Order schema."""
    # TODO (DATABASE): implement lookup and ownership check when Order exists.
    return HttpResponse(
        'Подробная информация о заказе пока не реализована.',
        status=501,
    )
