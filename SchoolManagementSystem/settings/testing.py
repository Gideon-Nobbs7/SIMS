from .base import *

load_dotenv(os.path.join(BASE_DIR, ".env.examle"))

ENVIRONMENT = "testing"
DEBUG = True
RBAC_ENABLED = False


SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
USE_X_FORWARDED_HOST = False
SECURE_HSTS_SECONDS = 0


APPEND_SLASH=False


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": getenv("DB_NAME"),
        "USER": getenv("DB_USER"),
        "PASSWORD": getenv("DB_PASSWORD"),
        "HOST": getenv("DB_HOST"),
        "PORT": getenv("DB_PORT"),
    }
}

# Redis for testing
CELERY_BROKER_URL = f'redis://:{getenv("REDIS_PASSWORD")}@127.0.0.1:6379/3'
CELERY_RESULT_BACKEND = f'redis://:{getenv("REDIS_PASSWORD")}@127.0.0.1:6379/3'

CHANNEL_LAYERS["default"]["CONFIG"]["hosts"] = [
    f'redis://:{getenv("REDIS_PASSWORD")}@127.0.0.1:6380/1'
]

CACHES["default"]["LOCATION"] = "redis://127.0.0.1:6379/1"
