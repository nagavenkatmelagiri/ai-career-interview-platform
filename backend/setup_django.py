import os
import shutil

BASE_DIR = r"c:\AI-Projects\ai-career-interview-platform\backend"

def mkdir(path):
    os.makedirs(os.path.join(BASE_DIR, path), exist_ok=True)

def touch(path, content=""):
    with open(os.path.join(BASE_DIR, path), "w", encoding="utf-8") as f:
        f.write(content)

# 1. Create Apps
apps = ["accounts", "skills", "resumes", "jobs", "matching", "interviews", "career"]
mkdir("apps")
touch("apps/__init__.py")

for app in apps:
    app_dir = f"apps/{app}"
    mkdir(app_dir)
    touch(f"{app_dir}/__init__.py")
    touch(f"{app_dir}/admin.py", "from django.contrib import admin\n")
    
    # Custom User model for 'accounts'
    if app == "accounts":
        touch(f"{app_dir}/models.py", """from django.contrib.auth.models import AbstractUser
from core.models.base import TimeStampedUUIDModel

class User(AbstractUser, TimeStampedUUIDModel):
    pass
""")
    else:
        touch(f"{app_dir}/models.py", "from django.db import models\n")
        
    touch(f"{app_dir}/apps.py", f"""from django.apps import AppConfig

class {app.capitalize()}Config(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.{app}'
""")
    touch(f"{app_dir}/tasks.py", "from celery import shared_task\n")

# 2. Create ai/ framework-agnostic structure
ai_dirs = ["parsing", "embeddings", "llm", "prompts", "common"]
mkdir("ai")
touch("ai/__init__.py")
for d in ai_dirs:
    mkdir(f"ai/{d}")
    touch(f"ai/{d}/__init__.py")

# 3. Create core/
mkdir("core/exceptions")
mkdir("core/mixins")
mkdir("core/models")
touch("core/__init__.py")
touch("core/exceptions/__init__.py")
touch("core/mixins/__init__.py")
touch("core/models/__init__.py")

# Add Base Model
touch("core/models/base.py", """import uuid
from django.db import models

class TimeStampedUUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
""")

# 4. Settings Update
settings_content = """import os
from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, True),
    DATABASE_URL=(str, f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
    REDIS_URL=(str, "redis://127.0.0.1:6379/0")
)
# Take environment variables from .env file if it exists
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

SECRET_KEY = env('SECRET_KEY', default='django-insecure-mvp-key')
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
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True # MVP configuration

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

# Celery Configuration
CELERY_BROKER_URL = env('REDIS_URL')
CELERY_RESULT_BACKEND = env('REDIS_URL')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
"""
touch("config/settings.py", settings_content)

# 5. Celery Config Setup
celery_content = """import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('config')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
"""
touch("config/celery.py", celery_content)

init_content = """from .celery import app as celery_app

__all__ = ('celery_app',)
"""
touch("config/__init__.py", init_content)

# 6. URLs config
urls_content = """from django.contrib import admin
from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]
"""
touch("config/urls.py", urls_content)

# 7. Write a local .env file mapped to local SQLite for manage.py check/migrations
touch(".env", """DEBUG=True
DATABASE_URL=sqlite:///db.sqlite3
REDIS_URL=redis://127.0.0.1:6379/0
""")

print("Project scaffolded successfully!")
