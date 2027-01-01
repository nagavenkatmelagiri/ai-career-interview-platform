"""The links that are sent by email, and the emails around them.

Nothing is stored: a link carries its own signed proof. The proof comes after a "#", which browsers keep to
themselves, so it does not end up in the log of a web server.
"""
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.mail import send_mail

from apps.accounts.models import User

CONFIRM_LIFETIME = timedelta(days=3)
_CONFIRM_SALT = "accounts.confirm-email"


def reset_token(user: User) -> str:
    """Works until the password changes, and for PASSWORD_RESET_TIMEOUT seconds at most."""
    return f"{user.pk.hex}.{default_token_generator.make_token(user)}"


def user_for_reset(token: str, users=User.objects) -> User | None:
    """The account that this token may give a new password, or None if the token is no good."""
    user_id, _, proof = token.partition(".")
    try:
        user = users.filter(pk=uuid.UUID(user_id), is_active=True).first()
    except ValueError:
        return None
    return user if user and default_token_generator.check_token(user, proof) else None


def confirm_token(user: User) -> str:
    return signing.dumps([user.pk.hex, user.email], salt=_CONFIRM_SALT)


def user_to_confirm(token: str) -> User | None:
    """The account whose address this token proves. It works more than once, because that does no harm."""
    try:
        user_id, email = signing.loads(token, salt=_CONFIRM_SALT, max_age=CONFIRM_LIFETIME)
    except signing.BadSignature:  # Also raised for an expired one.
        return None
    return User.objects.filter(pk=uuid.UUID(user_id), email=email, is_active=True).first()


# The emails leave out the person's name. Anybody can register with somebody else's address, and could
# otherwise make this site send them a message of their choice.


def send_reset_email(user: User) -> None:
    _send(user, "Choose a new password", f"""Somebody asked for a new password for your CareerAI account. To choose one, open this link within one hour:

{settings.SITE_URL}/reset-password#{reset_token(user)}

If it was not you, ignore this email. Your password stays the same.
""")


def send_confirm_email(user: User) -> None:
    _send(user, "Confirm your email address", f"""A CareerAI account was created with this email address. To confirm that it is yours, open this link within three days:

{settings.SITE_URL}/confirm-email#{confirm_token(user)}

If you did not create an account, ignore this email.
""")


def _send(user: User, subject: str, text: str) -> None:
    send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [user.email])
