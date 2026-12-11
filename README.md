# Книжный магазин

Учебный интернет-магазин книг на Django. Проект использует Django Templates, Bootstrap 5, SQLite и стандартную систему аутентификации Django.

## Локальный запуск через uv

```bash
uv sync
uv run python manage.py check
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Открыть `http://127.0.0.1:8000/`. Панель администратора находится по адресу `http://127.0.0.1:8000/admin/`.

