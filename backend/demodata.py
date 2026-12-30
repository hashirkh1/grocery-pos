"""
demodata.py - Sample data for demonstrating the software.

Builds a shop that looks like it has been trading for two months: staff,
suppliers, customers, stock, purchases, daily sales, a few returns and the
monthly grocery given to the widows on the list.

Nothing here is used while the shop is running for real. Deleting
data/grocerypos.db puts the software back to factory defaults.
"""
import random
from datetime import datetime, timedelta

from . import config, database as db
from .security import hash_password

DAYS = 60                 # how much trading history to build
SHOP_OPENS = 9            # 9 am
SHOP_CLOSES = 21          # 9 pm

# ---------------------------------------------------------------------------
# The sample shop
# ---------------------------------------------------------------------------
PRODUCTS = [
    # barcode,       name,                 category,  unit,  cost, sale, keep
    ("8964000101011", "Sugar 1kg",            "Grocery",  "kg",   130,  148, 60),
    ("8964000101028", "Flour (Atta) 10kg",    "Grocery",  "bag", 1150, 1280, 25),
    ("8964000101035", "Basmati Rice 5kg",     "Grocery",  "bag", 1600, 1790, 18),
    ("8964000101042", "Cooking Oil 5L",       "Grocery",  "ltr", 2250, 2450, 20),
    ("8964000101059", "Red Chilli Powder",    "Grocery",  "pcs",  160,  195, 40),
    ("8964000101066", "Salt 800g",            "Grocery",  "pcs",   35,   50, 80),
    ("8964000101073", "Lentils (Daal Masoor)", "Grocery", "kg",   210,  250, 45),
    ("8964000101080", "Chickpeas (Chana)",    "Grocery",  "kg",   240,  290, 35),
    ("8964000102018", "White Bread",          "Bakery",   "pcs",   95,  120, 30),
    ("8964000102025", "Rusk Pack",            "Bakery",   "pcs",  150,  180, 22),
    ("8964000102032", "Bun Pack",             "Bakery",   "pcs",   80,  100, 26),
    ("8964000103015", "Fresh Milk 1L",        "Dairy",    "ltr",  180,  210, 45),
    ("8964000103022", "Yogurt 500g",          "Dairy",    "pcs",   95,  120, 25),
    ("8964000103039", "Butter 200g",          "Dairy",    "pcs",  320,  380, 12),
    ("8964000103046", "Eggs (Dozen)",         "Dairy",    "dozen", 300, 360, 30),
    ("8964000104012", "Cola 1.5L",            "Beverages", "pcs",  130, 160, 48),
    ("8964000104029", "Mineral Water 1.5L",   "Beverages", "pcs",   50,  70, 70),
    ("8964000104036", "Tea Pack 475g",        "Beverages", "pcs", 1050, 1180, 15),
    ("8964000104043", "Juice 1L",             "Beverages", "pcs",  180,  220, 28),
    ("8964000105019", "Potato Chips 60g",     "Snacks",   "pcs",   45,   60, 90),
    ("8964000105026", "Biscuits Family Pack", "Snacks",   "pcs",  110,  140, 55),
    ("8964000105033", "Chocolate Bar",        "Snacks",   "pcs",   90,  120, 65),
    ("8964000106016", "Frozen Peas 1kg",      "Frozen Food", "kg", 280,  340,  8),
    ("8964000106023", "Chicken Nuggets 500g", "Frozen Food", "pcs", 520, 620, 10),
    ("8964000107013", "Potato",               "Fruits & Vegetables", "kg", 60,  85, 100),
    ("8964000107020", "Onion",                "Fruits & Vegetables", "kg", 90, 120,  85),
    ("8964000107037", "Banana",               "Fruits & Vegetables", "dozen", 150, 190, 20),
    ("8964000107044", "Tomato",               "Fruits & Vegetables", "kg", 70, 100,  60),
    ("8964000108010", "Dish Wash Liquid",     "Cleaning", "pcs",  210,  260, 18),
    ("8964000108027", "Detergent Powder 1kg", "Cleaning", "kg",   330,  390, 24),
    ("8964000108034", "Floor Cleaner 1L",     "Cleaning", "ltr",  260,  320, 16),
    ("8964000109017", "Shampoo 200ml",        "Personal Care", "pcs", 395, 460, 14),
    ("8964000109024", "Bath Soap",            "Personal Care", "pcs", 130, 165, 60),
    ("8964000109031", "Toothpaste 100g",      "Personal Care", "pcs", 225, 270,  9),
    ("8964000109048", "Hand Wash 250ml",      "Personal Care", "pcs", 240, 295, 20),
]

# Items a grocery shop sells every day get picked far more often.
FAST_MOVING = {
    "Fresh Milk 1L", "White Bread", "Sugar 1kg", "Eggs (Dozen)", "Potato",
    "Onion", "Tomato", "Mineral Water 1.5L", "Banana", "Salt 800g",
    "Potato Chips 60g", "Biscuits Family Pack", "Yogurt 500g", "Bun Pack",
}

SUPPLIERS = [
    ("Al-Noor Wholesale Traders", "0300-4455667", "Shop 14, Ghalla Mandi, Lahore"),
    ("Shaheen Distributors",      "0321-7788990", "Plot 22, Industrial Area"),
    ("Fresh Valley Suppliers",    "0333-1122334", "Sabzi Mandi, Badami Bagh"),
    ("Metro Dairy & Bakery",      "0345-5566778", "Street 6, Model Town"),
    ("Clean Home Products",       "0312-9900112", "Hall Road Market"),
]

CUSTOMERS = [
    ("Muhammad Ashraf", "0300-1112223", "House 45, Block B"),
    ("Fatima Noor",     "0321-3334445", "Flat 7, Green Apartments"),
    ("Imran Haider",    "0333-5556667", "House 9, Street 2"),
    ("Saima Riaz",      "0345-7778889", "Mohalla Noor Pura"),
    ("Abdul Rehman",    "0301-9990001", "Near Jamia Masjid"),
    ("Kashif Mahmood",  "0315-2223334", "House 88, Phase 3"),
    ("Hina Tariq",      "0308-4445556", "Street 11, Gulberg"),
    ("Bilal Ahmed",     "0322-6667778", "Shop 3, Main Market"),
]

STAFF = [
    ("manager",  "Manager@123",  "Tariq Mehmood",  "manager",      "0300-1234501"),
    ("cashier1", "Cashier@123",  "Usman Ali",      "cashier",      "0300-1234502"),
    ("cashier2", "Cashier@123",  "Sana Javed",     "cashier",      "0300-1234503"),
    ("storekeep", "Store@123",   "Rashid Iqbal",   "stock_keeper", "0300-1234504"),
]

WIDOWS = [
    ("Ameena Bibi",     "35201-1234567-2", "HC-2024-0101", "0301-1234567",
     "House 12, Street 4, Main Bazar", 5000),
    ("Zubaida Begum",   "35202-2345678-4", "HC-2024-0147", "0302-2345678",
     "Mohalla Islampura, Near Jamia Masjid", 4000),
    ("Rukhsana Kausar", "35203-3456789-6", "HC-2024-0192", "0303-3456789",
     "Chak No. 7, Village Road", 6000),
    ("Shamim Akhtar",   "35204-4567890-8", "HC-2024-0233", "0304-4567890",
     "Gali No. 3, New Colony", 3500),
    ("Nasreen Bibi",    "35205-5678901-1", "HC-2024-0310", "0305-5678901",
     "Street 9, Rehman Town", 4500),
    ("Parveen Akhtar",  "35206-6789012-3", "HC-2024-0355", "0306-6789012",
     "House 3, Qadri Colony", 5500),
    ("Kaneez Fatima",   "35207-7890123-5", "HC-2024-0401", "0307-7890123",
     "Street 2, Shadman Town", 3000),
]

PAYMENTS = (["cash"] * 11 + ["card"] * 3 + ["easypaisa"] * 3 +
            ["jazzcash"] * 2 + ["bank"] + ["credit"])

RETURN_REASONS = ["Damaged item", "Wrong item", "Expired product",
                  "Customer changed mind", "Quality issue"]


# ---------------------------------------------------------------------------
def _stamp(day, hour=None, minute=None):
    """A timestamp inside shop hours on the given day, never in the future."""
    now = datetime.now()
    last = SHOP_CLOSES - 1
    if day.date() == now.date():            # today has only got so far
        last = min(last, max(SHOP_OPENS, now.hour))
    h = hour if hour is not None else random.randint(SHOP_OPENS, last)
    h = min(h, last) if day.date() == now.date() else h
    m = minute if minute is not None else random.randint(0, 59)
    when = day.replace(hour=h, minute=m, second=random.randint(0, 59),
                       microsecond=0)
    if when > now:
        when = now.replace(second=max(0, now.second - random.randint(0, 50)),
                           microsecond=0)
    return when.strftime("%Y-%m-%d %H:%M:%S")


def _doc_no(prefix, when, seq):
    return f"{prefix}-{when.strftime('%y%m')}-{seq:05d}"


def _r2(value):
    return round(value + 0.0, 2)


# ---------------------------------------------------------------------------
def build(user_id, days=DAYS, seed=20261226):
    """Fill an empty database with a trading history. Returns a count summary."""
    random.seed(seed)
    today = datetime.now().replace(microsecond=0)
    start = today - timedelta(days=days - 1)

    cats = {r["name"]: r["id"] for r in db.query("SELECT id, name FROM categories")}
    counts = dict(products=0, suppliers=0, customers=0, staff=0, widows=0,
                  purchases=0, sales=0, returns=0, widow_bills=0)

    # ---- staff -------------------------------------------------------------
    staff_ids = [user_id]
    for username, password, full_name, role, phone in STAFF:
        if db.query("SELECT id FROM users WHERE username=?", (username,), one=True):
            continue
        uid = db.execute(
            """INSERT INTO users(username, password_hash, full_name, role, phone,
                                 active, created_at)
               VALUES(?,?,?,?,?,1,?)""",
            (username, hash_password(password), full_name, role, phone,
             _stamp(start, 8, 0)),
        )
        db.set_permissions(uid, config.ROLE_DEFAULTS.get(role, []))
        staff_ids.append(uid)
        counts["staff"] += 1
    if len(staff_ids) == 1:
        staff_ids += [r["id"] for r in
                      db.query("SELECT id FROM users WHERE active=1")]
    cashiers = [r["id"] for r in db.query(
        "SELECT id FROM users WHERE active = 1 AND role IN ('admin','manager',"
        "'cashier')")] or staff_ids

    # ---- suppliers and customers ------------------------------------------
    supplier_ids = []
    for name, phone, address in SUPPLIERS:
        row = db.query("SELECT id FROM suppliers WHERE name=?", (name,), one=True)
        if row:
            supplier_ids.append(row["id"])
            continue
        supplier_ids.append(db.execute(
            "INSERT INTO suppliers(name, phone, address, balance) VALUES(?,?,?,0)",
            (name, phone, address)))
        counts["suppliers"] += 1

    for name, phone, address in CUSTOMERS:
        if db.query("SELECT id FROM customers WHERE phone=?", (phone,), one=True):
            continue
        db.execute(
            "INSERT INTO customers(name, phone, address, balance) VALUES(?,?,?,0)",
            (name, phone, address))
        counts["customers"] += 1

    # ---- widows ------------------------------------------------------------
    widow_ids = []
    for name, cnic, hospital, phone, address, amount in WIDOWS:
        row = db.query("SELECT id FROM widows WHERE id_card_number=?",
                       (cnic,), one=True)
        if row:
            widow_ids.append((row["id"], name, amount))
            continue
        wid = db.execute(
            """INSERT INTO widows(widow_name, id_card_number, hospital_copy_number,
                                  phone, address, monthly_amount, status, note,
                                  created_at, updated_at)
               VALUES(?,?,?,?,?,?,'active','Demo record',?,?)""",
            (name, cnic, hospital, phone, address, amount,
             _stamp(start, 10, 0), _stamp(start, 10, 0)))
        widow_ids.append((wid, name, amount))
        counts["widows"] += 1

    # ---- opening stock -----------------------------------------------------
    # The whole opening count is one moment, so the ledger does not jump about.
    opened_at = start.replace(hour=8, minute=30, second=0,
                              microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
    products = []
    for barcode, name, cat, unit, cost, sale, keep in PRODUCTS:
        opening = keep * (5 if name in FAST_MOVING else 3)
        row = db.query("SELECT id FROM products WHERE barcode=?", (barcode,), one=True)
        if row:
            # The product is already on file, which happens when demo data is
            # forced on to a shop that has traded. Give it the same opening
            # count anyway, dated with the rest: without it the weeks of demo
            # selling that follow would have no stock behind them and the
            # ledger would read as though goods were sold out of thin air.
            db.execute("UPDATE products SET stock_qty = stock_qty + ? WHERE id=?",
                       (opening, row["id"]))
            db.record_movement(row["id"], opening, "opening", "", user_id,
                               "Opening stock", date=opened_at)
            products.append(dict(id=row["id"], name=name, unit=unit,
                                 cost=cost, sale=sale, keep=keep))
            continue
        pid = db.execute(
            """INSERT INTO products(barcode, name, category_id, unit, cost_price,
                                    sale_price, stock_qty, low_stock_alert, tax_rate,
                                    expiry_date, active, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?,?,0,'',1,?,?)""",
            (barcode, name, cats.get(cat), unit, cost, sale, opening,
             max(5, keep // 5), opened_at, opened_at))
        db.record_movement(pid, opening, "opening", "", user_id,
                           "Opening stock", date=opened_at)
        products.append(dict(id=pid, name=name, unit=unit, cost=cost, sale=sale,
                             keep=keep))
        counts["products"] += 1

    # Items that are picked more often in a bill
    basket = []
    for p in products:
        basket.extend([p] * (6 if p["name"] in FAST_MOVING else 2))

    # ---- helpers that write one document -----------------------------------
    def stock_of(pid):
        row = db.query("SELECT stock_qty FROM products WHERE id=?", (pid,), one=True)
        return row["stock_qty"] if row else 0

    def _carry_on_from(table, column):
        """Pick up the numbering where the shop left off.

        Demo data is normally added to an empty database, but it can be forced
        on to a shop that already has documents. Starting again at 1 would
        collide with the numbers already issued, so carry on from the highest
        one used in each month.
        """
        seq = {}
        for row in db.query(f"SELECT {column} AS no FROM {table}"):
            parts = str(row["no"] or "").split("-")
            if len(parts) < 3:
                continue
            month, tail = parts[-2], parts[-1]
            if month.isdigit() and tail.isdigit():
                seq[month] = max(seq.get(month, 0), int(tail))
        return seq

    sale_seq = _carry_on_from("sales", "invoice_no")
    ret_seq = _carry_on_from("returns", "return_no")
    pur_seq = _carry_on_from("purchases", "invoice_no")

    def write_sale(when, lines, cashier, customer_name, customer_phone="",
                   bill_discount=0.0, widow_id=None, method=None, at=None):
        """Insert one complete sale. `lines` is [(product, qty), ...]."""
        subtotal = cost_total = 0.0
        rows = []
        for product, qty in lines:
            if stock_of(product["id"]) < qty:
                continue
            total = _r2(product["sale"] * qty)
            subtotal += total
            cost_total += product["cost"] * qty
            rows.append((product, qty, total))
        if not rows:
            return None

        subtotal = _r2(subtotal)
        bill_discount = _r2(min(bill_discount, subtotal))
        total = _r2(subtotal - bill_discount)
        paid = total if method == "credit" else _r2(
            total + random.choice([0, 0, 0, 10, 50, 100, 200]))
        key = when.strftime("%y%m")
        sale_seq[key] = sale_seq.get(key, 0) + 1
        stamp = at or _stamp(when)

        sale_id = db.execute(
            """INSERT INTO sales(invoice_no, user_id, customer_name, customer_phone,
                                 date, created_at, subtotal, discount, tax, total,
                                 cost_total, paid, change_amount, payment_method,
                                 status, returned_total, note, widow_id)
               VALUES(?,?,?,?,?,?,?,?,0,?,?,?,?,?,'completed',0,'',?)""",
            (_doc_no(db.get_setting("invoice_prefix") or "INV", when, sale_seq[key]),
             cashier, customer_name, customer_phone, stamp, stamp,
             subtotal, bill_discount, total, _r2(cost_total), paid,
             _r2(paid - total), method or random.choice(PAYMENTS), widow_id))

        for product, qty, line_total in rows:
            db.execute(
                """INSERT INTO sale_items(sale_id, product_id, product_name, qty,
                                          price, cost_price, discount, total,
                                          returned_qty)
                   VALUES(?,?,?,?,?,?,0,?,0)""",
                (sale_id, product["id"], product["name"], qty,
                 product["sale"], product["cost"], line_total))
            db.execute("UPDATE products SET stock_qty = stock_qty - ? WHERE id=?",
                       (qty, product["id"]))
            db.record_movement(product["id"], -qty, "sale", str(sale_id),
                               cashier, "Sale", date=stamp)
        counts["sales"] += 1
        return sale_id

    def write_purchase(when, supplier_id, picks, cashier, at=None):
        subtotal = 0.0
        rows = []
        for product in picks:
            qty = random.choice([12, 24, 30, 40, 50, 60])
            line = _r2(product["cost"] * qty)
            subtotal += line
            rows.append((product, qty, line))
        subtotal = _r2(subtotal)
        discount = _r2(subtotal * random.choice([0, 0, 0.01, 0.02]))
        total = _r2(subtotal - discount)
        paid = total if random.random() < 0.7 else _r2(total * 0.6)
        key = when.strftime("%y%m")
        pur_seq[key] = pur_seq.get(key, 0) + 1
        stamp = at or _stamp(when, random.randint(9, 12))

        pid = db.execute(
            """INSERT INTO purchases(invoice_no, supplier_id, user_id, date,
                                     created_at, subtotal, discount, total, paid, note)
               VALUES(?,?,?,?,?,?,?,?,?,'Demo purchase')""",
            (_doc_no(db.get_setting("purchase_prefix") or "PUR", when, pur_seq[key]),
             supplier_id, cashier, stamp, stamp, subtotal, discount, total, paid))
        for product, qty, line in rows:
            db.execute(
                """INSERT INTO purchase_items(purchase_id, product_id, product_name,
                                              qty, cost_price, sale_price, total,
                                              expiry_date, batch_no)
                   VALUES(?,?,?,?,?,?,?,'','')""",
                (pid, product["id"], product["name"], qty,
                 product["cost"], product["sale"], line))
            db.execute("UPDATE products SET stock_qty = stock_qty + ? WHERE id=?",
                       (qty, product["id"]))
            db.record_movement(product["id"], qty, "purchase", str(pid),
                               cashier, "Purchase", date=stamp)
        if paid < total:
            db.execute("UPDATE suppliers SET balance = balance + ? WHERE id=?",
                       (_r2(total - paid), supplier_id))
        counts["purchases"] += 1

    def write_return(sale_id, when, cashier, at=None):
        """Return one or two lines of an earlier bill."""
        sale = db.query("SELECT * FROM sales WHERE id=?", (sale_id,), one=True)
        items = db.query("SELECT * FROM sale_items WHERE sale_id=?", (sale_id,))
        if not sale or not items:
            return
        picks = random.sample(items, min(len(items), random.choice([1, 1, 2])))
        subtotal = cost_total = 0.0
        rows = []
        for item in picks:
            qty = 1 if item["qty"] <= 1 else random.randint(1, int(item["qty"]))
            rate = item["total"] / item["qty"] if item["qty"] else 0
            line = _r2(rate * qty)
            subtotal += line
            cost_total += item["cost_price"] * qty
            rows.append((item, qty, line))
        if subtotal <= 0:
            return

        subtotal = _r2(subtotal)
        share = subtotal / sale["subtotal"] if sale["subtotal"] else 0
        discount_share = _r2(sale["discount"] * share)
        refund = _r2(subtotal - discount_share)
        key = when.strftime("%y%m")
        ret_seq[key] = ret_seq.get(key, 0) + 1
        stamp = at or _stamp(when)

        rid = db.execute(
            """INSERT INTO returns(return_no, sale_id, invoice_no, user_id,
                                   customer_name, date, created_at, return_type,
                                   subtotal, discount, tax, total, cost_total,
                                   refund_method, reason, note)
               VALUES(?,?,?,?,?,?,?,'partial',?,?,0,?,?,'cash',?,'')""",
            (_doc_no(db.get_setting("return_prefix") or "RET", when, ret_seq[key]),
             sale_id, sale["invoice_no"], cashier, sale["customer_name"],
             stamp, stamp, subtotal, discount_share, refund, _r2(cost_total),
             random.choice(RETURN_REASONS)))

        for item, qty, line in rows:
            db.execute(
                """INSERT INTO return_items(return_id, sale_item_id, product_id,
                                            product_name, qty, price, cost_price, total)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (rid, item["id"], item["product_id"], item["product_name"], qty,
                 item["price"], item["cost_price"], line))
            db.execute("UPDATE sale_items SET returned_qty = returned_qty + ? "
                       "WHERE id=?", (qty, item["id"]))
            if item["product_id"]:
                db.execute("UPDATE products SET stock_qty = stock_qty + ? WHERE id=?",
                           (qty, item["product_id"]))
                db.record_movement(item["product_id"], qty, "return", str(rid),
                                   cashier, "Return", date=stamp)

        returned = _r2(sale["returned_total"] + refund)
        status = "returned" if returned >= sale["total"] - 0.01 else "partial_return"
        db.execute("UPDATE sales SET returned_total=?, status=? WHERE id=?",
                   (returned, status, sale_id))
        counts["returns"] += 1

    # ---- the trading history ----------------------------------------------
    sale_ids = []
    brought_back = set()
    customer_names = [c[0] for c in CUSTOMERS]
    widow_done = {}            # (widow_id, "YYYY-MM") -> amount given so far

    for offset in range(days):
        day = start + timedelta(days=offset)
        weekday = day.weekday()                       # 0 = Monday
        busy = 1.35 if weekday in (4, 5, 6) else 1.0  # Fri / Sat / Sun
        bills = int(random.randint(7, 16) * busy)
        if offset == days - 1:                        # today is still going on
            bills = max(3, bills // 2)

        # Everything that happens on this day is collected first, given a
        # time, then written in time order - the way a real till fills up.
        # Without this the ledger would show 12:40 before 12:17.
        todays_work = []

        # a delivery every few days
        if offset % 6 == 2:
            supplier = random.choice(supplier_ids)
            picks = random.sample(products, random.randint(4, 8))
            keeper = random.choice(staff_ids)
            todays_work.append((
                _stamp(day, random.randint(9, 12)),
                lambda at, s=supplier, pk=picks, k=keeper:
                    write_purchase(day, s, pk, k, at=at)))

        for _ in range(bills):
            lines = []
            for product in random.sample(basket, random.randint(1, 6)):
                if any(p["id"] == product["id"] for p, _ in lines):
                    continue
                qty = random.choice([1, 1, 1, 2, 2, 3])
                lines.append((product, qty))
            if not lines:
                continue
            discount = 0.0
            if random.random() < 0.18:
                discount = random.choice([20, 50, 50, 100, 150])
            name = (random.choice(customer_names) if random.random() < 0.35
                    else "Walk-in Customer")
            todays_work.append((
                _stamp(day),
                lambda at, ln=lines, c=random.choice(cashiers), n=name,
                       d=discount: write_sale(day, ln, c, n,
                                              bill_discount=d, at=at)))

        # the monthly grocery for the widows, given in the first half of a month
        if day.day in (3, 4, 5, 6, 7):
            for wid, wname, amount in widow_ids:
                key = (wid, day.strftime("%Y-%m"))
                if widow_done.get(key):
                    continue
                if random.random() < 0.45:
                    continue
                target = amount * random.uniform(0.55, 0.95)
                lines, running = [], 0.0
                for product in random.sample(products, len(products)):
                    if running >= target:
                        break
                    qty = random.choice([1, 2, 2, 3])
                    if running + product["sale"] * qty > amount:
                        continue
                    lines.append((product, qty))
                    running += product["sale"] * qty
                if not lines:
                    continue
                widow_done[key] = running
                todays_work.append((
                    _stamp(day),
                    lambda at, ln=lines, c=random.choice(cashiers), n=wname,
                           w=wid: write_sale(day, ln, c, n, widow_id=w,
                                             method="cash", at=at),
                    True))

        # now write the day in the order it actually happened
        todays_work.sort(key=lambda job: job[0])
        last_at = _stamp(day, SHOP_OPENS, 0)
        for job in todays_work:
            at, run = job[0], job[1]
            is_widow_bill = len(job) > 2 and job[2]
            sid = run(at)
            last_at = max(last_at, at)
            if sid:
                sale_ids.append((sid, day))
                if is_widow_bill:
                    counts["widow_bills"] += 1

        # Someone brings something back, a day or two after buying it. This is
        # done at the close of the day so it lands after the bill it undoes.
        if random.random() < 0.45:
            recent = [s for s, d in sale_ids
                      if 0 <= (day - d).days <= 2 and s not in brought_back]
            if recent:
                sid = random.choice(recent)
                brought_back.add(sid)
                write_return(sid, day, random.choice(cashiers), at=last_at)

    # ---- a restocking delivery, so the shelves are not left bare -----------
    # A few items are left off the delivery so the low-stock alerts and the
    # "out of stock" figures have something real to show. They are the ones
    # trading has already run down the most, so almost nothing has to be
    # written off at the end - a shop does not lose crates of goods overnight.
    def how_low(product):
        alert = db.query("SELECT low_stock_alert FROM products WHERE id=?",
                         (product["id"],), one=True)["low_stock_alert"] or 1
        return stock_of(product["id"]) / float(alert)

    leave_low = sorted(products, key=how_low)[:7]
    run_out = leave_low[:2]                 # these the supplier could not send
    run_low = leave_low[2:]                 # these came only in part
    leave_low_ids = {p["id"] for p in leave_low}
    short = [p for p in products
             if stock_of(p["id"]) < p["keep"] and p["id"] not in leave_low_ids]
    if short:
        # It arrived just now: that keeps it last in the stock ledger.
        when = today
        for chunk in (short[i:i + 8] for i in range(0, len(short), 8)):
            subtotal = 0.0
            rows = []
            for product in chunk:
                qty = max(10, int(product["keep"] * 1.5 - stock_of(product["id"])))
                line = _r2(product["cost"] * qty)
                subtotal += line
                rows.append((product, qty, line))
            subtotal = _r2(subtotal)
            key = when.strftime("%y%m")
            pur_seq[key] = pur_seq.get(key, 0) + 1
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            pid = db.execute(
                """INSERT INTO purchases(invoice_no, supplier_id, user_id, date,
                                         created_at, subtotal, discount, total,
                                         paid, note)
                   VALUES(?,?,?,?,?,?,0,?,?,'Restocking delivery')""",
                (_doc_no(db.get_setting("purchase_prefix") or "PUR", when,
                         pur_seq[key]),
                 random.choice(supplier_ids), random.choice(staff_ids), stamp,
                 stamp, subtotal, subtotal, subtotal))
            for product, qty, line in rows:
                db.execute(
                    """INSERT INTO purchase_items(purchase_id, product_id,
                                                  product_name, qty, cost_price,
                                                  sale_price, total, expiry_date,
                                                  batch_no)
                       VALUES(?,?,?,?,?,?,?,'','')""",
                    (pid, product["id"], product["name"], qty,
                     product["cost"], product["sale"], line))
                db.execute("UPDATE products SET stock_qty = stock_qty + ? "
                           "WHERE id=?", (qty, product["id"]))
                db.record_movement(product["id"], qty, "purchase", str(pid),
                                   user_id, "Restocking delivery", date=stamp)
            counts["purchases"] += 1

    # Five items are left running low and two have run out, so the low-stock
    # alerts, the reorder list and the stock report all have something to show.
    # The five that are merely low came in part with the delivery; the two that
    # are empty the supplier could not send at all. Nothing is written off.
    part = [(p, max(1, int(db.query(
                 "SELECT low_stock_alert FROM products WHERE id=?",
                 (p["id"],), one=True)["low_stock_alert"]
             * random.uniform(.25, .75))) - int(stock_of(p["id"])))
            for p in run_low]
    part = [(p, qty) for p, qty in part if qty > 0]
    if part:
        when = today
        subtotal = _r2(sum(p["cost"] * qty for p, qty in part))
        key = when.strftime("%y%m")
        pur_seq[key] = pur_seq.get(key, 0) + 1
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pid = db.execute(
            """INSERT INTO purchases(invoice_no, supplier_id, user_id, date,
                                     created_at, subtotal, discount, total,
                                     paid, note)
               VALUES(?,?,?,?,?,?,0,?,?,'Part delivery - rest to follow')""",
            (_doc_no(db.get_setting("purchase_prefix") or "PUR", when,
                     pur_seq[key]),
             random.choice(supplier_ids), random.choice(staff_ids), stamp,
             stamp, subtotal, subtotal, subtotal))
        for product, qty in part:
            line = _r2(product["cost"] * qty)
            db.execute(
                """INSERT INTO purchase_items(purchase_id, product_id,
                                              product_name, qty, cost_price,
                                              sale_price, total, expiry_date,
                                              batch_no)
                   VALUES(?,?,?,?,?,?,?,'','')""",
                (pid, product["id"], product["name"], qty,
                 product["cost"], product["sale"], line))
            db.execute("UPDATE products SET stock_qty = stock_qty + ? WHERE id=?",
                       (qty, product["id"]))
            db.record_movement(product["id"], qty, "purchase", str(pid),
                               user_id, "Part delivery", date=stamp)
        counts["purchases"] += 1

    db.log(user_id, "demo_data",
           f"{counts['sales']} sales, {counts['products']} products over {days} days")
    return counts
