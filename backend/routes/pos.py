"""POS Sale endpoints - product lookup, checkout, invoices and held bills."""
import json

from .. import auth, database as db
from ..router import ApiError, route
from .widows import current_month, decorate, monthly_usage

PAYMENT_METHODS = ("cash", "card", "easypaisa", "jazzcash", "bank", "credit")

# Any sale that still counts towards turnover. Returns are subtracted
# separately through sales.returned_total.
LIVE_SALES = "s.status <> 'cancelled'"


# ---------------------------------------------------------------------------
# Product lookup for the POS screen
# ---------------------------------------------------------------------------
@route("GET", "/data/pos/products", perm="pos.view")
def pos_products(ctx):
    term = ctx.str_("q")
    category = ctx.int_("category_id", 0)
    limit = min(ctx.int_("limit", 100), 500)

    sql = """SELECT p.id, p.barcode, p.name, p.unit, p.sale_price, p.cost_price,
                    p.stock_qty, p.tax_rate, p.low_stock_alert,
                    COALESCE(c.name,'') AS category
             FROM products p LEFT JOIN categories c ON c.id = p.category_id
             WHERE p.active = 1"""
    params = []
    if term:
        sql += " AND (p.name LIKE ? OR p.barcode LIKE ?)"
        params += [f"%{term}%", f"%{term}%"]
    if category:
        sql += " AND p.category_id = ?"
        params.append(category)
    sql += " ORDER BY (p.stock_qty > 0) DESC, p.name ASC LIMIT ?"
    params.append(limit)
    return {"products": db.query(sql, tuple(params))}


@route("GET", "/data/pos/scan", perm="pos.view")
def pos_scan(ctx):
    """Exact match for a barcode scanner."""
    code = ctx.str_("barcode")
    if not code:
        raise ApiError("The barcode is empty.")
    row = db.query(
        """SELECT id, barcode, name, unit, sale_price, cost_price, stock_qty, tax_rate
           FROM products WHERE active=1 AND (barcode = ? OR name = ?) LIMIT 1""",
        (code, code), one=True,
    )
    if not row:
        raise ApiError(f"No product found for '{code}'.", 404)
    return {"product": row}


@route("GET", "/data/pos/widows", perm="pos.view")
def pos_widows(ctx):
    """Active widows, with the allowance each one has left this month."""
    month = current_month()
    usage = monthly_usage(month)
    rows = db.query(
        "SELECT id, widow_name, id_card_number, phone, monthly_amount "
        "FROM widows WHERE status = 'active' ORDER BY widow_name"
    )
    for row in rows:
        decorate(row, usage, month)
    return {"widows": rows, "month": month}


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
@route("POST", "/data/pos/checkout", perm="pos.sell")
def checkout(ctx):
    items = ctx.get("items") or []
    if not isinstance(items, list) or not items:
        raise ApiError("The cart is empty. Add some products first.")

    settings = db.get_settings()
    allow_negative = settings.get("allow_negative_stock", "0") == "1"

    bill_discount = max(0.0, ctx.num("discount", 0))
    tax_percent = max(0.0, ctx.num("tax_percent", 0))
    paid = ctx.num("paid", 0)
    method = ctx.str_("payment_method", "cash") or "cash"
    if method not in PAYMENT_METHODS:
        method = "cash"
    customer_name = ctx.str_("customer_name") or "Walk-in Customer"
    customer_phone = ctx.str_("customer_phone")
    note = ctx.str_("note")

    # Optional: this bill is a widow's monthly grocery
    widow_id = ctx.int_("widow_id", 0) or None
    widow = None
    if widow_id:
        widow = db.query("SELECT * FROM widows WHERE id=?", (widow_id,), one=True)
        if not widow:
            raise ApiError("That widow record was not found.", 404)
        if widow["status"] != "active":
            raise ApiError(f"{widow['widow_name']} is marked inactive, so this bill "
                           f"cannot be charged to the widow list.")
        if customer_name in ("", "Walk-in Customer"):
            customer_name = widow["widow_name"]
        if not customer_phone:
            customer_phone = widow["phone"]

    if bill_discount > 0 and not auth.has_perm(ctx.user, "pos.discount"):
        raise ApiError("You do not have permission to give a discount.", 403)

    # ---- validate items and resolve prices / costs -------------------------
    resolved = []
    subtotal = 0.0
    cost_total = 0.0
    for raw in items:
        try:
            pid = int(raw.get("product_id"))
            qty = float(raw.get("qty") or 0)
        except (TypeError, ValueError):
            raise ApiError("One of the cart items is not in a valid format.")
        if qty <= 0:
            raise ApiError("Quantity must be greater than zero.")

        prod = db.query("SELECT * FROM products WHERE id=? AND active=1",
                        (pid,), one=True)
        if not prod:
            raise ApiError(f"Product {pid} was not found or is inactive.")
        if not allow_negative and qty > prod["stock_qty"]:
            raise ApiError(
                f"'{prod['name']}' has only {_fmt(prod['stock_qty'])} "
                f"{prod['unit']} in stock."
            )

        price = float(raw.get("price") if raw.get("price") not in (None, "")
                      else prod["sale_price"])
        if price < 0:
            raise ApiError("The price cannot be negative.")
        line_disc = max(0.0, float(raw.get("discount") or 0))
        if line_disc > 0 and not auth.has_perm(ctx.user, "pos.discount"):
            raise ApiError("You do not have permission to give a discount.", 403)

        line_total = round(price * qty - line_disc, 2)
        if line_total < 0:
            raise ApiError(f"The discount on '{prod['name']}' is more than its total.")

        subtotal += line_total
        cost_total += prod["cost_price"] * qty
        resolved.append({
            "product": prod, "qty": qty, "price": price,
            "discount": line_disc, "total": line_total,
        })

    subtotal = round(subtotal, 2)
    if bill_discount > subtotal:
        raise ApiError("The discount cannot be more than the bill total.")

    taxable = subtotal - bill_discount
    tax = round(taxable * tax_percent / 100.0, 2)
    total = round(taxable + tax, 2)

    if method == "credit":
        paid = min(paid, total)
    elif paid < total:
        raise ApiError(
            f"Payment is short. The total is {_fmt(total)} but "
            f"{_fmt(paid)} was received."
        )
    change = round(max(0.0, paid - total), 2) if method != "credit" else 0.0

    # ---- write (single transaction) ---------------------------------------
    conn = db.get_conn()
    invoice_no = db.next_invoice_no("sales", "invoice_prefix")
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            """INSERT INTO sales(invoice_no, user_id, customer_name, customer_phone,
                                 date, created_at, subtotal, discount, tax, total,
                                 cost_total, paid, change_amount, payment_method,
                                 status, returned_total, note, widow_id)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,'completed',0,?,?)""",
            (invoice_no, ctx.uid, customer_name, customer_phone, db.now(), db.now(),
             subtotal, bill_discount, tax, total, round(cost_total, 2), paid,
             change, method, note, widow_id),
        )
        sale_id = cur.lastrowid

        for item in resolved:
            p = item["product"]
            conn.execute(
                """INSERT INTO sale_items(sale_id, product_id, product_name, qty,
                                          price, cost_price, discount, total,
                                          returned_qty)
                   VALUES(?,?,?,?,?,?,?,?,0)""",
                (sale_id, p["id"], p["name"], item["qty"], item["price"],
                 p["cost_price"], item["discount"], item["total"]),
            )
            conn.execute(
                "UPDATE products SET stock_qty = stock_qty - ?, updated_at = ? "
                "WHERE id = ?",
                (item["qty"], db.now(), p["id"]),
            )
            bal = conn.execute(
                "SELECT stock_qty FROM products WHERE id=?", (p["id"],)
            ).fetchone()[0]
            conn.execute(
                """INSERT INTO stock_movements(product_id, change_qty, balance, type,
                                               ref, user_id, date, note)
                   VALUES(?,?,?,'sale',?,?,?,'')""",
                (p["id"], -item["qty"], bal, invoice_no, ctx.uid, db.now()),
            )

        if customer_phone or customer_name != "Walk-in Customer":
            exists = conn.execute(
                "SELECT id FROM customers WHERE name=? AND phone=?",
                (customer_name, customer_phone),
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO customers(name, phone) VALUES(?,?)",
                    (customer_name, customer_phone),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    detail = f"{invoice_no} - {_fmt(total)}"
    if widow:
        detail += f" (widow: {widow['widow_name']})"
    db.log(ctx.uid, "sale", detail)

    result = {"ok": True, "sale_id": sale_id, "invoice_no": invoice_no,
              "invoice": _invoice_payload(sale_id)}
    if widow:
        month = current_month()
        fresh = db.query("SELECT * FROM widows WHERE id=?", (widow_id,), one=True)
        result["widow"] = decorate(fresh, monthly_usage(month), month)
    return result


def _fmt(n):
    return f"{float(n):,.2f}"


# ---------------------------------------------------------------------------
# Invoices
# ---------------------------------------------------------------------------
def _invoice_payload(sale_id):
    sale = db.query(
        """SELECT s.*, COALESCE(u.full_name, u.username, '-') AS cashier,
                  w.widow_name AS widow_name, w.id_card_number AS widow_cnic
           FROM sales s
           LEFT JOIN users u  ON u.id = s.user_id
           LEFT JOIN widows w ON w.id = s.widow_id
           WHERE s.id = ?""",
        (sale_id,), one=True,
    )
    if not sale:
        raise ApiError("Invoice not found.", 404)
    sale["items"] = db.query(
        "SELECT * FROM sale_items WHERE sale_id=? ORDER BY id", (sale_id,)
    )
    sale["settings"] = db.get_settings()
    sale["net_total"] = round(sale["total"] - sale["returned_total"], 2)
    return sale


@route("GET", "/data/pos/invoice", perm="sales.view")
def invoice(ctx):
    return {"invoice": _invoice_payload(ctx.int_("id"))}


@route("GET", "/data/sales/list", perm="sales.view")
def sales_list(ctx):
    frm = ctx.str_("from")
    to = ctx.str_("to")
    term = ctx.str_("q")
    method = ctx.str_("payment_method")
    status = ctx.str_("status")
    user_id = ctx.int_("user_id", 0)
    limit = min(ctx.int_("limit", 100), 1000)
    offset = max(0, ctx.int_("offset", 0))

    where = ["1=1"]
    params = []
    if frm:
        where.append("date(s.date) >= ?")
        params.append(frm)
    if to:
        where.append("date(s.date) <= ?")
        params.append(to)
    if term:
        where.append("(s.invoice_no LIKE ? OR s.customer_name LIKE ? "
                     "OR s.customer_phone LIKE ?)")
        params += [f"%{term}%"] * 3
    if method:
        where.append("s.payment_method = ?")
        params.append(method)
    if status:
        where.append("s.status = ?")
        params.append(status)
    if user_id:
        where.append("s.user_id = ?")
        params.append(user_id)
    clause = " AND ".join(where)

    rows = db.query(
        f"""SELECT s.id, s.invoice_no, s.date, s.customer_name, s.customer_phone,
                   s.subtotal, s.discount, s.tax, s.total, s.returned_total,
                   ROUND(s.total - s.returned_total, 2) AS net_total,
                   s.paid, s.change_amount, s.payment_method, s.status,
                   COALESCE(u.full_name, u.username, '-') AS cashier,
                   COALESCE(w.widow_name, '') AS widow_name,
                   (SELECT COUNT(*) FROM sale_items si WHERE si.sale_id = s.id) AS item_count
            FROM sales s
            LEFT JOIN users u  ON u.id = s.user_id
            LEFT JOIN widows w ON w.id = s.widow_id
            WHERE {clause}
            ORDER BY s.id DESC LIMIT ? OFFSET ?""",
        tuple(params) + (limit, offset),
    )
    totals = db.query(
        f"""SELECT COUNT(*) AS count,
                   COALESCE(SUM(s.total),0)          AS total,
                   COALESCE(SUM(s.returned_total),0) AS returned,
                   COALESCE(SUM(s.discount),0)       AS discount
            FROM sales s WHERE {clause} AND {LIVE_SALES}""",
        tuple(params), one=True,
    )
    totals["net"] = round(totals["total"] - totals["returned"], 2)
    return {"sales": rows, "totals": totals}


@route("POST", "/data/sales/delete", perm="sales.delete")
def delete_sale(ctx):
    sale_id = ctx.int_("id")
    sale = db.query("SELECT * FROM sales WHERE id=?", (sale_id,), one=True)
    if not sale:
        raise ApiError("Invoice not found.", 404)
    if sale["status"] != "returned":
        raise ApiError(
            "Only a fully returned invoice can be deleted. Return the invoice "
            "first from the Return Invoice screen."
        )
    db.execute("DELETE FROM sales WHERE id=?", (sale_id,))
    db.log(ctx.uid, "sale_delete", sale["invoice_no"])
    return {"ok": True, "message": f"Invoice {sale['invoice_no']} was deleted."}


# ---------------------------------------------------------------------------
# Held bills
# ---------------------------------------------------------------------------
@route("POST", "/data/pos/hold", perm="pos.hold")
def hold_bill(ctx):
    payload = ctx.get("payload")
    if not payload:
        raise ApiError("There is nothing in the cart to hold.")
    hid = db.execute(
        "INSERT INTO held_bills(label, user_id, payload, created_at) VALUES(?,?,?,?)",
        (ctx.str_("label") or "Hold", ctx.uid, json.dumps(payload), db.now()),
    )
    return {"ok": True, "id": hid}


@route("GET", "/data/pos/held", perm="pos.hold")
def held_bills(ctx):
    rows = db.query(
        "SELECT id, label, created_at, payload FROM held_bills "
        "WHERE user_id=? ORDER BY id DESC",
        (ctx.uid,),
    )
    for r in rows:
        try:
            r["payload"] = json.loads(r["payload"])
        except (ValueError, TypeError):
            r["payload"] = {}
    return {"held": rows}


@route("POST", "/data/pos/unhold", perm="pos.hold")
def unhold(ctx):
    db.execute("DELETE FROM held_bills WHERE id=? AND user_id=?",
               (ctx.int_("id"), ctx.uid))
    return {"ok": True}


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
@route("GET", "/data/customers", perm="pos.view")
def customers(ctx):
    term = ctx.str_("q")
    sql = "SELECT * FROM customers"
    params = ()
    if term:
        sql += " WHERE name LIKE ? OR phone LIKE ?"
        params = (f"%{term}%", f"%{term}%")
    sql += " ORDER BY name LIMIT 200"
    return {"customers": db.query(sql, params)}
