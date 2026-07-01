from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from config.database import get_database_config

FAKE_BASE_DIR = Path('/tmp/careflow')

POSTGRES_ENV = {
    'DB_ENGINE': 'postgres',
    'DB_NAME': 'careflow_ai',
    'DB_USER': 'careflow_user',
    'DB_PASSWORD': 'dummy',
}


class DatabaseConfigTests(SimpleTestCase):
    """Unit tests for the environment-gated database selector."""

    def test_defaults_to_sqlite_when_db_engine_unset(self):
        config = get_database_config({}, FAKE_BASE_DIR)
        self.assertEqual(config['ENGINE'], 'django.db.backends.sqlite3')
        self.assertEqual(config['NAME'], FAKE_BASE_DIR / 'db.sqlite3')

    def test_empty_db_engine_falls_back_to_sqlite(self):
        config = get_database_config({'DB_ENGINE': ''}, FAKE_BASE_DIR)
        self.assertEqual(config['ENGINE'], 'django.db.backends.sqlite3')

    def test_sqlite_selected_explicitly(self):
        config = get_database_config({'DB_ENGINE': 'sqlite'}, FAKE_BASE_DIR)
        self.assertEqual(config['ENGINE'], 'django.db.backends.sqlite3')

    def test_postgres_selected_with_required_variables(self):
        config = get_database_config(POSTGRES_ENV, FAKE_BASE_DIR)
        self.assertEqual(config['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual(config['NAME'], 'careflow_ai')
        self.assertEqual(config['USER'], 'careflow_user')
        self.assertEqual(config['PASSWORD'], 'dummy')

    def test_postgres_host_and_port_default_when_absent(self):
        config = get_database_config(POSTGRES_ENV, FAKE_BASE_DIR)
        self.assertEqual(config['HOST'], 'localhost')
        self.assertEqual(config['PORT'], '5432')

    def test_postgres_uses_provided_host_and_port(self):
        env = {**POSTGRES_ENV, 'DB_HOST': 'db.internal', 'DB_PORT': '6543'}
        config = get_database_config(env, FAKE_BASE_DIR)
        self.assertEqual(config['HOST'], 'db.internal')
        self.assertEqual(config['PORT'], '6543')

    def test_db_engine_is_case_insensitive(self):
        env = {**POSTGRES_ENV, 'DB_ENGINE': 'Postgres'}
        config = get_database_config(env, FAKE_BASE_DIR)
        self.assertEqual(config['ENGINE'], 'django.db.backends.postgresql')

    def test_missing_postgres_variables_raise(self):
        env = {'DB_ENGINE': 'postgres', 'DB_NAME': 'careflow_ai'}
        with self.assertRaises(ImproperlyConfigured):
            get_database_config(env, FAKE_BASE_DIR)

    def test_unsupported_engine_raises(self):
        with self.assertRaises(ImproperlyConfigured):
            get_database_config({'DB_ENGINE': 'mysql'}, FAKE_BASE_DIR)
