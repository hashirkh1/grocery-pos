"""Add New Stock section - purchase entry and supplier management."""
from .. import database as db
from ..router import ApiError, route


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------
@route("GET", "/data/suppliers", perm="purchase.view")
def suppliers(ctx):
    rows = db.query(
        """SELECT s.*,
                  (SELECT COUNT(*) FROM purchases p WHERE p.supplier_id = s.id) AS purchases,
                  (SELECT COALESCE(SUM(p.total),0) FROM purchases p
                    WHERE p.supplier_id = s.id) AS total_amount
           FROM suppliers s ORDER BY s.name"""
    )
    return {"suppliers": rows}


@route("POST", "/data/suppliers/save", perm="purchase.add")
def supplier_save(ctx):
    name = ctx.str_("name")
    if not name:
        raise ApiError("The supplier name is required.")
    sid = ctx.int_("id", 0)
    dup = db.query(
        "SELECT id FROM suppliers WHERE name=? COLLATE NOCASE AND id<>?",
        (name, sid), one=True,
    )
    if dup:
        raise ApiError("That supplier already exists.")
    if sid:
        db.execute(
            "UPDATE suppliers SET name=?, phone=?, address=? WHERE id=?",
            (name, ctx.str_("phone"), ctx.str_("address"), sid),
        )
    else:
        sid = db.execute(
            "INSERT INTO suppliers(name, phone, address) VALUES(?,?,?)",
            (name, ctx.str_("phone"), ctx.str_("address")),
        )
    return {"ok": True, "id": sid, "message": "The supplier was saved."}


@route("POST", "/data/suppliers/delete", perm="purchase.delete")
def supplier_delete(ctx):
    sid = ctx.int_("id")
    used = db.query(
        "SELECT COUNT(*) AS c FROM purchases WHERE supplier_id=?", (sid,), one=True
    )["c"]
    if used:
        raise ApiError(f"This supplier has {used} purchases on record and cannot be deleted.")
    db.execute("DELETE FROM suppliers WHERE id=?", (sid,))
    return {"ok": True, "message": "The supplier was deleted."}


# ---------------------------------------------------------------------------
# Purchase (new stock)
# ---------------------------------------------------------------------------
@route("POST", "/data/purchase/create", perm="purchase.add")
def purchase_create(ctx):
    items = ctx.get("items") or []
    if not isinstance(items, list) or not items:
        raise ApiError("Add at least one item.")

    supplier_id = ctx.int_("supplier_id", 0) or None
    supplier_name = ctx.str_("supplier_name")
    if not supplier_id and supplier_name:
        found = db.query(
            "SELECT id FROM suppliers WHERE name=? COLLATE NOCASE",
            (supplier_name,), one=True,
        )
        supplier_id = found["id"] if found else db.execute(
            "INSERT INTO suppliers(name, phone) VALUES(?,?)",
            (supplier_name, ctx.str_("supplier_phone")),
        )

    date = ctx.str_("date") or db.today()
    note = ctx.str_("note")
    discount = max(0.0, ctx.num("discount", 0))
    paid = ctx.num("paid", 0)

    invoice_no = ctx.str_("invoice_no")
    if invoice_no:
        if db.query("SELECT id FROM purchases WHERE invoice_no=?",
                    (invoice_no,), one=True):
            raise ApiError(f"Purchase invoice '{invoice_no}' already exists.")
    else:
        invoice_no = db.next_invoice_no("purchases", "purchase_prefix")

    # ---- items validate ----------------------------------------------------
    prepared = []
    subtotal = 0.0
    for raw in items:
        name = str(raw.get("name") or "").strip()
        pid = raw.get("product_id")
        try:
            pid = int(pid) if pid not in (None, "", 0, "0") else 0
        except (TypeError, ValueError):
            pid = 0
        try:
            qty = float(raw.get("qty") or 0)
            cost = float(raw.get("cost_price") or 0)
            sale = float(raw.get("sale_price") or 0)
        except (TypeError, ValueError):
            raise ApiError("One of the item values is not a valid number.")

        if qty <= 0:
            raise ApiError(f"The quantity for '{name or pid}' must be greater than zero.")
        if cost < 0 or sale < 0:
            raise ApiError("The price cannot be negative.")

        if pid:
            prod = db.query("SELECT * FROM products WHERE id=?", (pid,), one=True)
            if not prod:
                raise ApiError(f"Product id {pid} was not found.")
            name = prod["name"]
        else:
            if not name:
                raise ApiError("A name is required for a new product.")

        total = round(qty * cost, 2)
        subtotal += total
        prepared.append({
            "product_id": pid,
            "name": name,
            "barcode": str(raw.get("barcode") or "").strip(),
            "category_id": int(raw.get("category_id") or 0) or None,
            "unit": str(raw.get("unit") or "pcs").strip() or "pcs",
            "qty": qty,
            "cost_price": cost,
            "sale_price": sale,
            "total": total,
            "expiry_date": str(raw.get("expiry_date") or "").strip(),
            "batch_no": str(raw.get("batch_no") or "").strip(),
            "update_price": bool(raw.get("update_price", True)),
        })

    subtotal = round(subtotal, 2)
    if discount > subtotal:
        raise ApiError("The discount cannot be more than the subtotal.")
    total_amount = round(subtotal - discount, 2)

    # ---- write -------------------------------------------------------------
    conn = db.get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            """INSERT INTO purchases(invoice_no, supplier_id, user_id, date,
                                     created_at, subtotal, discount, total, paid, note)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (invoice_no, supplier_id, ctx.uid, date, db.now(), subtotal, discount,
             total_amount, paid, note),
        )
        purchase_id = cur.lastrowid

        for it in prepared:
            pid = it["product_id"]
            if not pid:
                dup = None
                if it["barcode"]:
                    dup = conn.execute(
                        "SELECT id FROM products WHERE barcode=? AND barcode<>''",
                        (it["barcode"],),
                    ).fetchone()
                if dup is None:
                    dup = conn.execute(
                        "SELECT id FROM products WHERE name=? COLLATE NOCASE",
                        (it["name"],),
                    ).fetchone()
                if dup:
                    pid = dup[0]
                else:
                    # A product with no category would not show under any of
                    # the category tabs, so put it in "Other" to be found and
                    # moved later.
                    if not it["category_id"]:
                        other = conn.execute(
                            "SELECT id FROM categories WHERE name='Other'"
                        ).fetchone()
                        if other is None:
                            other = (conn.execute(
                                "INSERT INTO categories(name) VALUES('Other')"
                            ).lastrowid,)
                        it["category_id"] = other[0]
                    pc = conn.execute(
                        """INSERT INTO products(barcode, name, category_id, unit,
                                                cost_price, sale_price, stock_qty,
                                                low_stock_alert, tax_rate, expiry_date,
                                                active, created_at, updated_at)
                           VALUES(?,?,?,?,?,?,0,?,0,?,1,?,?)""",
                        (it["barcode"], it["name"], it["category_id"], it["unit"],
                         it["cost_price"], it["sale_price"],
                         float(db.get_setting("low_stock_alert", "10") or 10),
                         it["expiry_date"], db.now(), db.now()),
                    )
                    pid = pc.lastrowid

            conn.execute(
                """INSERT INTO purchase_items(purchase_id, product_id, product_name,
                                              qty, cost_price, sale_price, total,
                                              expiry_date, batch_no)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (purchase_id, pid, it["name"], it["qty"], it["cost_price"],
                 it["sale_price"], it["total"], it["expiry_date"], it["batch_no"]),
            )

            if it["update_price"]:
                conn.execute(
                    """UPDATE products
                       SET stock_qty = stock_qty + ?,
                           cost_price = ?,
                           sale_price = CASE WHEN ? > 0 THEN ? ELSE sale_price END,
                           expiry_date = CASE WHEN ? <> '' THEN ? ELSE expiry_date END,
                           updated_at = ?
                       WHERE id = ?""",
                    (it["qty"], it["cost_price"], it["sale_price"], it["sale_price"],
                     it["expiry_date"], it["expiry_date"], db.now(), pid),
                )
            else:
                conn.execute(
                    "UPDATE products SET stock_qty = stock_qty + ?, updated_at=? "
                    "WHERE id=?",
                    (it["qty"], db.now(), pid),
                )

            bal = conn.execute(
                "SELECT stock_qty FROM products WHERE id=?", (pid,)
            ).fetchone()[0]
            conn.execute(
                """INSERT INTO stock_movements(product_id, change_qty, balance, type,
                                               ref, user_id, date, note)
                   VALUES(?,?,?,'purchase',?,?,?,?)""",
                (pid, it["qty"], bal, invoice_no, ctx.uid, db.now(), it["batch_no"]),
            )

        if supplier_id:
            conn.execute(
                "UPDATE suppliers SET balance = balance + ? WHERE id=?",
                (round(total_amount - paid, 2), supplier_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    db.log(ctx.uid, "purchase", f"{invoice_no} - {total_amount:,.2f}")
    return {"ok": True, "purchase_id": purchase_id, "invoice_no": invoice_no,
            "message": f"Stock added. Purchase invoice: {invoice_no}"}


@route("GET", "/data/purchase/list", perm="purchase.view")
def purchase_list(ctx):
    frm = ctx.str_("from")
    to = ctx.str_("to")
    term = ctx.str_("q")
    supplier_id = ctx.int_("supplier_id", 0)
    limit = min(ctx.int_("limit", 200), 1000)

    where = ["1=1"]
    params = []
    if frm:
        where.append("date(p.date) >= ?")
        params.append(frm)
    if to:
        where.append("date(p.date) <= ?")
        params.append(to)
    if term:
        where.append("(p.invoice_no LIKE ? OR s.name LIKE ?)")
        params += [f"%{term}%", f"%{term}%"]
    if supplier_id:
        where.append("p.supplier_id = ?")
        params.append(supplier_id)
    clause = " AND ".join(where)

    rows = db.query(
        f"""SELECT p.*, COALESCE(s.name,'-') AS supplier,
                   COALESCE(u.full_name, u.username,'-') AS user_name,
                   (SELECT COUNT(*) FROM purchase_items pi
                     WHERE pi.purchase_id = p.id) AS item_count
            FROM purchases p
            LEFT JOIN suppliers s ON s.id = p.supplier_id
            LEFT JOIN users u     ON u.id = p.user_id
            WHERE {clause}
            ORDER BY p.id DESC LIMIT ?""",
        tuple(params) + (limit,),
    )
    totals = db.query(
        f"""SELECT COUNT(*) AS count, COALESCE(SUM(p.total),0) AS total,
                   COALESCE(SUM(p.paid),0) AS paid
            FROM purchases p LEFT JOIN suppliers s ON s.id = p.supplier_id
            WHERE {clause}""",
        tuple(params),
        one=True,
    )
    totals["balance"] = round(totals["total"] - totals["paid"], 2)
    return {"purchases": rows, "totals": totals}


@route("GET", "/data/purchase/detail", perm="purchase.view")
def purchase_detail(ctx):
    pid = ctx.int_("id")
    purchase = db.query(
        """SELECT p.*, COALESCE(s.name,'-') AS supplier, COALESCE(s.phone,'') AS supplier_phone,
                  COALESCE(u.full_name, u.username,'-') AS user_name
           FROM purchases p
           LEFT JOIN suppliers s ON s.id = p.supplier_id
           LEFT JOIN users u     ON u.id = p.user_id
           WHERE p.id = ?""",
        (pid,),
        one=True,
    )
    if not purchase:
        raise ApiError("Purchase not found.", 404)
    purchase["items"] = db.query(
        "SELECT * FROM purchase_items WHERE purchase_id=? ORDER BY id", (pid,)
    )
    purchase["settings"] = db.get_settings()
    return {"purchase": purchase}


@route("POST", "/data/purchase/delete", perm="purchase.delete")
def purchase_delete(ctx):
    pid = ctx.int_("id")
    purchase = db.query("SELECT * FROM purchases WHERE id=?", (pid,), one=True)
    if not purchase:
        raise ApiError("Purchase not found.", 404)

    items = db.query("SELECT * FROM purchase_items WHERE purchase_id=?", (pid,))
    for it in items:
        if not it["product_id"]:
            continue
        prod = db.query("SELECT stock_qty, name FROM products WHERE id=?",
                        (it["product_id"],), one=True)
        if prod and prod["stock_qty"] < it["qty"]:
            raise ApiError(
                f"'{prod['name']}' has only {prod['stock_qty']} in stock, which is less "
                f"than the {it['qty']} on this purchase - it cannot be deleted "
                f"because the goods have already been sold."
            )

    conn = db.get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        for it in items:
            if not it["product_id"]:
                continue
            conn.execute(
                "UPDATE products SET stock_qty = stock_qty - ? WHERE id=?",
                (it["qty"], it["product_id"]),
            )
            bal = conn.execute("SELECT stock_qty FROM products WHERE id=?",
                               (it["product_id"],)).fetchone()[0]
            conn.execute(
                """INSERT INTO stock_movements(product_id, change_qty, balance, type,
                                               ref, user_id, date, note)
                   VALUES(?,?,?,'purchase_delete',?,?,?,'Purchase deleted')""",
                (it["product_id"], -it["qty"], bal, purchase["invoice_no"],
                 ctx.uid, db.now()),
            )
        if purchase["supplier_id"]:
            conn.execute(
                "UPDATE suppliers SET balance = balance - ? WHERE id=?",
                (round(purchase["total"] - purchase["paid"], 2),
                 purchase["supplier_id"]),
            )
        conn.execute("DELETE FROM purchases WHERE id=?", (pid,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    db.log(ctx.uid, "purchase_delete", purchase["invoice_no"])
    return {"ok": True, "message": "The purchase was deleted and the stock was taken back out."}
