import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

TRUE_VALUES = {"1", "on", "true", "yes"}
# Так помечены секреты в образцах config/.env.example и config/.env.production.example
PLACEHOLDER_SECRET = "REPLACE-THIS"


def read_required_variable(name: str) -> str:
    value = os.environ.get(name, "").strip()

    if not value:
        raise ImproperlyConfigured(f"Не задана переменная окружения {name}")

    return value


def read_optional_variable(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()

    if not value:
        return default

    return value


def read_flag(name: str, default: bool) -> bool:
    value = os.environ.get(name, "").strip().lower()

    if not value:
        return default

    return value in TRUE_VALUES


def read_integer(name: str, default: int, minimum: int) -> int:
    value = os.environ.get(name, "").strip()

    if not value:
        return default

    try:
        number = int(value)
    except ValueError as error:
        raise ImproperlyConfigured(f"Переменная окружения {name} должна быть целым числом") from error

    if number < minimum:
        raise ImproperlyConfigured(f"Переменная окружения {name} должна быть не меньше {minimum}")

    return number


def read_list(name: str, default: str) -> list[str]:
    raw_value = read_optional_variable(name, default)
    items = [item.strip() for item in raw_value.split(",")]

    return [item for item in items if item]


BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = read_required_variable("DJANGO_SECRET_KEY")
DEBUG = read_flag("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = read_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = read_list("DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost:5173")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "ninja",
    # Корневой пакет подключён как приложение ради команды run_scheduler: она вызывает сервисы нескольких приложений
    "finance_planner",
    "users",
    "currencies",
    "ledger",
    "planning",
    "recurring",
]

AUTH_USER_MODEL = "users.User"
SESSION_ENGINE = "finance_planner.sessions"

# Кука сессии недоступна скриптам и не уходит с запросами POST с чужих сайтов. Кука токена CSRF читается интерфейсом,
# поэтому HttpOnly у неё нет, а защищает её та же политика SameSite
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Браузер приходит к Django через один прокси: Vite в окружении разработки и Caddy в production. Ограничитель попыток берёт
# адрес клиента из последнего значения X-Forwarded-For, которое дописал этот прокси, а значения от клиента пропускает.
# Порт 8000 окружения разработки открыт только на 127.0.0.1: запрос мимо прокси может подставить свой адрес лишь с этой
# же машины. В production порт API наружу не открыт
NINJA_NUM_PROXIES = 1

# Вне режима отладки куки уходят только по HTTPS, а браузер запоминает, что сайт открывается только по HTTPS.
# Адрес http://localhost браузеры считают безопасным, поэтому вход работает и в локальном production-профиле
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = read_integer("DJANGO_SECURE_HSTS_SECONDS", default=31536000, minimum=0)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_SSL_REDIRECT = read_flag("DJANGO_SECURE_SSL_REDIRECT", default=True)
    # HTTPS принимает обратный прокси и сообщает об этом заголовком. Caddy ставит заголовок сам и значение клиента не передаёт.
    # Проверка здоровья контейнера идёт по HTTP внутри сети
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_REDIRECT_EXEMPT = [r"^api/health$"]
    # Счётчики ограничителя попыток должны быть общими для всех воркеров Gunicorn, иначе каждый считал бы свою квоту.
    # Кэш лежит в таблице базы, её создаёт createcachetable в serve.sh. В разработке один процесс runserver, и хватает памяти
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "planner_cache",
        },
    }

# Предзагрузка HSTS требует заявки на свой домен в список браузеров, а у учебного проекта домена нет
SILENCED_SYSTEM_CHECKS = ["security.W021"]

MIDDLEWARE = [
    # Номер запроса выдаётся раньше всех: его получают и ответы, которые остальные промежуточные слои отдают сами
    "finance_planner.middleware.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "finance_planner.urls"
WSGI_APPLICATION = "finance_planner.wsgi.application"
ASGI_APPLICATION = "finance_planner.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": read_required_variable("POSTGRES_DB"),
        "USER": read_required_variable("POSTGRES_USER"),
        "PASSWORD": read_required_variable("POSTGRES_PASSWORD"),
        "HOST": read_optional_variable("POSTGRES_HOST", "db"),
        "PORT": read_optional_variable("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "connect_timeout": 3,
        },
    },
}

# Вне режима отладки заглушки вместо секретов недопустимы: с ними API запустился бы и выглядел рабочим
if not DEBUG and PLACEHOLDER_SECRET in {SECRET_KEY, DATABASES["default"]["PASSWORD"]}:
    raise ImproperlyConfigured(f"Замените {PLACEHOLDER_SECRET} в DJANGO_SECRET_KEY и POSTGRES_PASSWORD своими секретами")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = read_optional_variable("DJANGO_TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
# Сюда collectstatic собирает стили и скрипты админки для production-профиля, а отдаёт их Caddy из общего тома
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Трассировки необработанных ошибок и записи django.security о подозрительных запросах должны попасть в журнал
# контейнера и при DJANGO_DEBUG=false, а консольный журнал Django в этом режиме молчит
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "request_id": {
            "()": "finance_planner.middleware.RequestIdFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "request_id",
        },
    },
    "loggers": {
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "finance_planner": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "recurring": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
