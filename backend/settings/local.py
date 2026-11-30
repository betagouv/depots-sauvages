import environ

from backend.sentry.config import init_sentry
from backend.settings.base import *  # noqa

env = environ.Env()
environ.Env.read_env(PROJECT_ROOT / ".env")

DJANGO_SETTINGS_MODULE = "backend.settings.local"

ENV_NAME = "dev"

SECRET_KEY = env.str("SECRET_KEY", default="ignore-this-BLKAeaEaZ3KS2RDYPHAcciBBSyRGDR8=")

INSTALLED_APPS = ["whitenoise.runserver_nostatic"] + INSTALLED_APPS

DEBUG = True

SENTRY_DEBUG = env.bool("SENTRY_DEBUG", default=DEBUG)
init_sentry(env, env_name=ENV_NAME, is_debug=SENTRY_DEBUG)


LOGGING["loggers"]["root"]["level"] = "DEBUG"

# Database
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": PROJECT_ROOT / "db.sqlite3",
    },
    "stats_db": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": PROJECT_ROOT / "db_stats.sqlite3",
    },
}

DATABASE_ROUTERS = ["trackman.db_routers.TrackingDatabaseRouter"]

# Security settings for development
ALLOWED_HOSTS = ["*"]
SECURE_BROWSER_XSS_FILTER = False
SECURE_CONTENT_TYPE_NOSNIFF = False

# Content Security Policy (django-csp 4.0+)
CONTENT_SECURITY_POLICY_REPORT_ONLY = {
    "DIRECTIVES": {
        "default-src": ["'self'"],
    }
}

# CORS/CSRF Settings
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=["http://localhost:5173"])

# Cookie Settings
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # Needed to access the token in JavaScript
SESSION_COOKIE_SAMESITE = "Lax"

# Email Configuration
EMAIL_BACKEND = env("EMAIL_BACKEND", default="anymail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@example.com")
SERVER_EMAIL = env("SERVER_EMAIL", default=DEFAULT_FROM_EMAIL)

# Anymail Brevo settings
ANYMAIL = {
    "BREVO_API_KEY": env("BREVO_API_KEY", default=""),
    "BREVO_SENDER_DOMAIN": env("BREVO_SENDER_DOMAIN", default=""),
}

# Rate limiting
THROTTLE_SAFE_RATE = env("THROTTLE_SAFE_RATE", default="600/m")
THROTTLE_UNSAFE_RATE = env("THROTTLE_UNSAFE_RATE", default="100/m")
THROTTLE_CHATBOT_RATE = env("THROTTLE_CHATBOT_RATE", default="60/m")
THROTTLE_CHATBOT_DAILY_RATE = env("THROTTLE_CHATBOT_DAILY_RATE", default="500/d")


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
    OIDC_RP_CLIENT_ID = env("OIDC_RP_CLIENT_ID", default="")
    OIDC_RP_CLIENT_SECRET = env("OIDC_RP_CLIENT_SECRET", default="")
    OIDC_OP_AUTHORIZATION_ENDPOINT = env("OIDC_OP_AUTHORIZATION_ENDPOINT", default="")
    OIDC_OP_TOKEN_ENDPOINT = env("OIDC_OP_TOKEN_ENDPOINT", default="")
    OIDC_OP_USER_ENDPOINT = env("OIDC_OP_USER_ENDPOINT", default="")
    OIDC_OP_JWKS_ENDPOINT = env("OIDC_OP_JWKS_ENDPOINT", default="")
    OIDC_OP_LOGOUT_ENDPOINT = env("OIDC_OP_LOGOUT_ENDPOINT", default="")
    OIDC_RP_SIGN_ALGO = "RS256"
    OIDC_RP_SCOPES = "openid email given_name usual_name roles siret organization_label"
    PROCONNECT_ACCESS_RESTRICTIONS_ENABLED = env.bool(
        "PROCONNECT_ACCESS_RESTRICTIONS_ENABLED", default=True
    )


# Auth Configuration
LOGIN_REQUIRED = env.bool(
    "LOGIN_REQUIRED", default=env.bool("VITE_LOGIN_REQUIRED", default=False)
)

# Admin configuration
ENABLE_ADMIN = env.bool("ENABLE_ADMIN", default=True)
ADMIN_URL_NAME = env.str("ADMIN_URL_NAME", default="admin")

if not LOGIN_REQUIRED:
    REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] = [
        "rest_framework.permissions.AllowAny",
    ]

# Bypass Auth Configuration for local testing
BYPASS_AUTH_ENABLED = env.bool("BYPASS_AUTH_ENABLED", default=False)

if BYPASS_AUTH_ENABLED:
    AUTHENTICATION_BACKENDS.insert(0, "backend.bypass_auth.auth.BypassAuthBackend")

# Maximum request body size for uploads (Base64 photos batching)
DATA_UPLOAD_MAX_MEMORY_SIZE = env.int("DATA_UPLOAD_MAX_MEMORY_SIZE", default=26214400)  # 25 MB

# Chatbot AI Configuration
CHATBOT_ENABLED = env.bool("CHATBOT_ENABLED", default=True)
CHATBOT_STAFF_ONLY = env.bool("CHATBOT_STAFF_ONLY", default=False)
# Le mode debug des agents IA est configurable en local (désactivé par défaut en base.py, forcé à False en prod)
AI_DEBUG = env.bool("AI_DEBUG", default=False)
