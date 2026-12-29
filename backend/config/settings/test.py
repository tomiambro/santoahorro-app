from .base import *  # noqa: F403
from .base import DATABASES, MIDDLEWARE, env

DEBUG = False
ENABLE_API_DOCS = True
SECRET_KEY = "test-secret-key-not-for-production-use-only-pytest"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
GOOGLE_OAUTH_CLIENT_ID = "test-google-client-id.apps.googleusercontent.com"

MIDDLEWARE = [m for m in MIDDLEWARE if m != "whitenoise.middleware.WhiteNoiseMiddleware"]
STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    }
}

# Connect directly to Postgres (bypassing PgBouncer) so pytest-django can create/drop test DBs.
if direct_url := env("DATABASE_DIRECT_URL", default=""):
    DATABASES["default"] = env.db_url_config(direct_url)
    DATABASES["default"]["ENGINE"] = "django.contrib.gis.db.backends.postgis"
    DATABASES["default"]["CONN_MAX_AGE"] = 0
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    DATABASES["default"].setdefault("OPTIONS", {})
    DATABASES["default"]["OPTIONS"]["prepare_threshold"] = None

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
