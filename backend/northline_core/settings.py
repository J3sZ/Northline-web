"""
Django settings for northline_core project.
Configurado para MVP local con SQLite y despliegue futuro detrás de Nginx + Cloudflare Tunnels.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, val = line.split('=', 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, val)


_load_env_file(BASE_DIR / '.env')


def _env_list(name: str, default: str) -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(',') if item.strip()]


SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-northline-mvp-dev-key-change-in-production',
)

DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in {'1', 'true', 'yes', 'on'}

ALLOWED_HOSTS = _env_list(
    'DJANGO_ALLOWED_HOSTS',
    'localhost,127.0.0.1,backend,web,northlineautoparts.com,www.northlineautoparts.com,api.northlineautoparts.com',
)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Terceros
    'corsheaders',
    'rest_framework',
    'rest_framework.authtoken',
    'drf_spectacular',
    # Apps Northline
    'accounts',
    'inventory',
    'accounting',
    'sales',
    'storefront',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'northline_core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'northline_core.wsgi.application'

POSTGRES_HOST = os.environ.get('POSTGRES_HOST', '').strip()
POSTGRES_DB = os.environ.get('POSTGRES_DB', '').strip()

if POSTGRES_HOST and POSTGRES_DB:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': POSTGRES_DB,
            'USER': os.environ.get('POSTGRES_USER', 'northline'),
            'PASSWORD': os.environ.get('POSTGRES_PASSWORD', ''),
            'HOST': POSTGRES_HOST,
            'PORT': os.environ.get('POSTGRES_PORT', '5432'),
            'CONN_MAX_AGE': int(os.environ.get('POSTGRES_CONN_MAX_AGE', '60')),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 6},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'es-ve'
TIME_ZONE = 'America/Caracas'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

FRONTEND_DIST_DIR = BASE_DIR.parent / 'frontend' / 'dist'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOWED_ORIGINS = _env_list(
    'DJANGO_CORS_ALLOWED_ORIGINS',
    'http://localhost:5173,http://127.0.0.1:5173,https://northlineautoparts.com,https://www.northlineautoparts.com',
)
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = _env_list(
    'DJANGO_CSRF_TRUSTED_ORIGINS',
    'http://localhost:5173,http://127.0.0.1:5173,https://northlineautoparts.com,https://www.northlineautoparts.com',
)

# Seguridad detrás de Cloudflare Tunnel (proxy TLS)
_default_secure_cookies = 'False' if DEBUG else 'True'
_secure_cookies = (
    os.environ.get('DJANGO_SECURE_COOKIES', _default_secure_cookies).lower()
    in {'1', 'true', 'yes', 'on'}
)
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = _secure_cookies
CSRF_COOKIE_SECURE = _secure_cookies

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': (
        [
            'rest_framework.renderers.JSONRenderer',
            'rest_framework.renderers.BrowsableAPIRenderer',
        ]
        if DEBUG
        else ['rest_framework.renderers.JSONRenderer']
    ),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'Northline Auto Parts API',
    'DESCRIPTION': 'Backend ERP y Tienda Online para Northline Auto Parts Venezuela.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'SERVE_PERMISSIONS': ['accounts.permissions.IsManagementUser'],
}

NORTHLINE_WHATSAPP_NUMBER = os.environ.get('NORTHLINE_WHATSAPP_NUMBER', '584248113203')
NORTHLINE_DEFAULT_EXCHANGE_RATE = os.environ.get('NORTHLINE_DEFAULT_EXCHANGE_RATE', '55.00')

# Configuración de Correo (SMTP en producción o consola en desarrollo local)
EMAIL_HOST = os.environ.get('DJANGO_EMAIL_HOST', '')
EMAIL_PORT = int(os.environ.get('DJANGO_EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.environ.get('DJANGO_EMAIL_USE_TLS', 'True').lower() in {'1', 'true', 'yes', 'on'}
EMAIL_USE_SSL = os.environ.get('DJANGO_EMAIL_USE_SSL', 'False').lower() in {'1', 'true', 'yes', 'on'}
EMAIL_HOST_USER = os.environ.get('DJANGO_EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('DJANGO_EMAIL_HOST_PASSWORD', '')
EMAIL_BACKEND = os.environ.get(
    'DJANGO_EMAIL_BACKEND',
    'django.core.mail.backends.smtp.EmailBackend'
    if EMAIL_HOST
    else 'django.core.mail.backends.console.EmailBackend',
)
DEFAULT_FROM_EMAIL = os.environ.get(
    'DJANGO_DEFAULT_FROM_EMAIL',
    'Northline Auto Parts <ventas@northlineautoparts.com>',
)
NORTHLINE_NOTIFY_EMAILS = _env_list('NORTHLINE_NOTIFY_EMAILS', '')

# Configuración del Bot de WhatsApp para notificaciones automáticas de ventas
# Proveedores soportados: CONSOLE | META_CLOUD | EVOLUTION | WEBHOOK
NORTHLINE_WHATSAPP_PROVIDER = os.environ.get('NORTHLINE_WHATSAPP_PROVIDER', 'CONSOLE').upper()
NORTHLINE_NOTIFY_WHATSAPP_NUMBERS = _env_list('NORTHLINE_NOTIFY_WHATSAPP_NUMBERS', '584248113203')
NORTHLINE_NOTIFY_CUSTOMER_WHATSAPP = (
    os.environ.get('NORTHLINE_NOTIFY_CUSTOMER_WHATSAPP', 'False').lower() in {'1', 'true', 'yes', 'on'}
)
NORTHLINE_NOTIFY_PARTNER_ON_SALE = (
    os.environ.get('NORTHLINE_NOTIFY_PARTNER_ON_SALE', 'True').lower() in {'1', 'true', 'yes', 'on'}
)

# Meta WhatsApp Cloud API
WHATSAPP_CLOUD_PHONE_NUMBER_ID = os.environ.get('WHATSAPP_CLOUD_PHONE_NUMBER_ID', '')
WHATSAPP_CLOUD_ACCESS_TOKEN = os.environ.get('WHATSAPP_CLOUD_ACCESS_TOKEN', '')
WHATSAPP_CLOUD_API_VERSION = os.environ.get('WHATSAPP_CLOUD_API_VERSION', 'v21.0')
WHATSAPP_CLOUD_TEMPLATE_NAME = os.environ.get('WHATSAPP_CLOUD_TEMPLATE_NAME', '')

# Bot auto-hospedado Evolution API (Homelab / Docker)
WHATSAPP_EVOLUTION_BASE_URL = os.environ.get('WHATSAPP_EVOLUTION_BASE_URL', '')
WHATSAPP_EVOLUTION_INSTANCE = os.environ.get('WHATSAPP_EVOLUTION_INSTANCE', 'northline')
WHATSAPP_EVOLUTION_API_KEY = os.environ.get('WHATSAPP_EVOLUTION_API_KEY', '')

# Webhook genérico (WAHA, Baileys, n8n, bot propio) y token de verificación entrante
WHATSAPP_WEBHOOK_URL = os.environ.get('WHATSAPP_WEBHOOK_URL', '')
WHATSAPP_WEBHOOK_SECRET = os.environ.get('WHATSAPP_WEBHOOK_SECRET', '')
WHATSAPP_BOT_VERIFY_TOKEN = os.environ.get('WHATSAPP_BOT_VERIFY_TOKEN', '')
