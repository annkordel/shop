from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _unicode_casefold(value):
    # Python casefold handles Cyrillic and other Unicode characters correctly.
    if value is None:
        return None
    return value.casefold()


def _register_sqlite_casefold(sender, connection, **kwargs):
    # SQLite's default LIKE/LOWER behavior is not fully Unicode-aware.
    if connection.vendor == 'sqlite' and connection.connection is not None:
        connection.connection.create_function(
            'UNICODE_CASEFOLD', 1, _unicode_casefold, deterministic=True
        )


class CatalogConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'catalog'
    verbose_name = 'Каталог'

    def ready(self):
        # Register the function for every new SQLite connection, including test DBs.
        connection_created.connect(
            _register_sqlite_casefold,
            dispatch_uid='catalog.register_sqlite_unicode_casefold',
        )
