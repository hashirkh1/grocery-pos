"""
SQLite database layer.

- Schema creation and lightweight migrations
- Thread-safe connection helper (one connection per thread)
- First-run seeding (default admin, settings, categories)
"""
import os
import sqlite3
import threading
from datetime import datetime

from . import config
from .security import hash_password

_local = threading.local()
_init_lock = threading.Lock()
_initialised = False


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------
def get_conn():
    """Return the SQLite connection belonging to the current thread."""
    conn = getattr(_local, "conn", None)
    if conn is None:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        conn = sqlite3.connect(config.DB_PATH, timeout=30.0)
        # Autocommit mode so that we can run explicit "BEGIN IMMEDIATE"
        # transactions for sales, purchases and returns.
        conn.isolation_level = None
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        _local.conn = conn
    return conn


def close():
    """Close this thread's connection, so the database file can be moved."""
    conn = getattr(_local, "conn", None)
    if conn is not None:
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception:
            pass
        conn.close()
        _local.conn = None


def query(sql, params=(), one=False):
    cur = get_conn().execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    if one:
        return dict(rows[0]) if rows else None
    return [dict(r) for r in rows]


def execute(sql, params=()):
    conn = get_conn()
    cur = conn.execute(sql, params)
    conn.commit()
    last = cur.lastrowid
    cur.close()
    return last


def executemany(sql, seq):
    conn = get_conn()
    cur = conn.executemany(sql, seq)
    conn.commit()
    cur.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return datetime.now().strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT    NOT NULL UNIQUE,
    full_name       TEXT    NOT NULL DEFAULT '',
    phone           TEXT    NOT NULL DEFAULT '',
    password_hash   TEXT    NOT NULL,
    role            TEXT    NOT NULL DEFAULT 'cashier',
    active          INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL,
    last_login      TEXT
);

CREATE TABLE IF NOT EXISTS user_permissions (
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    perm_key  TEXT    NOT NULL,
    PRIMARY KEY (user_id, perm_key)
);

CREATE TABLE IF NOT EXISTS sessions (
    token       TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    ip          TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS categories (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS suppliers (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    phone   TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    balance REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS customers (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL,
    phone   TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    balance REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS products (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    barcode          TEXT    NOT NULL DEFAULT '',
    name             TEXT    NOT NULL,
    category_id      INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    unit             TEXT    NOT NULL DEFAULT 'pcs',
    cost_price       REAL    NOT NULL DEFAULT 0,
    sale_price       REAL    NOT NULL DEFAULT 0,
    stock_qty        REAL    NOT NULL DEFAULT 0,
    low_stock_alert  REAL    NOT NULL DEFAULT 10,
    tax_rate         REAL    NOT NULL DEFAULT 0,
    expiry_date      TEXT    NOT NULL DEFAULT '',
    active           INTEGER NOT NULL DEFAULT 1,
    created_at       TEXT    NOT NULL,
    updated_at       TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_products_name    ON products(name);
CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);

CREATE TABLE IF NOT EXISTS purchases (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no  TEXT    NOT NULL UNIQUE,
    supplier_id INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    date        TEXT    NOT NULL,
    created_at  TEXT    NOT NULL,
    subtotal    REAL    NOT NULL DEFAULT 0,
    discount    REAL    NOT NULL DEFAULT 0,
    total       REAL    NOT NULL DEFAULT 0,
    paid        REAL    NOT NULL DEFAULT 0,
    note        TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_purchases_date ON purchases(date);

CREATE TABLE IF NOT EXISTS purchase_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id  INTEGER NOT NULL REFERENCES purchases(id) ON DELETE CASCADE,
    product_id   INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT    NOT NULL DEFAULT '',
    qty          REAL    NOT NULL DEFAULT 0,
    cost_price   REAL    NOT NULL DEFAULT 0,
    sale_price   REAL    NOT NULL DEFAULT 0,
    total        REAL    NOT NULL DEFAULT 0,
    expiry_date  TEXT    NOT NULL DEFAULT '',
    batch_no     TEXT    NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no     TEXT    NOT NULL UNIQUE,
    user_id        INTEGER REFERENCES users(id) ON DELETE SET NULL,
    customer_id    INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    customer_name  TEXT    NOT NULL DEFAULT 'Walk-in Customer',
    customer_phone TEXT    NOT NULL DEFAULT '',
    date           TEXT    NOT NULL,
    created_at     TEXT    NOT NULL,
    subtotal       REAL    NOT NULL DEFAULT 0,
    discount       REAL    NOT NULL DEFAULT 0,
    tax            REAL    NOT NULL DEFAULT 0,
    total          REAL    NOT NULL DEFAULT 0,
    cost_total     REAL    NOT NULL DEFAULT 0,
    paid           REAL    NOT NULL DEFAULT 0,
    change_amount  REAL    NOT NULL DEFAULT 0,
    payment_method TEXT    NOT NULL DEFAULT 'cash',
    status         TEXT    NOT NULL DEFAULT 'completed',
    returned_total REAL    NOT NULL DEFAULT 0,
    widow_id       INTEGER REFERENCES widows(id) ON DELETE SET NULL,
    note           TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_sales_date  ON sales(date);
CREATE INDEX IF NOT EXISTS idx_sales_user  ON sales(user_id);
CREATE INDEX IF NOT EXISTS idx_sales_widow ON sales(widow_id);

CREATE TABLE IF NOT EXISTS sale_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id      INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id   INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT    NOT NULL DEFAULT '',
    qty          REAL    NOT NULL DEFAULT 0,
    price        REAL    NOT NULL DEFAULT 0,
    cost_price   REAL    NOT NULL DEFAULT 0,
    discount     REAL    NOT NULL DEFAULT 0,
    total        REAL    NOT NULL DEFAULT 0,
    returned_qty REAL    NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_sale_items_sale ON sale_items(sale_id);

CREATE TABLE IF NOT EXISTS returns (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    return_no   TEXT    NOT NULL UNIQUE,
    sale_id     INTEGER REFERENCES sales(id) ON DELETE SET NULL,
    invoice_no  TEXT    NOT NULL DEFAULT '',
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    customer_name TEXT  NOT NULL DEFAULT '',
    date        TEXT    NOT NULL,
    created_at  TEXT    NOT NULL,
    return_type TEXT    NOT NULL DEFAULT 'partial',
    subtotal    REAL    NOT NULL DEFAULT 0,
    discount    REAL    NOT NULL DEFAULT 0,
    tax         REAL    NOT NULL DEFAULT 0,
    total       REAL    NOT NULL DEFAULT 0,
    cost_total  REAL    NOT NULL DEFAULT 0,
    refund_method TEXT  NOT NULL DEFAULT 'cash',
    reason      TEXT    NOT NULL DEFAULT '',
    note        TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_returns_date ON returns(date);

CREATE TABLE IF NOT EXISTS return_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    return_id    INTEGER NOT NULL REFERENCES returns(id) ON DELETE CASCADE,
    sale_item_id INTEGER REFERENCES sale_items(id) ON DELETE SET NULL,
    product_id   INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT    NOT NULL DEFAULT '',
    qty          REAL    NOT NULL DEFAULT 0,
    price        REAL    NOT NULL DEFAULT 0,
    cost_price   REAL    NOT NULL DEFAULT 0,
    total        REAL    NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_return_items_ret ON return_items(return_id);

CREATE TABLE IF NOT EXISTS widows (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    widow_name            TEXT    NOT NULL,
    id_card_number        TEXT    NOT NULL DEFAULT '',
    hospital_copy_number  TEXT    NOT NULL DEFAULT '',
    phone                 TEXT    NOT NULL DEFAULT '',
    address               TEXT    NOT NULL DEFAULT '',
    monthly_amount        REAL    NOT NULL DEFAULT 0,
    status                TEXT    NOT NULL DEFAULT 'active',
    note                  TEXT    NOT NULL DEFAULT '',
    created_at            TEXT    NOT NULL,
    updated_at            TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_widows_name ON widows(widow_name);
CREATE INDEX IF NOT EXISTS idx_widows_cnic ON widows(id_card_number);

CREATE TABLE IF NOT EXISTS stock_movements (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER REFERENCES products(id) ON DELETE CASCADE,
    change_qty REAL    NOT NULL DEFAULT 0,
    balance    REAL    NOT NULL DEFAULT 0,
    type       TEXT    NOT NULL,
    ref        TEXT    NOT NULL DEFAULT '',
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    date       TEXT    NOT NULL,
    note       TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_movements_date ON stock_movements(date);
CREATE INDEX IF NOT EXISTS idx_movements_prod ON stock_movements(product_id);

CREATE TABLE IF NOT EXISTS held_bills (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    label      TEXT    NOT NULL DEFAULT '',
    user_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,
    payload    TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action  TEXT    NOT NULL,
    detail  TEXT    NOT NULL DEFAULT '',
    date    TEXT    NOT NULL
);
"""

# Columns added after version 1.0.0 - applied to existing databases.
MIGRATIONS = [
    ("sale_items", "returned_qty", "REAL NOT NULL DEFAULT 0"),
    ("sales", "returned_total", "REAL NOT NULL DEFAULT 0"),
    ("sales", "widow_id", "INTEGER REFERENCES widows(id)"),
]


# ---------------------------------------------------------------------------
# Init / migrate / seed
# ---------------------------------------------------------------------------
def init_db():
    global _initialised
    with _init_lock:
        if _initialised:
            return
        conn = get_conn()
        conn.executescript(SCHEMA)
        conn.commit()
        _migrate()
        _seed()
        _initialised = True


def _migrate():
    """Add any column that an older database is missing."""
    conn = get_conn()
    for table, column, definition in MIGRATIONS:
        cols = [r["name"] for r in query(f"PRAGMA table_info({table})")]
        if cols and column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            conn.commit()
    # The currency setting is no longer editable - the system is PKR only.
    execute("DELETE FROM settings WHERE key = 'currency'")

    conn.execute("CREATE INDEX IF NOT EXISTS idx_sales_widow ON sales(widow_id)")
    conn.commit()

    # New releases can add permissions. Give every administrator the new keys
    # so that a database created by an older version stays complete.
    for row in query("SELECT id FROM users WHERE role = 'admin'"):
        set_permissions(row["id"], config.PERMISSION_KEYS)


def _seed():
    # Settings
    existing = {r["key"] for r in query("SELECT key FROM settings")}
    for k, v in config.DEFAULT_SETTINGS.items():
        if k not in existing:
            execute("INSERT INTO settings(key, value) VALUES(?,?)", (k, v))

    # Categories
    if not query("SELECT id FROM categories LIMIT 1"):
        for name in ["Grocery", "Bakery", "Dairy", "Beverages", "Snacks",
                     "Frozen Food", "Fruits & Vegetables", "Cleaning",
                     "Personal Care", "Other"]:
            execute("INSERT OR IGNORE INTO categories(name) VALUES(?)", (name,))

    # Default administrator
    if not query("SELECT id FROM users LIMIT 1"):
        uid = execute(
            """INSERT INTO users(username, full_name, phone, password_hash,
                                 role, active, created_at)
               VALUES(?,?,?,?,?,1,?)""",
            (config.DEFAULT_ADMIN_USER, "System Administrator", "",
             hash_password(config.DEFAULT_ADMIN_PASS), "admin", now()),
        )
        set_permissions(uid, config.ROLE_DEFAULTS["admin"])

    # Default supplier / customer
    if not query("SELECT id FROM suppliers LIMIT 1"):
        execute("INSERT INTO suppliers(name) VALUES(?)", ("General Supplier",))
    if not query("SELECT id FROM customers LIMIT 1"):
        execute("INSERT INTO customers(name) VALUES(?)", ("Walk-in Customer",))


# ---------------------------------------------------------------------------
# Settings helpers
# ---------------------------------------------------------------------------
def get_settings():
    data = dict(config.DEFAULT_SETTINGS)
    for row in query("SELECT key, value FROM settings"):
        data[row["key"]] = row["value"]
    # Currency is fixed by the system and cannot be changed by the user.
    data["currency"] = config.CURRENCY
    return data


def get_setting(key, default=""):
    if key == "currency":
        return config.CURRENCY
    row = query("SELECT value FROM settings WHERE key=?", (key,), one=True)
    return row["value"] if row else config.DEFAULT_SETTINGS.get(key, default)


def set_setting(key, value):
    execute(
        "INSERT INTO settings(key, value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)),
    )


# ---------------------------------------------------------------------------
# Permission helpers
# ---------------------------------------------------------------------------
def set_permissions(user_id, perm_keys):
    execute("DELETE FROM user_permissions WHERE user_id=?", (user_id,))
    valid = [k for k in perm_keys if k in config.PERMISSION_KEYS]
    if valid:
        executemany(
            "INSERT OR IGNORE INTO user_permissions(user_id, perm_key) VALUES(?,?)",
            [(user_id, k) for k in valid],
        )


def get_permissions(user_id):
    rows = query("SELECT perm_key FROM user_permissions WHERE user_id=?", (user_id,))
    return [r["perm_key"] for r in rows]


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
def log(user_id, action, detail=""):
    execute(
        "INSERT INTO activity_log(user_id, action, detail, date) VALUES(?,?,?,?)",
        (user_id, action, detail, now()),
    )


def record_movement(product_id, change_qty, mtype, ref="", user_id=None, note="",
                    date=None):
    """Log one change in stock. `date` is only passed when back-dating demo data."""
    row = query("SELECT stock_qty FROM products WHERE id=?", (product_id,), one=True)
    balance = row["stock_qty"] if row else 0
    execute(
        """INSERT INTO stock_movements(product_id, change_qty, balance, type,
                                       ref, user_id, date, note)
           VALUES(?,?,?,?,?,?,?,?)""",
        (product_id, change_qty, balance, mtype, ref, user_id, date or now(), note),
    )


# ---------------------------------------------------------------------------
# Document numbering
# ---------------------------------------------------------------------------
def next_document_no(table, column, prefix_key, fallback="DOC"):
    prefix = get_setting(prefix_key) or fallback
    row = query(f"SELECT COUNT(*) AS c FROM {table}", one=True)
    seq = (row["c"] or 0) + 1
    stamp = datetime.now().strftime("%y%m")
    candidate = f"{prefix}-{stamp}-{seq:05d}"
    while query(f"SELECT id FROM {table} WHERE {column}=?", (candidate,), one=True):
        seq += 1
        candidate = f"{prefix}-{stamp}-{seq:05d}"
    return candidate


def next_invoice_no(table, prefix_key):
    return next_document_no(table, "invoice_no", prefix_key)
