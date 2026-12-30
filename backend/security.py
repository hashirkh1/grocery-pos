"""
Password hashing and token generation.

Everything comes from the Python standard library:
  hashlib.pbkdf2_hmac   -> password hashing (salted, 200k iterations)
  hmac.compare_digest   -> timing-safe comparison
  secrets.token_urlsafe -> session tokens
"""
import base64
import hashlib
import hmac
import secrets

from . import config


def hash_password(password: str) -> str:
    """Return 'pbkdf2_sha256$iterations$salt$hash' format string."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, config.PBKDF2_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        config.PBKDF2_ITERATIONS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(dk).decode("ascii"),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, b64salt, b64hash = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(b64salt)
        expected = base64.b64decode(b64hash)
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(iters)
        )
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


def new_token() -> str:
    return secrets.token_urlsafe(config.TOKEN_BYTES)


def password_strength(password: str):
    """Return (ok, message)."""
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if password.isdigit():
        return False, "Password cannot be numbers only."
    return True, ""
