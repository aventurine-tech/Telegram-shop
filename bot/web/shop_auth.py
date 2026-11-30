"""Customer sign-in for the web storefront: the Telegram Login Widget and the signed session cookie.

The widget sends the browser back to ``/login/telegram`` with the person's id and name plus a ``hash``. The hash is
HMAC-SHA256 over the other fields, keyed with SHA-256 of the bot token, so only Telegram (which knows the token)
can produce a valid one. ``auth_date`` must be recent so a captured link cannot be replayed later.
"""
import hashlib
import hmac
import secrets
import time

from itsdangerous import BadSignature, URLSafeTimedSerializer

from bot.misc import EnvKeys

SESSION_COOKIE = "shop_session"
LANG_COOKIE = "shop_lang"
SESSION_DAYS = 14
LOGIN_MAX_AGE = 24 * 3600          # how old a widget login may be
_WIDGET_FIELDS = ("id", "first_name", "last_name", "username", "photo_url", "auth_date")


def login_token() -> str:
    """The token the widget is verified with: the dedicated login bot, else the main bot."""
    return EnvKeys.WEB_LOGIN_BOT_TOKEN.strip() or EnvKeys.TOKEN


def verify_telegram_login(params: dict, token: str | None = None, *, now: float | None = None) -> dict | None:
    """The person's details when ``params`` is a genuine, recent Telegram login; None otherwise."""
    received = str(params.get("hash") or "")
    if not received:
        return None
    pairs = {k: str(v) for k, v in params.items() if k in _WIDGET_FIELDS and v is not None}
    if "id" not in pairs or "auth_date" not in pairs:
        return None
    check = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
    secret = hashlib.sha256((token or login_token()).encode()).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received.lower()):
        return None
    try:
        user_id = int(pairs["id"])
        issued = int(pairs["auth_date"])
    except ValueError:
        return None
    current = time.time() if now is None else now
    if user_id <= 0 or issued > current + 300 or current - issued > LOGIN_MAX_AGE:
        return None
    return {
        "id": user_id,
        "first_name": pairs.get("first_name"),
        "last_name": pairs.get("last_name"),
        "username": pairs.get("username"),
    }


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(EnvKeys.SECRET_KEY, salt="web-shop-session")


def make_session(user_id: int) -> str:
    """A signed cookie value: who is signed in, plus a random token the forms must echo back (CSRF)."""
    return _serializer().dumps({"uid": int(user_id), "csrf": secrets.token_hex(16)})


def read_session(value: str | None) -> dict | None:
    if not value:
        return None
    try:
        data = _serializer().loads(value, max_age=SESSION_DAYS * 86400)
    except BadSignature:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("uid"), int) or isinstance(data.get("uid"), bool):
        return None
    if not isinstance(data.get("csrf"), str):
        return None
    return data


def csrf_ok(session: dict | None, submitted: str | None) -> bool:
    return bool(session and submitted and hmac.compare_digest(session["csrf"], str(submitted)))


def safe_next(value: str | None) -> str:
    """Where to go after signing in: a path on this site, never another host."""
    value = (value or "").strip()
    if not value.startswith("/") or value.startswith("//") or "\\" in value or "\n" in value or "\r" in value:
        return "/"
    return value
