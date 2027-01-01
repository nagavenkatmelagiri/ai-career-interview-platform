"""How long the work of an interview may take, all based on the time allowed for one reply of the model.

Windows workers ignore Celery's limits, so the calls limit themselves. Celery's limits only catch a task that hangs.
"""
from datetime import timedelta

from django.conf import settings

CALL_SECONDS = settings.OLLAMA_TIMEOUT
# No new question is begun after this, so writing ends at most one reply later.
WRITING_SECONDS = 4 * CALL_SECONDS
# Checking an answer needs at most six replies.
TASK_SOFT_SECONDS = 7 * CALL_SECONDS
TASK_SECONDS = TASK_SOFT_SECONDS + CALL_SECONDS // 2
# Longer than any task may take. After this the worker must have stopped, so allow a retry.
STALE_AFTER = timedelta(seconds=10 * CALL_SECONDS)
