"""Refuse to start in production with settings that are only safe on a developer's computer."""
from django.core.exceptions import ImproperlyConfigured

MIN_SECRET_LENGTH = 50
# Passwords and keys that were published in this repository or are common placeholders.
_PUBLIC_WORDS = ("insecure", "change", "example", "placeholder", "secret_db_password", "your-", "<password>")


def check_production(*, debug: bool, secret_key: str, allowed_hosts, cors_origins, database: dict,
                     https: bool, site_url: str, email_host: str, email_from: str) -> None:
    """Raise ImproperlyConfigured with every problem at once. Values are never shown."""
    problems = []
    if debug:
        problems.append("DEBUG must be off.")
    if len(secret_key) < MIN_SECRET_LENGTH or len(set(secret_key)) < 10 or _is_public(secret_key):
        problems.append(f"SECRET_KEY must be random and have at least {MIN_SECRET_LENGTH} characters.")
    if not allowed_hosts or any("*" in host or host.startswith(".") for host in allowed_hosts):
        problems.append("ALLOWED_HOSTS must list exact host names.")
    if any("*" in origin or origin == "null" for origin in cors_origins):
        problems.append("CORS_ALLOWED_ORIGINS must list exact addresses.")
    if "postgresql" not in database.get("ENGINE", ""):
        problems.append("DATABASE_URL must point to PostgreSQL.")
    elif not database.get("PASSWORD") or _is_public(database["PASSWORD"]):
        problems.append("DATABASE_URL needs a private password.")
    if not site_url.startswith("https://" if https else ("http://", "https://")):
        problems.append("SITE_URL must be the address of the website, starting with https://.")
    if https and not (email_host and email_from):  # A trial on your own computer prints emails instead.
        problems.append("EMAIL_HOST and EMAIL_FROM are needed to confirm addresses and to reset passwords.")
    if problems:
        raise ImproperlyConfigured("Unsafe production settings:\n- " + "\n- ".join(problems))


def _is_public(value: str) -> bool:
    return any(word in value.lower() for word in _PUBLIC_WORDS)
