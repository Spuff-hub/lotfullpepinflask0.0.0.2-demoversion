"""
Конфигурация приложения LotfullPep.

Development / Testing / Production: секреты в Production только из переменных окружения.
"""
import os
from datetime import timedelta


class Config:
    """Базовые настройки (общие для всех сред)."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-change-me-in-production"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    _project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    LOTFULLPEP_INSTANCE = os.environ.get("LOTFULLPEP_INSTANCE") or os.path.join(_project_root, "instance")


    # Шифрование сниппетов проверок (Fernet); в Production обязателен ENCRYPTION_KEY.
    ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY")

    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = False  # переопределяется в Production
    REMEMBER_COOKIE_SAMESITE = "Lax"

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)

    MAX_CONTENT_LENGTH = 3 * 1024 * 1024  # загрузки + формы

    # PEP8: лимит символов во вводе
    PEP_CHECK_MAX_CHARS = 10000

    # Аватар
    AVATAR_MAX_BYTES = 2 * 1024 * 1024
    AVATAR_SIZE = (150, 150)

    # Блокировка входа после неудачных попыток
    LOGIN_MAX_FAILURES = 5
    LOGIN_LOCKOUT_MINUTES = 15

    # Песочница для pycodestyle (внутри instance)
    SANDBOX_SUBDIR = "pep_sandbox"

    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_ENABLED = True


class DevelopmentConfig(Config):
    """Локальная разработка (HTTP допустим)."""

    DEBUG = True
    TESTING = False
    FORCE_HTTPS = False
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(Config.LOTFULLPEP_INSTANCE, "lotfullpep.db"),
    )

    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False


class TestingConfig(Config):
    """Pytest: in-memory SQLite, слабые секреты допустимы."""

    TESTING = True
    DEBUG = True
    WTF_CSRF_ENABLED = True
    SECRET_KEY = "1234"
    ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY")  # conftest задаёт Fernet key
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    LOTFULLPEP_INSTANCE = os.environ.get("LOTFULLPEP_TEST_INSTANCE") or os.path.join(Config._project_root, "instance", "test_run")
    RATELIMIT_ENABLED = False
    FORCE_HTTPS = False
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False


class ProductionConfig(Config):
    """Production: только переменные окружения для секретов и HTTPS."""

    DEBUG = False
    TESTING = False

    SECRET_KEY = os.environ.get("SECRET_KEY", "")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "")
    ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY", "")

    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True

    # Talisman / reverse proxy
    PREFERRED_URL_SCHEME = "https"
    FORCE_HTTPS = True


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
