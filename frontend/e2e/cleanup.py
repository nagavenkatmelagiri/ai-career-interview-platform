"""Remove what the browser tests created. Run by teardown.ts from the backend folder."""

import os
import sys

import django
import redis

sys.path.insert(0, os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402

from apps.jobs.models import JobDescription  # noqa: E402

# Only addresses that helpers.ts makes: browser-test-<number>-<name>@example.com
users = get_user_model().objects.filter(username__regex=r'^browser-test-[0-9]+-[a-z]+@example\.com$')
count = users.count()
JobDescription.objects.filter(user__in=users).delete()  # Jobs outlive their owner otherwise.
users.delete()

# Database 9 is used only by these tests.
if not settings.CELERY_BROKER_URL.endswith('/9'):
    sys.exit('Refusing to clear a Redis database that the browser tests do not own.')
redis.Redis.from_url(settings.CELERY_BROKER_URL).flushdb()
print(f'Removed {count} test accounts.')
