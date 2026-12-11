from django.urls import path

from . import views

app_name = 'catalog'

urlpatterns = [
    # Главная страница — список книг.
    path('', views.book_list, name='book_list'),

    # Подробная информация о книге.
    path('books/<int:book_id>/', views.book_detail, name='book_detail'),

    # Избранное хранится в сессии, поэтому отдельная модель БД не нужна.
    path('favorites/', views.favorites, name='favorites'),
    path('favorites/toggle/<int:book_id>/', views.toggle_favorite, name='toggle_favorite'),

    # Поиск и фильтрация каталога.
    path('search/', views.search, name='search'),
]
