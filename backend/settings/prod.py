import environ

from backend.sentry.config import init_sentry
from backend.settings.base import *  # noqa

env = environ.Env()

ENV_NAME = env("ENV_NAME")

SECRET_KEY = env("SECRET_KEY")


DEBUG = env.bool("DEBUG", default=False)
SENTRY_DEBUG = env.bool("SENTRY_DEBUG", default=False)
SENTRY_ORIGIN = init_sentry(env, env_name=ENV_NAME, is_debug=SENTRY_DEBUG)


LOGGING_LEVEL = env("LOGGING_LEVEL", default="INFO")

LOGGING["loggers"]["backend.constatations"] = {
    "handlers": ["console"],
    "level": LOGGING_LEVEL,
    "propagate": True,
}

STATS_DATABASE_URL = env.str("STATS_DATABASE_URL", default=None)
STATS_ENABLED = env.bool("STATS_ENABLED", default=bool(STATS_DATABASE_URL))
TRACKMAN_ENABLED = STATS_ENABLED

DATABASES = {
    "default": env.db("DATABASE_URL", default=f"file:///{PROJECT_ROOT / 'db.sqlite3'}"),
}

if STATS_ENABLED and STATS_DATABASE_URL:
    DATABASES["stats_db"] = env.db("STATS_DATABASE_URL")
    DATABASE_ROUTERS = ["trackman.db_routers.TrackingDatabaseRouter"]
else:
    DATABASE_ROUTERS = []

# Public site URL (canonical, Open Graph, sitemap.xml).
SITE_BASE_URL = env.str("SITE_BASE_URL", default=SITE_BASE_URL)  # noqa: F405

# Security settings for production
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
SECURE_BROWSER_XSS_FILTER = env.bool("SECURE_BROWSER_XSS_FILTER", default=True)
SECURE_CONTENT_TYPE_NOSNIFF = env.bool("SECURE_CONTENT_TYPE_NOSNIFF", default=True)

# External services domains used in CSP
STATS_BETA_GOUV = "https://stats.beta.gouv.fr"
TALLY_SO = "https://tally.so"
CRISP_CLIENT = "https://client.crisp.chat"
CRISP_IMAGE = "https://image.crisp.chat"
CRISP_WSS = "wss://client.relay.crisp.chat"
GRIST = "https://grist.numerique.gouv.fr"
METABASE_STATS = "https://stopdepotsauvage-stats.osc-secnum-fr1.scalingo.io"
TUBE_NUMERIQUE = "https://tube.numerique.gouv.fr"
ICONIFY = "https://api.iconify.design"
API_ADRESSE_DATA_GOUV = "https://api-adresse.data.gouv.fr"

# API Entreprises
RECHERCHE_ENTREPRISES_API_URL = env(
    "RECHERCHE_ENTREPRISES_API_URL", default="https://recherche-entreprises.api.gouv.fr"
)

# Content Security Policy (django-csp 4.0+)
CONTENT_SECURITY_POLICY = {
    "DIRECTIVES": {
        "default-src": env.list("CSP_DEFAULT_SRC", default=["'self'"]),
        "script-src": env.list(
            "CSP_SCRIPT_SRC",
            default=[
                "'self'",
                STATS_BETA_GOUV,
                TALLY_SO,
                CRISP_CLIENT,
            ],
        ),
        "style-src": env.list("CSP_STYLE_SRC", default=["'self'", "'unsafe-inline'", CRISP_CLIENT]),
        "img-src": env.list(
            "CSP_IMG_SRC",
            default=[
                "'self'",
                "data:",
                "blob:",  # allows blob URLs for image previews
                STATS_BETA_GOUV,
                TALLY_SO,
                CRISP_CLIENT,
                CRISP_IMAGE,
            ],
        ),
        "font-src": env.list("CSP_FONT_SRC", default=["'self'", "data:", CRISP_CLIENT]),
        "frame-src": env.list(
            "CSP_FRAME_SRC",
            default=["'self'", TALLY_SO, GRIST, METABASE_STATS, TUBE_NUMERIQUE],
        ),
        "media-src": env.list("CSP_MEDIA_SRC", default=["'self'", CRISP_CLIENT]),
        "connect-src": env.list(
            "CSP_CONNECT_SRC",
            default=[
                "'self'",
                STATS_BETA_GOUV,
                CRISP_CLIENT,
                CRISP_WSS,
                ICONIFY,
                API_ADRESSE_DATA_GOUV,
                RECHERCHE_ENTREPRISES_API_URL,
            ]
            + ([SENTRY_ORIGIN] if SENTRY_ORIGIN else []),
        ),
    }
}


# CORS/CSRF Settings
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# Cookie Settings
CSRF_COOKIE_NAME = "__Host-csrftoken"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # Needed to access the token in JavaScript
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True

# Django Tasks Settings
TASKS["default"]["BACKEND"] = "django_tasks_db.DatabaseBackend"

# Email Configuration
EMAIL_BACKEND = env("EMAIL_BACKEND", default="anymail.backends.brevo.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL")
SERVER_EMAIL = env("SERVER_EMAIL", default=DEFAULT_FROM_EMAIL)
ADMIN_EMAIL = env("ADMIN_EMAIL", default=DEFAULT_FROM_EMAIL)


# Anymail settings for production
ANYMAIL = {
    "TEST_MODE": False,
    "BREVO_API_KEY": env("BREVO_API_KEY"),
    "BREVO_SENDER_DOMAIN": env("BREVO_SENDER_DOMAIN"),
}

# Rate limiting
THROTTLE_SAFE_RATE = env("THROTTLE_SAFE_RATE", default="400/m")
THROTTLE_UNSAFE_RATE = env("THROTTLE_UNSAFE_RATE", default="100/m")
THROTTLE_CHATBOT_RATE = env("THROTTLE_CHATBOT_RATE", default="10/m")
THROTTLE_CHATBOT_DAILY_RATE = env("THROTTLE_CHATBOT_DAILY_RATE", default="50/d")
THROTTLE_LAPOSTE_RATE = env("THROTTLE_LAPOSTE_RATE", default="15/m")


# Reverse proxy settings
USE_X_FORWARDED_HOST = True
USE_X_FORWARDED_PORT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# If Redis is available, use it, notably for shared throttling state.
redis_url = env("REDIS_URL", default=None)
if redis_url:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": redis_url,
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
            },
        }
    }

# ProConnect / OIDC Settings
PROCONNECT_ENABLED = env.bool(
    "PROCONNECT_ENABLED", default=env.bool("VITE_PROCONNECT_ENABLED", default=False)
)

if PROCONNECT_ENABLED:
    INSTALLED_APPS += ["mozilla_django_oidc"]
    AUTHENTICATION_BACKENDS = [
        "backend.proconnect.auth.ProConnectOIDCBackend",
        "django.contrib.auth.backends.ModelBackend",
    ]
    OIDC_RP_CLIENT_ID = env("OIDC_RP_CLIENT_ID")
    OIDC_RP_CLIENT_SECRET = env("OIDC_RP_CLIENT_SECRET")
    OIDC_OP_AUTHORIZATION_ENDPOINT = env("OIDC_OP_AUTHORIZATION_ENDPOINT")
    OIDC_OP_TOKEN_ENDPOINT = env("OIDC_OP_TOKEN_ENDPOINT")
    OIDC_OP_USER_ENDPOINT = env("OIDC_OP_USER_ENDPOINT")
    OIDC_OP_JWKS_ENDPOINT = env("OIDC_OP_JWKS_ENDPOINT")
    OIDC_OP_LOGOUT_ENDPOINT = env("OIDC_OP_LOGOUT_ENDPOINT", default="")
    OIDC_RP_SIGN_ALGO = "RS256"
    OIDC_RP_SCOPES = "openid email given_name usual_name roles siret organization_label"
    PROCONNECT_ACCESS_RESTRICTIONS_ENABLED = env.bool(
        "PROCONNECT_ACCESS_RESTRICTIONS_ENABLED", default=True
    )


# Auth Configuration
LOGIN_REQUIRED = env.bool("LOGIN_REQUIRED", default=env.bool("VITE_LOGIN_REQUIRED", default=True))

# Admin configuration
ENABLE_ADMIN = env.bool("ENABLE_ADMIN", default=True)
ADMIN_URL_NAME = env.str("ADMIN_URL_NAME", default="admin")

if not LOGIN_REQUIRED:
    REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] = [
        "rest_framework.permissions.AllowAny",
    ]

# Bypass Auth in Demo Mode - strictly forbidden in production
BYPASS_AUTH_ENABLED = env.bool("BYPASS_AUTH_ENABLED", default=False)
if "prod" in ENV_NAME:
    BYPASS_AUTH_ENABLED = False

if BYPASS_AUTH_ENABLED:
    AUTHENTICATION_BACKENDS.insert(0, "backend.bypass_auth.auth.BypassAuthBackend")

# Maximum request body size for uploads (Base64 photos batching)
DATA_UPLOAD_MAX_MEMORY_SIZE = env.int("DATA_UPLOAD_MAX_MEMORY_SIZE", default=26214400)  # 25 MB

# Clever Cloud Cellar (S3 compatible) Storage
CELLAR_HOST = env("CELLAR_HOST", default=env("CELLAR_ADDON_HOST", default=None))
CELLAR_KEY_ID = env("CELLAR_KEY_ID", default=env("CELLAR_ADDON_KEY_ID", default=None))
CELLAR_KEY_SECRET = env("CELLAR_KEY_SECRET", default=env("CELLAR_ADDON_KEY_SECRET", default=None))
CELLAR_MEDIA_BUCKET_NAME = env("CELLAR_MEDIA_BUCKET_NAME", default=None)

if CELLAR_HOST and CELLAR_KEY_ID and CELLAR_KEY_SECRET and CELLAR_MEDIA_BUCKET_NAME:
    from botocore.config import Config

    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
        "OPTIONS": {
            "access_key": CELLAR_KEY_ID,
            "secret_key": CELLAR_KEY_SECRET,
            "bucket_name": CELLAR_MEDIA_BUCKET_NAME,
            "endpoint_url": f"https://{CELLAR_HOST}",
            "default_acl": "public-read",
            "querystring_auth": False,
            "signature_version": "s3v4",
            "client_config": Config(
                signature_version="s3v4",
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        },
    }

    # Add Cellar origins to CSP if they are default lists
    cellar_origins = [f"https://{CELLAR_HOST}", f"https://{CELLAR_MEDIA_BUCKET_NAME}.{CELLAR_HOST}"]
    if "CSP_IMG_SRC" not in env:
        CONTENT_SECURITY_POLICY["DIRECTIVES"]["img-src"].extend(cellar_origins)
    if "CSP_MEDIA_SRC" not in env:
        CONTENT_SECURITY_POLICY["DIRECTIVES"]["media-src"].extend(cellar_origins)

# Chatbot AI Configuration
CHATBOT_ENABLED = env.bool("CHATBOT_ENABLED", default=False)
CHATBOT_STAFF_ONLY = env.bool("CHATBOT_STAFF_ONLY", default=False)

# API La Poste Suivi v2
LAPOSTE_API_KEY = env("LAPOSTE_API_KEY", default="")
