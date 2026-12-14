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

def _convert_english_layout_to_russian(value):
    english = "qwertyuiop[]asdfghjkl;'zxcvbnm,./"
    russian = "йцукенгшщзхъфывапролджэячсмитьбю."

    translation = str.maketrans(
        english + english.upper(),
        russian + russian.upper()
    )

    return value.translate(translation)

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
    books = Book.objects.select_related('author').prefetch_related('categories')
    categories = Category.objects.order_by('name')

    search_query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()
    sort_option = request.GET.get('sort', 'date')

    errors = []

    min_price = _parse_price(request.GET.get('min_price'), 'min_price', errors)
    max_price = _parse_price(request.GET.get('max_price'), 'max_price', errors)

    if min_price is not None:
        books = books.filter(price__gte=min_price)

    if max_price is not None:
        books = books.filter(price__lte=max_price)

    if min_price is not None and max_price is not None and min_price > max_price:
        errors.append('Минимальная цена не может быть больше максимальной.')
        books = Book.objects.none()

    if search_query:
        converted_query = _convert_english_layout_to_russian(search_query)

        search_variants = {search_query, converted_query}

        if connection.vendor == 'sqlite':
            books = books.annotate(
                title_search=UnicodeCasefold(F('title')),
                author_search=UnicodeCasefold(F('author__name'))
            )

            search_filter = Q()

            for query in search_variants:
                normalized_query = query.casefold()

                search_filter |= (
                        Q(title_search__contains=normalized_query) |
                        Q(author_search__contains=normalized_query)
                )

            books = books.filter(search_filter)

        else:
            search_filter = Q()

            for query in search_variants:
                search_filter |= (
                        Q(title__icontains=query) |
                        Q(author__name__icontains=query)
                )

            books = books.filter(search_filter)

    if category_id:
        books = books.filter(categories__id=category_id)

    sort_options = {
        'date': ('-created_at', '-pk'),
        'title': ('title', 'pk'),
        'author': ('author__name', 'title', 'pk'),
        'price_asc': ('price', 'title', 'pk'),
        'price_desc': ('-price', 'title', 'pk'),
    }

    if sort_option not in sort_options:
        sort_option = 'date'

    books = books.distinct().order_by(*sort_options[sort_option])

    paginator = Paginator(books, BOOKS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_parameters = request.GET.copy()
    query_parameters.pop('page', None)

    favorite_book_ids = _get_favorite_ids(request)

    return render(request, 'home.html', {
        'page_type': 'catalog',
        'page_obj': page_obj,
        'books': page_obj.object_list,
        'categories': categories,
        'search_query': search_query,
        'min_price': request.GET.get('min_price', ''),
        'max_price': request.GET.get('max_price', ''),
        'errors': errors,
        'selected_category': category_id,
        'sort_option': sort_option,
        'pagination_query_string': query_parameters.urlencode(),
        'favorite_book_ids': favorite_book_ids,
    })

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

    next_url = request.GET.get('next', '')

    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = ''

    return render(request, 'home.html', {
        'page_type': 'book_detail',
        'page_title': book.title,
        'selected_book': book,
        'next_url': next_url,
        'favorite_book_ids': _get_favorite_ids(request),
    })

def favorites(request):
    """Show favorite books with search, sorting and pagination."""
    favorite_ids = _get_favorite_ids(request)

    favorite_books = (
        Book.objects.filter(pk__in=favorite_ids)
        .select_related('author')
        .prefetch_related('categories')
    )

    search_query = request.GET.get(
        'search',
        request.GET.get('q', '')
    ).strip()

    sort_option = request.GET.get('sort', 'date')

    if sort_option == 'date_desc':
        sort_option = 'date'

    if search_query:
        converted_query = _convert_english_layout_to_russian(search_query)
        search_variants = {search_query, converted_query}

        if connection.vendor == 'sqlite':
            favorite_books = favorite_books.annotate(
                title_search=UnicodeCasefold(F('title')),
                author_search=UnicodeCasefold(F('author__name'))
            )

            search_filter = Q()

            for query in search_variants:
                normalized_query = query.casefold()
                search_filter |= (
                    Q(title_search__contains=normalized_query) |
                    Q(author_search__contains=normalized_query)
                )

            favorite_books = favorite_books.filter(search_filter)

        else:
            search_filter = Q()

            for query in search_variants:
                search_filter |= (
                    Q(title__icontains=query) |
                    Q(author__name__icontains=query)
                )

            favorite_books = favorite_books.filter(search_filter)

    sort_options = {
        'date': ('-created_at', '-pk'),
        'title': ('title', 'pk'),
        'author': ('author__name', 'title', 'pk'),
        'price_asc': ('price', 'title', 'pk'),
        'price_desc': ('-price', 'title', 'pk'),
    }

    if sort_option not in sort_options:
        sort_option = 'date'

    favorite_books = favorite_books.order_by(*sort_options[sort_option])

    paginator = Paginator(favorite_books, BOOKS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_parameters = request.GET.copy()
    query_parameters.pop('page', None)

    return render(request, 'home.html', {
        'page_type': 'favorites',
        'page_title': 'Избранное',
        'page_obj': page_obj,
        'books': page_obj.object_list,
        'search_query': search_query,
        'sort_option': sort_option,
        'pagination_query_string': query_parameters.urlencode(),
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
