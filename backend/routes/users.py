"""User Access section - sirf admin / users.manage permission wale users."""
from .. import config, database as db
from ..router import ApiError, route
from ..security import hash_password, password_strength


@route("GET", "/data/users/list", perm="users.view")
def users_list(ctx):
    rows = db.query(
        """SELECT u.id, u.username, u.full_name, u.phone, u.role, u.active,
                  u.created_at, u.last_login,
                  (SELECT COUNT(*) FROM user_permissions up WHERE up.user_id=u.id) AS perm_count,
                  (SELECT COUNT(*) FROM sales s WHERE s.user_id=u.id) AS sales_count,
                  (SELECT COALESCE(SUM(s.total),0) FROM sales s
                    WHERE s.user_id=u.id AND s.status='completed') AS sales_total
           FROM users u ORDER BY u.active DESC, u.username"""
    )
    for r in rows:
        r["permissions"] = db.get_permissions(r["id"])
        r["sales_total"] = round(r["sales_total"], 2)
    return {
        "users": rows,
        "roles": config.ROLES,
        "role_defaults": config.ROLE_DEFAULTS,
        "permission_catalogue": [
            {"key": k, "section": s, "label": l} for k, s, l in config.PERMISSIONS
        ],
    }


@route("POST", "/data/users/save", perm="users.manage")
def user_save(ctx):
    uid = ctx.int_("id", 0)
    username = ctx.str_("username").lower()
    full_name = ctx.str_("full_name")
    phone = ctx.str_("phone")
    role = ctx.str_("role", "cashier")
    active = 1 if ctx.bool_("active", True) else 0
    password = ctx.str_("password")
    perms = ctx.get("permissions")

    if role not in config.ROLES:
        raise ApiError("That role is not valid.")
    if not username:
        raise ApiError("The username is required.")
    if not username.isalnum() and "_" not in username and "." not in username:
        raise ApiError("A username may contain only letters, numbers, '_' and '.'.")
    if len(username) < 3:
        raise ApiError("The username must be at least 3 characters long.")

    dup = db.query(
        "SELECT id FROM users WHERE username=? COLLATE NOCASE AND id<>?",
        (username, uid), one=True,
    )
    if dup:
        raise ApiError(f"The username '{username}' is already taken.")

    if isinstance(perms, list):
        perm_keys = [p for p in perms if p in config.PERMISSION_KEYS]
    else:
        perm_keys = list(config.ROLE_DEFAULTS.get(role, []))
    if role == "admin":
        perm_keys = list(config.PERMISSION_KEYS)

    # ---- update ------------------------------------------------------------
    if uid:
        existing = db.query("SELECT * FROM users WHERE id=?", (uid,), one=True)
        if not existing:
            raise ApiError("User not found.", 404)
        if uid == ctx.uid and not active:
            raise ApiError("You cannot disable your own account.")
        if existing["role"] == "admin" and role != "admin":
            if _admin_count() <= 1:
                raise ApiError("There must be at least one administrator.")
        if uid == ctx.uid and role != "admin" and existing["role"] == "admin":
            raise ApiError("You cannot remove your own administrator role.")

        db.execute(
            "UPDATE users SET username=?, full_name=?, phone=?, role=?, active=? "
            "WHERE id=?",
            (username, full_name, phone, role, active, uid),
        )
        if password:
            ok, msg = password_strength(password)
            if not ok:
                raise ApiError(msg)
            db.execute("UPDATE users SET password_hash=? WHERE id=?",
                       (hash_password(password), uid))
            db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        db.set_permissions(uid, perm_keys)
        if not active:
            db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        db.log(ctx.uid, "user_update", f"{username} (#{uid})")
        return {"ok": True, "id": uid, "message": "The user was updated."}

    # ---- create ------------------------------------------------------------
    if not password:
        raise ApiError("A password is required for a new user.")
    ok, msg = password_strength(password)
    if not ok:
        raise ApiError(msg)

    uid = db.execute(
        """INSERT INTO users(username, full_name, phone, password_hash, role,
                             active, created_at)
           VALUES(?,?,?,?,?,?,?)""",
        (username, full_name or username, phone, hash_password(password), role,
         active, db.now()),
    )
    db.set_permissions(uid, perm_keys)
    db.log(ctx.uid, "user_create", f"{username} (#{uid}) role={role}")
    return {"ok": True, "id": uid, "message": f"User '{username}' was created."}


@route("POST", "/data/users/reset-password", perm="users.manage")
def reset_password(ctx):
    uid = ctx.int_("id")
    password = ctx.str_("password")
    ok, msg = password_strength(password)
    if not ok:
        raise ApiError(msg)
    user = db.query("SELECT username FROM users WHERE id=?", (uid,), one=True)
    if not user:
        raise ApiError("User not found.", 404)
    db.execute("UPDATE users SET password_hash=? WHERE id=?",
               (hash_password(password), uid))
    db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    db.log(ctx.uid, "password_reset", user["username"])
    return {"ok": True, "message": f"The password for '{user['username']}' was reset."}


@route("POST", "/data/users/toggle", perm="users.manage")
def user_toggle(ctx):
    uid = ctx.int_("id")
    if uid == ctx.uid:
        raise ApiError("You cannot disable your own account.")
    user = db.query("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if not user:
        raise ApiError("User not found.", 404)
    if user["active"] and user["role"] == "admin" and _admin_count() <= 1:
        raise ApiError("The last administrator cannot be disabled.")
    new_state = 0 if user["active"] else 1
    db.execute("UPDATE users SET active=? WHERE id=?", (new_state, uid))
    if not new_state:
        db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    db.log(ctx.uid, "user_toggle",
           f"{user['username']} -> {'active' if new_state else 'disabled'}")
    return {"ok": True, "active": new_state,
            "message": f"The user was {'activated' if new_state else 'disabled'}."}


@route("POST", "/data/users/delete", perm="users.manage")
def user_delete(ctx):
    uid = ctx.int_("id")
    if uid == ctx.uid:
        raise ApiError("You cannot delete your own account.")
    user = db.query("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if not user:
        raise ApiError("User not found.", 404)
    if user["role"] == "admin" and _admin_count() <= 1:
        raise ApiError("The last administrator cannot be deleted.")

    sales = db.query("SELECT COUNT(*) AS c FROM sales WHERE user_id=?",
                     (uid,), one=True)["c"]
    if sales:
        db.execute("UPDATE users SET active=0 WHERE id=?", (uid,))
        db.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        db.log(ctx.uid, "user_disable", user["username"])
        return {"ok": True, "message":
                f"This user has {sales} sales on record, so the account was DISABLED "
                f"instead of deleted, to keep the reports correct."}

    db.execute("DELETE FROM users WHERE id=?", (uid,))
    db.log(ctx.uid, "user_delete", user["username"])
    return {"ok": True, "message": f"User '{user['username']}' was deleted."}


@route("GET", "/data/activity", perm="users.view")
def activity(ctx):
    limit = min(ctx.int_("limit", 200), 1000)
    rows = db.query(
        """SELECT a.*, COALESCE(u.full_name, u.username, '-') AS user_name
           FROM activity_log a LEFT JOIN users u ON u.id = a.user_id
           ORDER BY a.id DESC LIMIT ?""",
        (limit,),
    )
    return {"activity": rows}


def _admin_count():
    return db.query(
        "SELECT COUNT(*) AS c FROM users WHERE role='admin' AND active=1", one=True
    )["c"]
