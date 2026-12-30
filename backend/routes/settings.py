"""Shop settings, licence activation and backups."""
import os
import shutil
from datetime import datetime

from .. import config, database as db, demodata, licensing
from ..router import ApiError, route

ALLOWED_KEYS = set(config.DEFAULT_SETTINGS.keys()) | {"allow_negative_stock"}


@route("GET", "/data/settings", perm="settings.view")
def get_settings(ctx):
    return {
        "settings": db.get_settings(),
        "license": licensing.status(),
        "app": {
            "name": config.APP_NAME,
            "version": config.APP_VERSION,
            "vendor": config.APP_VENDOR,
            "db_path": config.DB_PATH,
            "db_size": _file_size(config.DB_PATH),
        },
        "stats": {
            "products": db.query("SELECT COUNT(*) AS c FROM products", one=True)["c"],
            "sales": db.query("SELECT COUNT(*) AS c FROM sales", one=True)["c"],
            "purchases": db.query("SELECT COUNT(*) AS c FROM purchases", one=True)["c"],
            "returns": db.query("SELECT COUNT(*) AS c FROM returns", one=True)["c"],
            "widows": db.query("SELECT COUNT(*) AS c FROM widows", one=True)["c"],
            "users": db.query("SELECT COUNT(*) AS c FROM users", one=True)["c"],
        },
    }


@route("POST", "/data/settings/save", perm="settings.manage")
def save_settings(ctx):
    data = ctx.get("settings")
    if not isinstance(data, dict):
        data = {k: v for k, v in ctx.body.items() if k in ALLOWED_KEYS}
    if not data:
        raise ApiError("There is nothing to save.")

    saved = []
    for key, value in data.items():
        if key not in ALLOWED_KEYS:
            continue
        value = "" if value is None else str(value).strip()
        if key == "shop_name" and not value:
            raise ApiError("The shop name cannot be empty.")
        if key in ("default_tax_rate", "low_stock_alert"):
            try:
                float(value or 0)
            except ValueError:
                raise ApiError(f"'{key}' must be a number.")
        db.set_setting(key, value)
        saved.append(key)

    db.log(ctx.uid, "settings_update", ", ".join(saved))
    return {"ok": True, "settings": db.get_settings(),
            "message": "Settings saved."}


# ---------------------------------------------------------------------------
# License
# ---------------------------------------------------------------------------
@route("GET", "/data/license", perm="settings.view")
def license_status(ctx):
    return {"license": licensing.status()}


@route("POST", "/data/license/activate", perm="settings.manage")
def license_activate(ctx):
    key = ctx.str_("key")
    if not key:
        raise ApiError("Please enter a licence key.")
    if not licensing.save_key(key):
        raise ApiError("That licence key is not valid. Please confirm it with your supplier.")
    status = licensing.status()
    db.log(ctx.uid, "license_activate", status.get("customer", ""))
    return {"ok": True, "license": status, "message": "The licence is now active."}


@route("POST", "/data/license/remove", perm="settings.manage")
def license_remove(ctx):
    if os.path.exists(config.LICENSE_FILE):
        os.remove(config.LICENSE_FILE)
    db.log(ctx.uid, "license_remove", "")
    return {"ok": True, "license": licensing.status(),
            "message": "The licence was removed."}


# ---------------------------------------------------------------------------
# Backup
# ---------------------------------------------------------------------------
@route("POST", "/data/backup/create", perm="backup.manage")
def backup_create(ctx):
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(config.BACKUP_DIR, f"grocerypos-{stamp}.db")
    conn = db.get_conn()
    conn.execute("PRAGMA wal_checkpoint(FULL)")
    shutil.copy2(config.DB_PATH, dest)
    db.log(ctx.uid, "backup", os.path.basename(dest))
    return {"ok": True, "file": dest, "size": _file_size(dest),
            "message": f"Backup created: {os.path.basename(dest)}"}


@route("GET", "/data/backup/list", perm="backup.manage")
def backup_list(ctx):
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    files = []
    for name in sorted(os.listdir(config.BACKUP_DIR), reverse=True):
        path = os.path.join(config.BACKUP_DIR, name)
        if os.path.isfile(path):
            files.append({
                "name": name,
                "size": _file_size(path),
                "created": datetime.fromtimestamp(
                    os.path.getmtime(path)
                ).strftime("%Y-%m-%d %H:%M"),
            })
    return {"backups": files, "folder": config.BACKUP_DIR}


def _file_size(path):
    try:
        size = os.path.getsize(path)
    except OSError:
        return "0 KB"
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.0f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


# ---------------------------------------------------------------------------
# Demo data (for testing and demonstrations)
# ---------------------------------------------------------------------------
@route("POST", "/data/demo-data", perm="settings.manage")
def demo_data(ctx):
    """Fill the software with a sample shop, for showing it to a customer."""
    if db.query("SELECT COUNT(*) AS c FROM sales", one=True)["c"] > 0:
        if not ctx.bool_("force", False):
            raise ApiError("This shop already has sales in it. Demo data is only "
                           "meant for an empty database - send the force option "
                           "to add it anyway.")

    days = max(7, min(180, ctx.int_("days", 60)))
    c = demodata.build(ctx.uid, days=days)

    return {
        "ok": True,
        "counts": c,
        "added": c["products"],
        "widows_added": c["widows"],
        "message": (
            f"Demo data ready: {c['products']} products, {c['sales']} sales, "
            f"{c['purchases']} purchases, {c['returns']} returns and "
            f"{c['widows']} widows over the last {days} days. "
            f"Staff logins: manager / Manager@123, cashier1 / Cashier@123."
        ),
    }
