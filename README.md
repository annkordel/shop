# Книжный магазин

Учебный интернет-магазин книг на Django. Проект использует Django Templates, Bootstrap 5, SQLite и стандартную систему аутентификации Django.

## Реализовано в backend

- Каталог книг на основе моделей `Book`, `Author` и `Category` из приложения `catalog`.
- Поиск по названию книги, описанию и имени автора.
- Фильтрация каталога по категории и диапазону цен.
- Пагинация каталога — по 12 книг на страницу.
- Страница подробной информации о книге (backend передаёт объект `selected_book` в шаблон).
- Избранное в пользовательской сессии, без отдельной таблицы.
- Упрощённая корзина в пользовательской сессии; стоимость пересчитывается по текущей цене из БД.
- Регистрация, вход, выход, профиль, смена пароля и восстановление пароля по email на стандартной модели пользователя Django.
- Управление книгами, авторами и категориями через Django Admin.
- Backend-тесты для каталога, сессии корзины, избранного и регистрации.

## Пока не реализовано

- Оформление заказа и история заказов: в проекте пока нет согласованных моделей `Order` и `OrderItem`, поэтому соответствующие URL временно возвращают HTTP 501.
- Фильтр по бренду: в утверждённой модели `Book` отсутствует поле или связь с брендом.
- Отображение данных в интерфейсе: существующий `templates/home.html` пока содержит демонстрационную карточку. Frontend должен вывести переданный backend-контекст (см. раздел «Контракт для frontend» ниже).
- Реальная отправка email: по умолчанию используется console backend, который выводит письмо для сброса пароля в терминал. SMTP необходимо настроить отдельно для развёртывания.

## Требования

- Python 3.13+
- Зависимости из `requirements.txt` или `pyproject.toml`

## Локальный запуск через uv

```bash
uv sync
uv run python manage.py check
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Откройте `http://127.0.0.1:8000/`. Панель администратора находится по адресу `http://127.0.0.1:8000/admin/`.

Для отправки письма восстановления пароля в локальной разработке проверьте вывод терминала: console email backend печатает письмо и ссылку для сброса.

## Локальный запуск через pip

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Запуск тестов

```bash
python manage.py test
```

Или при использовании uv:

```bash
uv run python manage.py test
```

Тесты расположены в `catalog/tests.py`, `accounts/tests.py` и `orders/tests.py`. Это стартовый backend-набор: Testing может дополнять проверки после согласования итоговых сценариев и шаблонов.

## Запуск через Docker Compose

```bash
docker compose build
docker compose up
```

В отдельном терминале выполните миграции и создайте администратора:

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

SQLite хранится в именованном томе `sqlite_data`, загруженные изображения — в `media_data`. Команда контейнера намеренно не запускает миграции автоматически: их применение должно быть осознанным действием разработчика.

## Переменные окружения

| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| `DJANGO_SECRET_KEY` | Секретный ключ Django | Локальный ключ для разработки; обязательно заменить перед публикацией |
| `DJANGO_DEBUG` | Режим отладки | `True` |
| `DJANGO_ALLOWED_HOSTS` | Список разрешённых хостов через запятую | `127.0.0.1,localhost` |
| `DJANGO_DB_PATH` | Путь к файлу SQLite | `db.sqlite3` в корне проекта |
| `DJANGO_EMAIL_BACKEND` | Backend отправки email | `django.core.mail.backends.console.EmailBackend` |
| `DEFAULT_FROM_EMAIL` | Адрес отправителя | `webmaster@localhost` |

Перед развёртыванием установите `DJANGO_DEBUG=False`, задайте собственный `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` и SMTP/email backend. Не используйте локальные значения по умолчанию в production.

## Контракт для frontend

Backend передаёт в `home.html` параметр `page_type`, по которому frontend может выбрать содержимое страницы. Для каталога дополнительно передаются `books`, `page_obj`, `categories`, `search_query`, `selected_category`, `price_min`, `price_max`, `filter_errors` и `pagination_query_string`. Для детальной страницы передаётся `selected_book`; для избранного — `books`; для корзины — `cart_items` и `cart_total`.

Для изменения состояния отправляйте POST-запросы с CSRF-токеном:

- добавление/удаление избранного: `POST /favorites/toggle/<book_id>/`;
- добавление книги в корзину: `POST /cart/add/<book_id>/`;
- удаление книги из корзины: `POST /cart/remove/<book_id>/`;
- выход из аккаунта: `POST /accounts/logout/`.

Параметры каталога: `q`, `category` (ID категории), `price_min`, `price_max`; номер страницы — `page`. Поля бренда в текущей схеме БД нет.
