from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from config.database import REQUIRED_DB_ENV_VARS, get_database_config

FULL_ENV = {
    'DB_NAME': 'careflow_ai',
    'DB_USER': 'careflow_user',
    'DB_PASSWORD': 'dummy-password',
    'DB_HOST': 'localhost',
    'DB_PORT': '5432',
}


class DatabaseConfigTests(SimpleTestCase):
    """Unit tests for the PostgreSQL-only database configuration."""

    def test_builds_postgresql_config_from_env(self):
        config = get_database_config(FULL_ENV)
        self.assertEqual(config['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual(config['NAME'], 'careflow_ai')
        self.assertEqual(config['USER'], 'careflow_user')
        self.assertEqual(config['PASSWORD'], 'dummy-password')
        self.assertEqual(config['HOST'], 'localhost')
        self.assertEqual(config['PORT'], '5432')

    def test_every_connection_variable_is_required(self):
        self.assertEqual(
            REQUIRED_DB_ENV_VARS,
            ('DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST', 'DB_PORT'),
        )
        for name in REQUIRED_DB_ENV_VARS:
            env = {key: value for key, value in FULL_ENV.items() if key != name}
            with self.assertRaisesRegex(ImproperlyConfigured, name):
                get_database_config(env)

    def test_blank_variable_counts_as_missing(self):
        env = {**FULL_ENV, 'DB_HOST': ''}
        with self.assertRaisesRegex(ImproperlyConfigured, 'DB_HOST'):
            get_database_config(env)

    def test_empty_environment_lists_every_missing_variable(self):
        with self.assertRaises(ImproperlyConfigured) as ctx:
            get_database_config({})
        message = str(ctx.exception)
        for name in REQUIRED_DB_ENV_VARS:
            self.assertIn(name, message)

    def test_no_implicit_sqlite_fallback(self):
        # An unconfigured environment must fail loudly instead of silently
        # returning a SQLite (or any other) backend.
        with self.assertRaises(ImproperlyConfigured):
            get_database_config({})

    def test_legacy_sqlite_engine_selection_is_rejected(self):
        env = {**FULL_ENV, 'DB_ENGINE': 'sqlite'}
        with self.assertRaisesRegex(ImproperlyConfigured, 'PostgreSQL'):
            get_database_config(env)

    def test_legacy_postgres_engine_value_is_tolerated(self):
        for value in ('postgres', 'postgresql', 'Postgres'):
            env = {**FULL_ENV, 'DB_ENGINE': value}
            config = get_database_config(env)
            self.assertEqual(config['ENGINE'], 'django.db.backends.postgresql')
