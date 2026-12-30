"""Login / logout / profile endpoints."""
from .. import auth, config, database as db, licensing
from ..router import ApiError, route
from ..security import hash_password, password_strength, verify_password


@route("GET", "/data/bootstrap", public=True)
def bootstrap(ctx):
    """Basic information for the login screen (no sign-in required)."""
    s = db.get_settings()
    return {
        "app_name": config.APP_NAME,
        "app_title": config.APP_TITLE,
        "version": config.APP_VERSION,
        "vendor": config.APP_VENDOR,
        "shop_name": s["shop_name"],
        "shop_address": s["shop_address"],
        "shop_phone": s["shop_phone"],
        "shop_website": s["shop_website"],
        "currency": s["currency"],
        "license": licensing.status(),
        "user": ctx.user,
    }


@route("POST", "/data/login", public=True)
def do_login(ctx):
    ctx.require_fields("username", "password")
    token, user = auth.login(ctx.str_("username"), ctx.str_("password"), ctx.ip)
    return {"token": token, "user": user, "settings": db.get_settings()}


@route("POST", "/data/logout")
def do_logout(ctx):
    auth.logout(ctx.token)
    return {"ok": True}


@route("GET", "/data/me")
def me(ctx):
    return {
        "user": ctx.user,
        "settings": db.get_settings(),
        "license": licensing.status(),
        "permission_catalogue": [
            {"key": k, "section": s, "label": l} for k, s, l in config.PERMISSIONS
        ],
    }


@route("POST", "/data/change-password")
def change_password(ctx):
    ctx.require_fields("old_password", "new_password")
    row = db.query(
        "SELECT password_hash FROM users WHERE id=?", (ctx.uid,), one=True
    )
    if not row or not verify_password(ctx.str_("old_password"), row["password_hash"]):
        raise ApiError("The current password is incorrect.")
    new = ctx.str_("new_password")
    ok, msg = password_strength(new)
    if not ok:
        raise ApiError(msg)
    db.execute(
        "UPDATE users SET password_hash=? WHERE id=?", (hash_password(new), ctx.uid)
    )
    db.execute("DELETE FROM sessions WHERE user_id=? AND token<>?", (ctx.uid, ctx.token))
    db.log(ctx.uid, "change_password", "Changed own password")
    return {"ok": True, "message": "Your password has been changed."}
