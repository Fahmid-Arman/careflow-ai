"""Database configuration helpers.

The active database backend is selected at runtime through the ``DB_ENGINE``
environment variable, so the same settings module runs on SQLite locally and
on PostgreSQL in deployed environments.
"""
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

SQLITE = 'sqlite'
POSTGRES = 'postgres'
SUPPORTED_ENGINES = (SQLITE, POSTGRES)


def get_database_config(env, base_dir):
    """Build the ``DATABASES['default']`` mapping for the given environment.

    Args:
        env: Mapping of environment variables (typically ``os.environ``).
        base_dir: Project base directory, used to locate the SQLite file.

    Returns:
        A dict suitable for use as ``DATABASES['default']``.

    Raises:
        ImproperlyConfigured: If ``DB_ENGINE`` names an unsupported backend, or
            if required PostgreSQL variables are missing.
    """
    engine = (env.get('DB_ENGINE') or '').strip().lower() or SQLITE

    if engine == SQLITE:
        return {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': Path(base_dir) / 'db.sqlite3',
        }

    if engine == POSTGRES:
        required = ('DB_NAME', 'DB_USER', 'DB_PASSWORD')
        missing = [name for name in required if not env.get(name)]
        if missing:
            raise ImproperlyConfigured(
                'DB_ENGINE=postgres requires the following environment '
                'variable(s): {}.'.format(', '.join(missing))
            )
        return {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': env['DB_NAME'],
            'USER': env['DB_USER'],
            'PASSWORD': env['DB_PASSWORD'],
            'HOST': env.get('DB_HOST', 'localhost'),
            'PORT': env.get('DB_PORT', '5432'),
        }

    raise ImproperlyConfigured(
        "Unsupported DB_ENGINE '{}'. Supported values are {}.".format(
            engine, ' and '.join(SUPPORTED_ENGINES)
        )
    )
