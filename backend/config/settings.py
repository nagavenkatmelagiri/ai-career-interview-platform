import os
from datetime import timedelta
from pathlib import Path
import environ
from kombu import Queue

from config.production import check_production

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    REDIS_URL=(str, "redis://127.0.0.1:6379/0"),
    OLLAMA_BASE_URL=(str, "http://127.0.0.1:11434"),
    OLLAMA_MODEL=(str, "qwen3:8b"),
    OLLAMA_TIMEOUT=(int, 60),
)
# Take environment variables from .env file if it exists
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

# Required: startup fails if it is missing. See .env.example.
SECRET_KEY = env('SECRET_KEY')
DEBUG = env('DEBUG')
# Without DEBUG the app assumes it is public. Set PRODUCTION=True as well to make sure DEBUG stays off.
PRODUCTION = env.bool('PRODUCTION', default=not DEBUG)
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=[] if PRODUCTION else ['localhost', '127.0.0.1', '[::1]'])

# The admin site and API docs are tools for development.
ENABLE_ADMIN = env.bool('ENABLE_ADMIN', default=not PRODUCTION)
ENABLE_API_DOCS = env.bool('ENABLE_API_DOCS', default=not PRODUCTION)

# Turn off only to try the production build on your own computer without a certificate.
HTTPS = env.bool('HTTPS', default=PRODUCTION)
SECURE_SSL_REDIRECT = SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = HTTPS
SECURE_REDIRECT_EXEMPT = [r'^api/health/$']  # Checked from inside the container, without HTTPS.
# Browsers remember this, so raise it to a year (31536000) only once HTTPS works for good.
SECURE_HSTS_SECONDS = env.int('HSTS_SECONDS', default=3600) if HTTPS else 0
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
if env.bool('BEHIND_HTTPS_PROXY', default=False):
    # Only safe when the proxy always sets this header itself.
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

# The website uses the same address as the API, so no other site needs access.
CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=[])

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
    'apps.practice',
    'apps.applications',
    'apps.career',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'core.middleware.ApiProtectionMiddleware',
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
    'default': env.db('DATABASE_URL')  # Required.
}
if 'postgresql' in DATABASES['default']['ENGINE']:
    # A slow query or a lost server must not hold a request or worker forever. 0 means no limit.
    DATABASES['default'].setdefault('OPTIONS', {}).update({
        'connect_timeout': 5,
        'options': f"-c statement_timeout={env.int('DB_STATEMENT_TIMEOUT_MS', default=30_000)} -c lock_timeout=10000",
    })

# The website's address, for the links in emails. It is never taken from a request, which could name another site.
SITE_URL = env('SITE_URL', default='' if PRODUCTION else 'http://localhost:5173').rstrip('/')

# Without a mail server, emails are printed in the window of the Celery worker, or saved in EMAIL_FILE_PATH.
EMAIL_HOST = env('EMAIL_HOST', default='')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER = env('EMAIL_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_PASSWORD', default='')
DEFAULT_FROM_EMAIL = env('EMAIL_FROM', default='' if EMAIL_HOST else 'CareerAI <careerai@localhost>')
# Always encrypted. Port 465 is encrypted from the start, the others switch to it.
EMAIL_USE_SSL = EMAIL_PORT == 465
EMAIL_USE_TLS = not EMAIL_USE_SSL
EMAIL_TIMEOUT = 20
EMAIL_FILE_PATH = env('EMAIL_FILE_PATH', default='')
EMAIL_BACKEND = 'django.core.mail.backends.{}.EmailBackend'.format(
    'smtp' if EMAIL_HOST else 'filebased' if EMAIL_FILE_PATH else 'console')
# Gets an email when something breaks, see core/alerts.py and core/watch.py. Empty sends none.
ALERT_EMAIL = env('ALERT_EMAIL', default='').strip()
PASSWORD_RESET_TIMEOUT = 60 * 60  # Seconds that a link for a new password works.

if PRODUCTION:
    check_production(
        debug=DEBUG, secret_key=SECRET_KEY, allowed_hosts=ALLOWED_HOSTS, cors_origins=CORS_ALLOWED_ORIGINS,
        database=DATABASES['default'], https=HTTPS, site_url=SITE_URL, email_host=EMAIL_HOST,
        email_from=DEFAULT_FROM_EMAIL)

AUTH_USER_MODEL = 'accounts.User'
ALLOW_REGISTRATION = env.bool('ALLOW_REGISTRATION', default=True)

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

# Larger requests are refused before they are read: a 5 MB resume plus the form around it.
MAX_REQUEST_BYTES = 6 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024  # Everything except the uploaded file.
DATA_UPLOAD_MAX_NUMBER_FILES = 1

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    # Everything needs a login unless a view says otherwise.
    'DEFAULT_PERMISSION_CLASSES': ('rest_framework.permissions.IsAuthenticated',),
    'DEFAULT_PARSER_CLASSES': (
        'core.parsers.SafeJSONParser',
        'rest_framework.parsers.FormParser',
        'rest_framework.parsers.MultiPartParser',
    ),
    'DEFAULT_RENDERER_CLASSES': ('rest_framework.renderers.JSONRenderer',),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_PAGINATION_CLASS': 'core.api.Pagination',
    'EXCEPTION_HANDLER': 'core.api.exception_handler',
    'DEFAULT_THROTTLE_CLASSES': ('core.throttles.GeneralThrottle',),
    # Per user when logged in, otherwise per IP address.
    'DEFAULT_THROTTLE_RATES': {
        'general': '240/min',  # Every request. Two busy tabs need about 80.
        'register': '10/hour',
        'login': '10/min',
        'token_refresh': '60/min',  # Every page reload needs one.
        'login_failures': '20/hour',  # Per account, from any address.
        'account_delete': '5/hour',
        'password_change': '10/hour',
        'password_forgot': '10/hour',
        'email_link': '30/hour',  # Opening a link from an email.
        'email_resend': '5/hour',
        'resume_upload': '20/hour',
        'job_submit': '30/hour',
        'match_create': '60/hour',
        'interview_start': '10/hour',
        'interview_answer': '60/hour',
        'practice_start': '60/hour',
        'job_apply': '30/hour',
    },
    # Number of trusted proxies in front of Django. With 0, the X-Forwarded-For header is
    # ignored, so a client cannot avoid the limits by inventing addresses.
    'NUM_PROXIES': env.int('NUM_PROXIES', default=0),
}

SIMPLE_JWT = {
    'ALGORITHM': 'HS256',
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
        'ApplicationStatusEnum': 'apps.applications.models.ApplicationStatus',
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
# Interviews wait for the slow AI model, so they have their own queue and do not hold up resumes and jobs.
# A worker takes both queues unless -Q names one. Production runs one worker for each.
INTERVIEW_QUEUE = f'{CELERY_TASK_DEFAULT_QUEUE}-interviews'
CELERY_TASK_QUEUES = [Queue(CELERY_TASK_DEFAULT_QUEUE), Queue(INTERVIEW_QUEUE)]
CELERY_TASK_ROUTES = {'interviews.*': {'queue': INTERVIEW_QUEUE}}
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_TRACK_STARTED = True
# Enforced only by the prefork pool (Linux). The solo and threads pools used on
# Windows ignore these, so tasks must also set their own I/O timeouts.
CELERY_TASK_SOFT_TIME_LIMIT = 240
CELERY_TASK_TIME_LIMIT = 300

# Everything goes to the console, without emails, passwords in addresses or database row values.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'private': {'()': 'core.logs.PrivateFormatter', 'format': '%(asctime)s %(levelname)s %(name)s: %(message)s'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'private'},
        'alerts': {'()': 'core.alerts.AlertHandler'},
    },
    'root': {'handlers': ['console', 'alerts'], 'level': 'WARNING'},
    'loggers': {
        # Django's own handlers would print the same errors without our formatter.
        'django': {'handlers': ['console', 'alerts'], 'level': 'INFO', 'propagate': False},
        'django.server': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        'celery': {'level': 'INFO'},
        'apps': {'level': 'INFO'},
        'pypdf': {'level': 'ERROR'},
    },
}

# Ollama (local LLM)
OLLAMA_BASE_URL = env('OLLAMA_BASE_URL')
OLLAMA_MODEL = env('OLLAMA_MODEL')
# Seconds that one reply may take. The other time limits of an interview follow from it, see apps/interviews/limits.py.
OLLAMA_TIMEOUT = env('OLLAMA_TIMEOUT')
