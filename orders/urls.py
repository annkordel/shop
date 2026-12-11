main

"""
from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    # Просмотр корзины
    path('cart/', views.cart_detail, name='cart'),

    # Добавление книги в корзину
    path('cart/add/<int:book_id>/', views.cart_add, name='cart_add'),

    # Удаление позиции из корзины
    path('cart/remove/<int:item_id>/', views.cart_remove, name='cart_remove'),

    # Оформление заказа
    path('checkout/', views.checkout, name='checkout'),

    # История заказов пользователя
    path('orders/', views.order_list, name='order_list'),

    # Подробная информация о заказе
    path('orders/<int:order_id>/', views.order_detail, name='order_detail'),
]
"""

