import os
from datetime import timedelta
from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, True),
    DATABASE_URL=(str, f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
    REDIS_URL=(str, "redis://127.0.0.1:6379/0"),
    OLLAMA_BASE_URL=(str, "http://127.0.0.1:11434"),
    OLLAMA_MODEL=(str, "qwen3:8b"),
)
# Take environment variables from .env file if it exists
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

# Required: startup fails if it is missing. See .env.example.
SECRET_KEY = env('SECRET_KEY')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['*'])

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'drf_spectacular',
    
    # Local Apps
    'apps.accounts',
    'apps.skills',
    'apps.resumes',
    'apps.jobs',
    'apps.matching',
    'apps.interviews',
    'apps.career',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': env.db('DATABASE_URL')
}

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'

# Uploaded resumes are private: MEDIA_ROOT must never be served directly.
MEDIA_URL = 'media/'
MEDIA_ROOT = env('MEDIA_ROOT', default=str(BASE_DIR / 'media'))

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True # MVP configuration

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    # Everything needs a login unless a view says otherwise.
    'DEFAULT_PERMISSION_CLASSES': ('rest_framework.permissions.IsAuthenticated',),
    'DEFAULT_RENDERER_CLASSES': ('rest_framework.renderers.JSONRenderer',),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_PAGINATION_CLASS': 'core.api.Pagination',
    'EXCEPTION_HANDLER': 'core.api.exception_handler',
    # Per user when logged in, otherwise per IP address.
    'DEFAULT_THROTTLE_RATES': {
        'register': '10/hour',
        'login': '10/min',
        'password_change': '10/hour',
        'resume_upload': '20/hour',
        'job_submit': '30/hour',
        'interview_start': '10/hour',
        'interview_answer': '60/hour',
    },
    # Number of trusted proxies in front of Django. With 0, the X-Forwarded-For header is
    # ignored, so a client cannot avoid the limits by inventing addresses.
    'NUM_PROXIES': env.int('NUM_PROXIES', default=0),
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=30),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    # Changing the password ends every earlier session.
    'CHECK_REVOKE_TOKEN': True,
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'AI Career & Interview Platform API',
    'DESCRIPTION': 'Resume parsing, job analysis, match scoring and interview practice.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,  # Needed for file upload in Swagger UI.
    'ENUM_NAME_OVERRIDES': {
        'ResumeStatusEnum': 'apps.resumes.models.ParsingStatus',
        'JobStatusEnum': ['PENDING', 'COMPLETED', 'FAILED'],
        'ExperienceLevelEnum': 'apps.jobs.models.InterviewDifficulty',
        'InterviewTypeEnum': 'apps.interviews.models.InterviewType',
        'InterviewTypeChoiceEnum': ['TECHNICAL', 'BEHAVIORAL', 'MIXED'],
        'InterviewStateEnum': 'apps.interviews.state.InterviewState',
        'QuestionStateEnum': 'apps.interviews.state.QuestionState',
    },
    'SWAGGER_UI_SETTINGS': {'persistAuthorization': True},
}

# Shared by all processes, so rate limits hold with more than one server worker.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': env('REDIS_URL'),
        'KEY_PREFIX': 'careerai',
    }
}

# Celery Configuration
CELERY_BROKER_URL = env('REDIS_URL')
CELERY_RESULT_BACKEND = env('REDIS_URL')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
# Lets separate environments, including tests, share one Redis without taking each other's tasks.
CELERY_TASK_DEFAULT_QUEUE = env('CELERY_QUEUE', default='celery')
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_TRACK_STARTED = True
# Enforced only by the prefork pool (Linux). The solo and threads pools used on
# Windows ignore these, so tasks must also set their own I/O timeouts.
CELERY_TASK_SOFT_TIME_LIMIT = 240
CELERY_TASK_TIME_LIMIT = 300

# Ollama (local LLM)
OLLAMA_BASE_URL = env('OLLAMA_BASE_URL')
OLLAMA_MODEL = env('OLLAMA_MODEL')
