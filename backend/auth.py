"""
Authentication and session management.
"""
from datetime import datetime, timedelta

from . import config, database as db
from .security import new_token, verify_password


class AuthError(Exception):
    """401 - the user must sign in."""


class PermissionError_(Exception):
    """403 - the user lacks the required permission."""


def login(username: str, password: str, ip: str = ""):
    username = (username or "").strip()
    user = db.query(
        "SELECT * FROM users WHERE username=? COLLATE NOCASE", (username,), one=True
    )
    if not user or not verify_password(password or "", user["password_hash"]):
        raise AuthError("Incorrect username or password.")
    if not user["active"]:
        raise AuthError("This account is disabled. Please contact the administrator.")

    token = new_token()
    expires = (datetime.now() + timedelta(hours=config.SESSION_HOURS)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    db.execute(
        "INSERT INTO sessions(token, user_id, created_at, expires_at, ip) "
        "VALUES(?,?,?,?,?)",
        (token, user["id"], db.now(), expires, ip),
    )
    db.execute("UPDATE users SET last_login=? WHERE id=?", (db.now(), user["id"]))
    db.execute("DELETE FROM sessions WHERE expires_at < ?", (db.now(),))
    db.log(user["id"], "login", f"Login from {ip}")
    return token, public_user(user["id"])


def logout(token: str):
    if token:
        row = db.query("SELECT user_id FROM sessions WHERE token=?", (token,), one=True)
        db.execute("DELETE FROM sessions WHERE token=?", (token,))
        if row:
            db.log(row["user_id"], "logout", "")


def user_from_token(token: str):
    if not token:
        return None
    row = db.query(
        """SELECT s.expires_at, u.* FROM sessions s
           JOIN users u ON u.id = s.user_id
           WHERE s.token = ?""",
        (token,),
        one=True,
    )
    if not row:
        return None
    if row["expires_at"] < db.now():
        db.execute("DELETE FROM sessions WHERE token=?", (token,))
        return None
    if not row["active"]:
        return None
    row["permissions"] = _effective_permissions(row["id"], row["role"])
    row.pop("password_hash", None)
    row.pop("expires_at", None)
    return row


def public_user(user_id):
    user = db.query("SELECT * FROM users WHERE id=?", (user_id,), one=True)
    if not user:
        return None
    user.pop("password_hash", None)
    user["permissions"] = _effective_permissions(user_id, user["role"])
    return user


def _effective_permissions(user_id, role):
    """An administrator always holds every permission in the catalogue."""
    if role == "admin":
        return list(config.PERMISSION_KEYS)
    return db.get_permissions(user_id)


def has_perm(user, perm_key):
    if not user:
        return False
    if user.get("role") == "admin":
        return True
    return perm_key in (user.get("permissions") or [])


def require(user, perm_key):
    if not user:
        raise AuthError("Please sign in first.")
    if not has_perm(user, perm_key):
        raise PermissionError_(
            f"You do not have permission to do this ({perm_key})."
        )
