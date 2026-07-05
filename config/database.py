"""Database configuration helpers.

CareFlow AI runs on PostgreSQL only. Connection settings come from required
environment variables, and missing values fail fast with a clear error rather
than silently falling back to another backend.
"""
from django.core.exceptions import ImproperlyConfigured

REQUIRED_DB_ENV_VARS = ('DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST', 'DB_PORT')

# Values of the legacy DB_ENGINE variable that are still tolerated. The
# variable is no longer needed; anything else (e.g. "sqlite") is rejected so a
# stale .env produces an actionable error instead of a surprise backend.
_ACCEPTED_ENGINE_VALUES = ('', 'postgres', 'postgresql')


def get_database_config(env):
    """Build the PostgreSQL ``DATABASES['default']`` mapping.

    Args:
        env: Mapping of environment variables (typically ``os.environ``).

    Returns:
        A dict suitable for use as ``DATABASES['default']``.

    Raises:
        ImproperlyConfigured: If any required PostgreSQL variable is missing,
            or if a legacy ``DB_ENGINE`` value selects an unsupported backend.
    """
    engine = (env.get('DB_ENGINE') or '').strip().lower()
    if engine not in _ACCEPTED_ENGINE_VALUES:
        raise ImproperlyConfigured(
            "Unsupported DB_ENGINE '{}': CareFlow AI requires PostgreSQL. "
            'Remove DB_ENGINE from your environment and set the DB_* '
            'variables instead (see .env.example).'.format(engine)
        )

    missing = [name for name in REQUIRED_DB_ENV_VARS if not env.get(name)]
    if missing:
        raise ImproperlyConfigured(
            'PostgreSQL configuration is incomplete; missing environment '
            'variable(s): {}. Copy .env.example to .env and adjust the '
            'values for your setup.'.format(', '.join(missing))
        )

    return {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env['DB_NAME'],
        'USER': env['DB_USER'],
        'PASSWORD': env['DB_PASSWORD'],
        'HOST': env['DB_HOST'],
        'PORT': env['DB_PORT'],
    }
