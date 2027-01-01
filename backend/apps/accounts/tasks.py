from celery import shared_task
from django.core.cache import cache

from apps.accounts.emails import send_confirm_email, send_reset_email
from apps.accounts.models import User

# Problems with the mail server are OSErrors. They often pass, so try again after about 30, 60 and 120 seconds.
_EMAIL_TASK = {"autoretry_for": (OSError,), "max_retries": 3, "retry_backoff": 30, "ignore_result": True}
# Nobody can fill another person's mailbox by asking again and again.
RESET_PAUSE_SECONDS = 300


@shared_task(name="accounts.send_reset_link", bind=True, **_EMAIL_TASK)
def send_reset_link_task(self, user_id: str | None) -> None:
    """Without an id it does nothing. Unknown addresses are queued too, so they take as long as known ones."""
    user = user_id and User.objects.filter(pk=user_id, is_active=True).exclude(email="").first()
    if not user:
        return
    # A repeated attempt has the same id as the first one, so it may pass.
    if cache.get_or_set(f"reset_email_{user.pk}", self.request.id, RESET_PAUSE_SECONDS) == self.request.id:
        send_reset_email(user)


@shared_task(name="accounts.send_confirm_link", **_EMAIL_TASK)
def send_confirm_link_task(user_id: str) -> None:
    user = User.objects.filter(pk=user_id, is_active=True, email_verified_at=None).exclude(email="").first()
    if user:
        send_confirm_email(user)
