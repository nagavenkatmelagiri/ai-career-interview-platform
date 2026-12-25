import os
from celery import Celery
from celery.signals import setup_logging

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('config')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()


@setup_logging.connect
def use_django_logging(**kwargs):
    """Stops Celery from adding its own handlers, which would log personal data. See LOGGING in settings."""


@app.task(name='system.ping')
def ping():
    """Round-trip check for the broker, a worker and the result backend."""
    return 'pong'
