from decimal import Decimal, InvalidOperation

from django.core.paginator import Paginator
from django.db import connection
from django.db.models import CharField, F, Func, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Book, Category


FAVORITES_SESSION_KEY = 'favorite_book_ids'
BOOKS_PER_PAGE = 12


class UnicodeCasefold(Func):
    function = 'UNICODE_CASEFOLD'
    arity = 1
    output_field = CharField()


def _get_favorite_ids(request):
    """Return clean, unique integer book IDs stored in the user's session."""
    raw_ids = request.session.get(FAVORITES_SESSION_KEY, [])
    if not isinstance(raw_ids, list):
        return []

    favorite_ids = []
    for value in raw_ids:
        try:
            book_id = int(value)
        except (TypeError, ValueError):
            continue
        if book_id > 0 and book_id not in favorite_ids:
            favorite_ids.append(book_id)
    return favorite_ids


def _parse_price(value, parameter_name, errors):
    """Parse a non-negative decimal price; report invalid input to the template."""
    if value in (None, ''):
        return None

    try:
        price = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        errors.append(f'Параметр {parameter_name}: введите корректную цену.')
        return None

    if not price.is_finite() or price < 0:
        errors.append(f'Параметр {parameter_name}: цена должна быть неотрицательным числом.')
        return None

    return price


def _catalog_response(request):
    """Build the filtered and paginated catalog context used by catalog pages."""
    books = Book.objects.select_related('author').prefetch_related('categories')
    errors = []

    search_query = request.GET.get('q', '').strip()
    category_value = request.GET.get('category', '').strip()
    minimum_price = _parse_price(request.GET.get('price_min'), 'price_min', errors)
    maximum_price = _parse_price(request.GET.get('price_max'), 'price_max', errors)

    if search_query:
        # Search only fields present in the agreed Book/Author schema.
        # SQLite's built-in case-insensitive LIKE does not fully support Cyrillic.
        # Use Python's Unicode casefold through a registered SQLite SQL function.
        if connection.vendor == 'sqlite':
            folded_query = search_query.casefold()
            books = books.annotate(
                _search_title=UnicodeCasefold(F('title')),
                _search_description=UnicodeCasefold(F('description')),
                _search_author=UnicodeCasefold(F('author__name')),
            ).filter(
                Q(_search_title__contains=folded_query)
                | Q(_search_description__contains=folded_query)
                | Q(_search_author__contains=folded_query)
            )
        else:
            books = books.filter(
                Q(title__icontains=search_query)
                | Q(description__icontains=search_query)
                | Q(author__name__icontains=search_query)
            )

    if category_value:
        if category_value.isdecimal():
            books = books.filter(categories__id=int(category_value))
        else:
            errors.append('Параметр category должен содержать идентификатор категории.')

    if minimum_price is not None:
        books = books.filter(price__gte=minimum_price)
    if maximum_price is not None:
        books = books.filter(price__lte=maximum_price)
    if minimum_price is not None and maximum_price is not None and minimum_price > maximum_price:
        errors.append('Минимальная цена не может быть больше максимальной.')
        # Do not silently return a misleading subset when the range is contradictory.
        books = Book.objects.none()

    brand_value = request.GET.get('brand', '').strip()
    if brand_value:
        # There is no brand field or Brand model in the supplied database schema.
        errors.append('Фильтр по бренду пока недоступен: поле бренда отсутствует в модели Book.')

    books = books.distinct().order_by('-created_at', '-pk')
    paginator = Paginator(books, BOOKS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_parameters = request.GET.copy()
    query_parameters.pop('page', None)

    context = {
        'page_type': 'catalog',
        'page_title': 'Каталог книг',
        'books': page_obj.object_list,
        'page_obj': page_obj,
        'is_paginated': page_obj.has_other_pages(),
        'categories': Category.objects.order_by('name'),
        'search_query': search_query,
        'selected_category': category_value,
        'price_min': request.GET.get('price_min', ''),
        'price_max': request.GET.get('price_max', ''),
        'filter_errors': errors,
        'pagination_query_string': query_parameters.urlencode(),
    }
    return render(request, 'home.html', context)


def book_list(request):
    """Display the catalog with optional category/price filters and pagination."""
    return _catalog_response(request)


def search(request):
    """Display catalog search results using the same filter rules as the catalog."""
    return _catalog_response(request)


def book_detail(request, book_id):
    """Load one book and expose it to the frontend's existing page template."""
    book = get_object_or_404(
        Book.objects.select_related('author').prefetch_related('categories'),
        pk=book_id,
    )
    return render(request, 'home.html', {
        'page_type': 'book_detail',
        'page_title': book.title,
        'selected_book': book,
    })


def favorites(request):
    """Show favorite books saved in the current browser session."""
    favorite_ids = _get_favorite_ids(request)
    favorite_books = (
        Book.objects.filter(pk__in=favorite_ids)
        .select_related('author')
        .prefetch_related('categories')
        .order_by('-created_at', '-pk')
    )
    return render(request, 'home.html', {
        'page_type': 'favorites',
        'page_title': 'Избранное',
        'books': favorite_books,
        'favorite_book_ids': favorite_ids,
    })


@require_POST
def toggle_favorite(request, book_id):
    """Add/remove a book from session favorites. This endpoint changes state via POST."""
    book = get_object_or_404(Book, pk=book_id)
    favorite_ids = _get_favorite_ids(request)

    if book.pk in favorite_ids:
        favorite_ids.remove(book.pk)
    else:
        favorite_ids.append(book.pk)

    request.session[FAVORITES_SESSION_KEY] = favorite_ids
    request.session.modified = True

    # Let the frontend return the visitor to the page where the button was clicked,
    # but never redirect to an external host.
    next_url = request.POST.get('next')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect('catalog:favorites')
