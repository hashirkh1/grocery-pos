"""
A small routing layer - a Flask-like decorator pattern built entirely
on the Python standard library.
"""
from . import auth

_ROUTES = {}


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


class Ctx:
    """The request context handed to every route handler."""

    def __init__(self, user, body, params, token, ip, method, path):
        self.user = user
        self.body = body or {}
        self.params = params or {}
        self.token = token
        self.ip = ip
        self.method = method
        self.path = path

    # ---- helpers ----
    def get(self, key, default=None):
        if key in self.body:
            return self.body[key]
        return self.params.get(key, default)

    def require_fields(self, *names):
        missing = [n for n in names if str(self.get(n, "") or "").strip() == ""]
        if missing:
            raise ApiError("These fields are required: " + ", ".join(missing))

    def str_(self, key, default=""):
        val = self.get(key, default)
        return ("" if val is None else str(val)).strip()

    def num(self, key, default=0.0):
        try:
            val = self.get(key, default)
            if val in (None, ""):
                return float(default)
            return float(val)
        except (TypeError, ValueError):
            return float(default)

    def int_(self, key, default=0):
        try:
            val = self.get(key, default)
            if val in (None, ""):
                return int(default)
            return int(float(val))
        except (TypeError, ValueError):
            return int(default)

    def bool_(self, key, default=False):
        val = self.get(key, default)
        if isinstance(val, bool):
            return val
        return str(val).strip().lower() in ("1", "true", "yes", "on")

    @property
    def uid(self):
        return self.user["id"] if self.user else None


def route(method, path, perm=None, public=False):
    """Register a route."""

    def decorator(fn):
        _ROUTES[(method.upper(), path)] = {
            "fn": fn,
            "perm": perm,
            "public": public,
        }
        return fn

    return decorator


def dispatch(method, path, ctx):
    entry = _ROUTES.get((method.upper(), path))
    if entry is None:
        raise ApiError("Endpoint not found: " + path, 404)
    if not entry["public"]:
        if ctx.user is None:
            raise auth.AuthError("Your session has expired. Please sign in again.")
        if entry["perm"]:
            auth.require(ctx.user, entry["perm"])
    return entry["fn"](ctx)


def all_routes():
    return sorted(f"{m} {p}" for (m, p) in _ROUTES)
