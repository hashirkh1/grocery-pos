"""
manage.py - small jobs you run from the terminal (or from VS Code -> Run Task).

    python tools/manage.py status    what is in the shop right now
    python tools/manage.py demo      fill it with demo data for a demonstration
    python tools/manage.py reset     delete everything and start clean
    python tools/manage.py backup    copy the database into data/backups/
"""
import os
import shutil
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import config, database as db, demodata   # noqa: E402


def _money(value):
    return f"PKR {value:,.2f}"


def status():
    db.init_db()
    one = lambda sql: db.query(sql, one=True)        # noqa: E731
    settings = db.get_settings()

    print()
    print(f"  {config.APP_NAME} {config.APP_VERSION}")
    print(f"  Shop     : {settings.get('shop_name')}")
    print(f"  Database : {config.DB_PATH}")
    print()
    rows = [
        ("Users",           one("SELECT COUNT(*) c FROM users")["c"]),
        ("Products",        one("SELECT COUNT(*) c FROM products")["c"]),
        ("Out of stock",    one("SELECT COUNT(*) c FROM products "
                                "WHERE stock_qty <= 0")["c"]),
        ("Low stock",       one("SELECT COUNT(*) c FROM products "
                                "WHERE stock_qty > 0 "
                                "AND stock_qty <= low_stock_alert")["c"]),
        ("Suppliers",       one("SELECT COUNT(*) c FROM suppliers")["c"]),
        ("Customers",       one("SELECT COUNT(*) c FROM customers")["c"]),
        ("Widows",          one("SELECT COUNT(*) c FROM widows")["c"]),
        ("Sales",           one("SELECT COUNT(*) c FROM sales")["c"]),
        ("Returns",         one("SELECT COUNT(*) c FROM returns")["c"]),
        ("Purchases",       one("SELECT COUNT(*) c FROM purchases")["c"]),
    ]
    for label, value in rows:
        print(f"  {label:<16} {value:>10,}")

    total = one("SELECT COALESCE(SUM(total - returned_total), 0) v FROM sales "
                "WHERE status <> 'cancelled'")["v"]
    stock = one("SELECT COALESCE(SUM(stock_qty * sale_price), 0) v "
                "FROM products WHERE active = 1")["v"]
    span = one("SELECT MIN(date) a, MAX(date) b FROM sales")
    print()
    print(f"  {'Net sale':<16} {_money(total):>18}")
    print(f"  {'Stock (retail)':<16} {_money(stock):>18}")
    if span and span["a"]:
        print(f"  {'Sales from':<16} {span['a'][:10]} to {span['b'][:10]}")
    print()


def demo():
    db.init_db()
    sales = db.query("SELECT COUNT(*) c FROM sales", one=True)["c"]
    if sales:
        print(f"\n  This shop already has {sales:,} sales in it.")
        print("  Demo data is only meant for an empty shop.")
        print("  Run:  python tools/manage.py reset    first.\n")
        return 1

    admin = db.query("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1",
                     one=True)
    print("\n  Building the demo shop, please wait...")
    counts = demodata.build(admin["id"] if admin else 1)
    print()
    for key, value in counts.items():
        print(f"  {key.replace('_', ' ').title():<16} {value:>8,}")
    print()
    print("  Staff logins:  manager / Manager@123")
    print("                 cashier1 / Cashier@123")
    print("                 cashier2 / Cashier@123")
    print("                 storekeep / Store@123")
    print()
    return 0


def reset():
    print(f"\n  This deletes EVERYTHING in {config.DB_PATH}")
    print("  (products, sales, users, settings - the lot).")
    answer = input("  Type  yes  to go ahead: ").strip().lower()
    if answer != "yes":
        print("  Nothing was deleted.\n")
        return 1

    db.close()
    removed = 0
    for suffix in ("", "-wal", "-shm"):
        path = config.DB_PATH + suffix
        if os.path.exists(path):
            os.remove(path)
            removed += 1
    print(f"\n  Done - {removed} file(s) removed.")
    print("  The next start creates a clean shop (admin / admin123).\n")
    return 0


def backup():
    db.init_db()
    folder = os.path.join(config.DATA_DIR, "backups")
    os.makedirs(folder, exist_ok=True)
    name = f"grocerypos-{datetime.now():%Y%m%d-%H%M%S}.db"
    target = os.path.join(folder, name)
    db.get_conn().execute("PRAGMA wal_checkpoint(FULL)")
    shutil.copy2(config.DB_PATH, target)
    size = os.path.getsize(target) / 1024
    print(f"\n  Backup saved: {target}  ({size:,.0f} KB)\n")
    return 0


COMMANDS = {"status": status, "demo": demo, "reset": reset, "backup": backup}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        return 1
    return COMMANDS[sys.argv[1]]() or 0


if __name__ == "__main__":
    sys.exit(main())
