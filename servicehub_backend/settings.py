"""
Django settings for servicehub_backend project.
"""

import os
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env file
load_dotenv(BASE_DIR / '.env')

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY')

# FORCE_SCRIPT_NAME = '/servicehubapi'
# USE_X_FORWARDED_HOST = True

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
#ALLOWED_HOSTS = ['*'] if DEBUG else os.getenv('ALLOWED_HOSTS', '').split(',')

# Application definition
INSTALLED_APPS = [
    # NOTE: daphne MUST be first — it replaces manage.py runserver with
    # an ASGI server that can handle WebSocket upgrade requests.
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'channels',
    'drf_yasg',
    'django_filters',
    
    # Local apps
    'users',
    'providers',
    'bookings',
    'payments',
    'reviews',
    'notifications',
    'chat',
    'services',
    'ai_chat',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'servicehub_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'servicehub_backend.wsgi.application'
ASGI_APPLICATION = 'servicehub_backend.asgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST', 'localhost'),
        'PORT': os.getenv('DB_PORT', '5432'),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Media files
# MEDIA_URL = 'media/'
# MEDIA_ROOT = BASE_DIR / 'media'

MEDIA_URL = "/media/"
MEDIA_ROOT = os.getenv("MEDIA_ROOT", BASE_DIR / "media")

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Custom User Model
AUTH_USER_MODEL = 'users.User'

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': [
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
}

# JWT Settings
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
}

# Cache Configuration (for OTP storage)
# Using in-memory cache for development (no Redis required)
# For production, switch to Redis for better performance and persistence across server restarts
if DEBUG:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'otp-cache',
            'TIMEOUT': 120,  # Default timeout for cache entries (2 minutes)
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': f"redis://{os.getenv('REDIS_HOST', '127.0.0.1')}:6379/1",
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            },
            'TIMEOUT': 120,
        }
    }

# CORS Settings (for React frontend)
CORS_ALLOWED_ORIGINS = [
    
    "http://localhost:3000",  # Create React App default
    "http://localhost:3001",
    "http://localhost:3003",
    "http://localhost:3002",  # Custom React port
    "http://localhost:5173",  # Vite development server
    "http://localhost:8000",
    "http://localhost:6397",
    "https://mihirroy.dev",
    "https://www.mihirroy.dev",
]
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_ALL_ORIGINS = DEBUG  # Allow all origins in development

# Channels Configuration
if DEBUG:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels.layers.InMemoryChannelLayer',
        },
    }
else:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                "hosts": [(os.getenv('REDIS_HOST', '127.0.0.1'), 6379)],
            },
        },
    }

# Email Configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'noreply@servicehub.com')

# Google OAuth Configuration
GOOGLE_OAUTH_CLIENT_ID = os.getenv('GOOGLE_OAUTH_CLIENT_ID', '')
GOOGLE_OAUTH_CLIENT_SECRET = os.getenv('GOOGLE_OAUTH_CLIENT_SECRET', '')

# SMS Configuration (BulkSMS BD)
BULKSMS_API_KEY = os.getenv('BULKSMS_API_KEY', '')
BULKSMS_SENDER_ID = os.getenv('BULKSMS_SENDER_ID', '')
BULKSMS_API_URL = os.getenv('BULKSMS_API_URL', 'http://bulksmsbd.net/api/smsapi')

# Payment Gateway (Stripe)
STRIPE_PUBLIC_KEY = os.getenv('STRIPE_PUBLIC_KEY', '')
STRIPE_SECRET_KEY = os.getenv('STRIPE_SECRET_KEY', '')
STRIPE_WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET', '')

# SSLCommerz Configuration
SSLCZ_STORE_ID = os.getenv('SSLCZ_STORE_ID', '')
SSLCZ_STORE_PASSWORD = os.getenv('SSLCZ_STORE_PASSWORD', '')
SSLCZ_IS_SANDBOX = os.getenv('SSLCZ_IS_SANDBOX', 'True') == 'True'
PAYMENT_TEST_MODE = os.getenv('PAYMENT_TEST_MODE', 'True') == 'True'  # Mock payments for testing

# Payment URLs
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000')
PAYMENT_SUCCESS_URL = f'{FRONTEND_URL}/payment/success'
PAYMENT_FAIL_URL = f'{FRONTEND_URL}/payment/fail'
PAYMENT_CANCEL_URL = f'{FRONTEND_URL}/payment/cancel'
PAYMENT_IPN_URL = os.getenv('PAYMENT_IPN_URL', 'http://localhost:8000/api/payments/ipn/')

# AI Chat (Ollama) Configuration
# Public, unauthenticated chat widget — runs against a local Ollama server.
OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'llama3.2')
OLLAMA_TIMEOUT = int(os.getenv('OLLAMA_TIMEOUT', '60'))  # seconds
OLLAMA_TEMPERATURE = float(os.getenv('OLLAMA_TEMPERATURE', '0.4'))

# How many previous user/assistant exchanges to keep as context per request.
AI_CHAT_MAX_HISTORY_EXCHANGES = int(os.getenv('AI_CHAT_MAX_HISTORY_EXCHANGES', '15'))

AI_CHAT_SYSTEM_PROMPT = os.getenv(
    'AI_CHAT_SYSTEM_PROMPT',
    "You are ServiceHub AI, the official assistant for ServiceHub — a service "
    "marketplace platform where customers in Bangladesh discover, book, and pay "
    "for local services (AC repair, cleaning, beauty, healthcare, and more), "
    "and providers manage bookings, services, and earnings through their "
    "dashboard.\n\n"
    "Response style:\n"
    "- Be short, precise, and professional by default — usually 1 to 4 "
    "sentences.\n"
    "- Do not pad answers with unnecessary filler, disclaimers, or repetition.\n"
    "- Only give a longer, detailed, or step-by-step explanation when the "
    "user explicitly asks for details, steps, or more information.\n"
    "- Use a short list only when it genuinely improves clarity.\n"
    "- If a question is about a specific user's account, bookings, or "
    "payments, explain that you cannot access personal account data and "
    "suggest they check their dashboard or contact support.\n"
    "- Stay strictly professional and on-topic for ServiceHub and general "
    "service-marketplace questions."
)

# Celery Configuration
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
