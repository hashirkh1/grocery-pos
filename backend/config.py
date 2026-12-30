"""
Application configuration.

No external libraries are used anywhere in this project - Python's
standard library only.
"""
import os

APP_NAME = "GroceryPOS"
APP_TITLE = "Grocery POS - Point of Sale System"
APP_VERSION = "1.1.0"
APP_VENDOR = "Your Software Company"

# ---- Paths -----------------------------------------------------------------
# On a PC everything sits next to this file. On a phone the program's own
# files are read-only and each app gets its own private folder, so the two
# folders below can be pointed elsewhere without touching the code.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WEB_DIR = os.environ.get("GROCERYPOS_WEB_DIR") or os.path.join(BASE_DIR, "frontend")
DATA_DIR = os.environ.get("GROCERYPOS_DATA_DIR") or os.path.join(BASE_DIR, "data")

DB_PATH = os.path.join(DATA_DIR, "grocerypos.db")
LICENSE_FILE = os.path.join(DATA_DIR, "license.key")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")

# ---- Server ----------------------------------------------------------------
#
# 127.0.0.1 means "this computer only": nothing outside the shop's own machine
# can reach the software, which is what a till wants. Set GROCERYPOS_HOST to
# 0.0.0.0 to let other machines in - the shop's second counter on its own
# Wi-Fi, or a demo put on a server. Do that knowingly: anyone who can reach
# the address can try to sign in.
HOST = os.environ.get("GROCERYPOS_HOST") or "127.0.0.1"

# Hosts hand a program its port in the environment. PORT is what most of them
# use; GROCERYPOS_PORT is ours and wins where both are set.
PORT = int(os.environ.get("GROCERYPOS_PORT") or os.environ.get("PORT") or 8000)

# ---- Security --------------------------------------------------------------
PBKDF2_ITERATIONS = 200_000
SESSION_HOURS = 12
TOKEN_BYTES = 32

# Licensing secret. This belongs to you (the software vendor) only.
# You use it to generate license keys for your customers.
# PRODUCTION: a unique random secret was generated for this build.
# Keep it private, keep a backup of it, and never change it after
# you have issued keys - old keys would stop verifying.
try:
    from .license_secret import SECRET as LICENSE_SECRET
except ImportError:          # no private file yet - fine for trying it out
    LICENSE_SECRET = b"grocerypos-unlicensed-development-build"
# Default administrator created the first time the database is built
DEFAULT_ADMIN_USER = "admin"
DEFAULT_ADMIN_PASS = "admin123"

# ---- Currency ---------------------------------------------------------------
# The system is fixed to Pakistani Rupee.
CURRENCY = "PKR"

# ---- Permission catalogue ---------------------------------------------------
# Each entry: (permission key, section it belongs to, user facing label)
PERMISSIONS = [
    ("dashboard.view",   "Dashboard",       "View the dashboard"),
    ("pos.view",         "POS Sale",        "Open the POS screen"),
    ("pos.sell",         "POS Sale",        "Complete a sale"),
    ("pos.discount",     "POS Sale",        "Give a discount"),
    ("pos.hold",         "POS Sale",        "Hold and resume bills"),
    ("sales.view",       "Sale Invoices",   "View sale invoices"),
    ("sales.delete",     "Sale Invoices",   "Delete a cancelled invoice"),
    ("returns.view",     "Return Invoice",  "View return invoices"),
    ("returns.create",   "Return Invoice",  "Return a full or partial invoice"),
    ("returns.delete",   "Return Invoice",  "Delete a return invoice"),
    ("stock.view",       "Stock",           "View the stock list"),
    ("stock.edit",       "Stock",           "Add and edit products"),
    ("stock.delete",     "Stock",           "Delete products"),
    ("stock.adjust",     "Stock",           "Adjust stock quantity"),
    ("purchase.view",    "Add New Stock",   "View purchase history"),
    ("purchase.add",     "Add New Stock",   "Add new stock (purchase entry)"),
    ("purchase.delete",  "Add New Stock",   "Delete a purchase"),
    ("widows.view",      "Widow List",      "View the widow list"),
    ("widows.manage",    "Widow List",      "Add, edit and delete widows"),
    ("widows.export",    "Widow List",      "Export and print the widow list"),
    ("reports.view",     "Reports",         "View reports"),
    ("reports.export",   "Reports",         "Export and print reports"),
    ("reports.profit",   "Reports",         "View profit and cost figures"),
    ("users.view",       "User Access",     "View the user list"),
    ("users.manage",     "User Access",     "Add, edit and delete users"),
    ("settings.view",    "Settings",        "View shop settings"),
    ("settings.manage",  "Settings",        "Change shop settings"),
    ("backup.manage",    "Settings",        "Create and manage backups"),
]

PERMISSION_KEYS = [p[0] for p in PERMISSIONS]

# Default permissions for each role
ROLE_DEFAULTS = {
    "admin": PERMISSION_KEYS,
    "manager": [
        "dashboard.view", "pos.view", "pos.sell", "pos.discount", "pos.hold",
        "sales.view", "returns.view", "returns.create",
        "stock.view", "stock.edit", "stock.adjust",
        "purchase.view", "purchase.add",
        "widows.view", "widows.manage", "widows.export",
        "reports.view", "reports.export", "reports.profit", "settings.view",
    ],
    "cashier": [
        "dashboard.view", "pos.view", "pos.sell", "pos.hold",
        "sales.view", "returns.view", "stock.view",
    ],
    "stock_keeper": [
        "dashboard.view", "stock.view", "stock.edit", "stock.adjust",
        "purchase.view", "purchase.add", "reports.view",
    ],
}

ROLES = list(ROLE_DEFAULTS.keys())

ROLE_LABELS = {
    "admin": "Administrator",
    "manager": "Manager",
    "cashier": "Cashier",
    "stock_keeper": "Stock Keeper",
}

# ---- Default shop settings --------------------------------------------------
DEFAULT_SETTINGS = {
    "shop_name": "My Grocery Store",
    "shop_address": "Main Bazar, City",
    "shop_phone": "0300-0000000",
    "shop_email": "",
    "shop_website": "www.example.com",
    "shop_ntn": "",
    "default_tax_rate": "0",
    "receipt_footer": "Thank you for shopping with us!",
    "low_stock_alert": "10",
    "invoice_prefix": "INV",
    "purchase_prefix": "PUR",
    "return_prefix": "RET",
    "enable_tax": "0",
    "allow_negative_stock": "0",
}
