"""
Return Invoice endpoints.

A sale can be returned in full or only partially (a few items, or only part
of the quantity of an item). Every return gets its own return invoice number
and restores the returned quantity back into stock.
"""
from .. import database as db
from ..router import ApiError, route

RETURN_REASONS = [
    "Customer changed mind",
    "Damaged item",
    "Expired item",
    "Wrong item delivered",
    "Quality complaint",
    "Price dispute",
    "Other",
]


# ---------------------------------------------------------------------------
# Look up an invoice so it can be returned
# ---------------------------------------------------------------------------
@route("GET", "/data/returns/lookup", perm="returns.view")
def lookup(ctx):
    invoice_no = ctx.str_("invoice_no")
    sale_id = ctx.int_("sale_id", 0)

    if sale_id:
        sale = db.query(
            """SELECT s.*, COALESCE(u.full_name, u.username, '-') AS cashier
               FROM sales s LEFT JOIN users u ON u.id = s.user_id
               WHERE s.id = ?""",
            (sale_id,), one=True,
        )
    elif invoice_no:
        sale = db.query(
            """SELECT s.*, COALESCE(u.full_name, u.username, '-') AS cashier
               FROM sales s LEFT JOIN users u ON u.id = s.user_id
               WHERE s.invoice_no = ? COLLATE NOCASE""",
            (invoice_no,), one=True,
        )
    else:
        raise ApiError("Enter an invoice number to search.")

    if not sale:
        raise ApiError(f"No invoice found for '{invoice_no or sale_id}'.", 404)

    items = db.query(
        """SELECT si.*, COALESCE(p.unit, 'pcs') AS unit,
                  COALESCE(p.stock_qty, 0) AS current_stock
           FROM sale_items si LEFT JOIN products p ON p.id = si.product_id
           WHERE si.sale_id = ? ORDER BY si.id""",
        (sale["id"],),
    )
    for it in items:
        it["returnable_qty"] = round(it["qty"] - it["returned_qty"], 3)
        it["unit_price_net"] = round(it["total"] / it["qty"], 4) if it["qty"] else 0.0

    sale["items"] = items
    sale["already_returned"] = round(sale["returned_total"], 2)
    sale["returnable_total"] = round(sale["total"] - sale["returned_total"], 2)
    sale["can_return"] = any(i["returnable_qty"] > 0 for i in items)

    history = db.query(
        """SELECT r.id, r.return_no, r.date, r.total, r.return_type, r.reason,
                  COALESCE(u.full_name, u.username, '-') AS user_name
           FROM returns r LEFT JOIN users u ON u.id = r.user_id
           WHERE r.sale_id = ? ORDER BY r.id DESC""",
        (sale["id"],),
    )

    return {"sale": sale, "history": history, "reasons": RETURN_REASONS,
            "settings": db.get_settings()}


# ---------------------------------------------------------------------------
# Create a return
# ---------------------------------------------------------------------------
@route("POST", "/data/returns/create", perm="returns.create")
def create(ctx):
    sale_id = ctx.int_("sale_id", 0)
    return_type = ctx.str_("return_type", "partial")
    reason = ctx.str_("reason") or "Not specified"
    refund_method = ctx.str_("refund_method", "cash") or "cash"
    note = ctx.str_("note")
    # Keep the time of day, exactly as a sale does. A return recorded with the
    # date alone would sort as midnight, so it would appear on the day's list
    # before the very bill it undoes.
    date = ctx.str_("date") or db.now()
    if len(date) == 10:
        date = date + db.now()[10:]

    sale = db.query("SELECT * FROM sales WHERE id=?", (sale_id,), one=True)
    if not sale:
        raise ApiError("Invoice not found.", 404)

    sale_items = db.query(
        """SELECT si.*, COALESCE(p.unit,'pcs') AS unit
           FROM sale_items si LEFT JOIN products p ON p.id = si.product_id
           WHERE si.sale_id = ? ORDER BY si.id""",
        (sale_id,),
    )
    by_id = {it["id"]: it for it in sale_items}

    # ---- work out what is being returned ----------------------------------
    wanted = {}
    if return_type == "full":
        for it in sale_items:
            remaining = round(it["qty"] - it["returned_qty"], 3)
            if remaining > 0:
                wanted[it["id"]] = remaining
    else:
        raw_items = ctx.get("items") or []
        if not isinstance(raw_items, list) or not raw_items:
            raise ApiError("Select at least one item to return.")
        for raw in raw_items:
            try:
                sid = int(raw.get("sale_item_id"))
                qty = float(raw.get("qty") or 0)
            except (TypeError, ValueError):
                raise ApiError("The selected items are not in a valid format.")
            if qty <= 0:
                continue
            item = by_id.get(sid)
            if item is None:
                raise ApiError("One of the selected items is not on this invoice.")
            remaining = round(item["qty"] - item["returned_qty"], 3)
            if qty > remaining + 1e-9:
                raise ApiError(
                    f"'{item['product_name']}': only "
                    f"{_fmt_qty(remaining)} {item['unit']} can still be returned."
                )
            wanted[sid] = round(wanted.get(sid, 0) + qty, 3)

    if not wanted:
        raise ApiError("Nothing is left to return on this invoice.")

    # ---- money -------------------------------------------------------------
    subtotal = 0.0
    cost_total = 0.0
    lines = []
    for sid, qty in wanted.items():
        item = by_id[sid]
        unit_net = (item["total"] / item["qty"]) if item["qty"] else 0.0
        line_total = round(unit_net * qty, 2)
        subtotal += line_total
        cost_total += item["cost_price"] * qty
        lines.append({
            "sale_item_id": sid,
            "product_id": item["product_id"],
            "product_name": item["product_name"],
            "qty": qty,
            "price": item["price"],
            "cost_price": item["cost_price"],
            "total": line_total,
        })

    subtotal = round(subtotal, 2)
    share = (subtotal / sale["subtotal"]) if sale["subtotal"] else 0.0
    discount_share = round(sale["discount"] * share, 2)
    tax_share = round(sale["tax"] * share, 2)
    refund_total = round(subtotal - discount_share + tax_share, 2)

    # ---- write (single transaction) ---------------------------------------
    conn = db.get_conn()
    return_no = db.next_document_no("returns", "return_no", "return_prefix", "RET")
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            """INSERT INTO returns(return_no, sale_id, invoice_no, user_id,
                                   customer_name, date, created_at, return_type,
                                   subtotal, discount, tax, total, cost_total,
                                   refund_method, reason, note)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (return_no, sale_id, sale["invoice_no"], ctx.uid, sale["customer_name"],
             date, db.now(), return_type, subtotal, discount_share, tax_share,
             refund_total, round(cost_total, 2), refund_method, reason, note),
        )
        return_id = cur.lastrowid

        for line in lines:
            conn.execute(
                """INSERT INTO return_items(return_id, sale_item_id, product_id,
                                            product_name, qty, price, cost_price,
                                            total)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (return_id, line["sale_item_id"], line["product_id"],
                 line["product_name"], line["qty"], line["price"],
                 line["cost_price"], line["total"]),
            )
            conn.execute(
                "UPDATE sale_items SET returned_qty = returned_qty + ? WHERE id = ?",
                (line["qty"], line["sale_item_id"]),
            )
            if line["product_id"]:
                conn.execute(
                    "UPDATE products SET stock_qty = stock_qty + ?, updated_at = ? "
                    "WHERE id = ?",
                    (line["qty"], db.now(), line["product_id"]),
                )
                bal = conn.execute(
                    "SELECT stock_qty FROM products WHERE id=?", (line["product_id"],)
                ).fetchone()[0]
                conn.execute(
                    """INSERT INTO stock_movements(product_id, change_qty, balance,
                                                   type, ref, user_id, date, note)
                       VALUES(?,?,?,'return',?,?,?,?)""",
                    (line["product_id"], line["qty"], bal, return_no, ctx.uid,
                     db.now(), reason),
                )

        # Update the parent invoice
        remaining = conn.execute(
            "SELECT COALESCE(SUM(qty - returned_qty), 0) FROM sale_items "
            "WHERE sale_id = ?",
            (sale_id,),
        ).fetchone()[0]
        new_status = "returned" if remaining <= 0.0001 else "partial_return"
        conn.execute(
            "UPDATE sales SET returned_total = returned_total + ?, status = ? "
            "WHERE id = ?",
            (refund_total, new_status, sale_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    db.log(ctx.uid, "return",
           f"{return_no} against {sale['invoice_no']} - {refund_total:,.2f}")
    return {
        "ok": True,
        "return_id": return_id,
        "return_no": return_no,
        "refund_total": refund_total,
        "message": f"Return completed. Refund {refund_total:,.2f} "
                   f"PKR - return invoice {return_no}.",
        "receipt": _return_payload(return_id),
    }


def _fmt_qty(value):
    text = f"{float(value):.2f}".rstrip("0").rstrip(".")
    return text or "0"


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------
def _return_payload(return_id):
    row = db.query(
        """SELECT r.*, COALESCE(u.full_name, u.username, '-') AS user_name
           FROM returns r LEFT JOIN users u ON u.id = r.user_id
           WHERE r.id = ?""",
        (return_id,), one=True,
    )
    if not row:
        raise ApiError("Return invoice not found.", 404)
    row["items"] = db.query(
        "SELECT * FROM return_items WHERE return_id=? ORDER BY id", (return_id,)
    )
    row["settings"] = db.get_settings()
    return row


@route("GET", "/data/returns/detail", perm="returns.view")
def detail(ctx):
    return {"return": _return_payload(ctx.int_("id"))}


@route("GET", "/data/returns/list", perm="returns.view")
def listing(ctx):
    frm = ctx.str_("from")
    to = ctx.str_("to")
    term = ctx.str_("q")
    rtype = ctx.str_("return_type")
    limit = min(ctx.int_("limit", 300), 1000)

    where = ["1=1"]
    params = []
    if frm:
        where.append("date(r.date) >= ?")
        params.append(frm)
    if to:
        where.append("date(r.date) <= ?")
        params.append(to)
    if term:
        where.append("(r.return_no LIKE ? OR r.invoice_no LIKE ? "
                     "OR r.customer_name LIKE ?)")
        params += [f"%{term}%"] * 3
    if rtype in ("full", "partial"):
        where.append("r.return_type = ?")
        params.append(rtype)
    clause = " AND ".join(where)

    rows = db.query(
        f"""SELECT r.*, COALESCE(u.full_name, u.username, '-') AS user_name,
                   (SELECT COUNT(*) FROM return_items ri
                     WHERE ri.return_id = r.id) AS item_count,
                   (SELECT COALESCE(SUM(ri.qty),0) FROM return_items ri
                     WHERE ri.return_id = r.id) AS total_qty
            FROM returns r LEFT JOIN users u ON u.id = r.user_id
            WHERE {clause}
            ORDER BY r.id DESC LIMIT ?""",
        tuple(params) + (limit,),
    )
    totals = db.query(
        f"""SELECT COUNT(*) AS count, COALESCE(SUM(r.total),0) AS total,
                   COALESCE(SUM(r.cost_total),0) AS cost
            FROM returns r WHERE {clause}""",
        tuple(params), one=True,
    )
    return {"returns": rows, "totals": totals}


# ---------------------------------------------------------------------------
# Delete a return (undo)
# ---------------------------------------------------------------------------
@route("POST", "/data/returns/delete", perm="returns.delete")
def delete(ctx):
    return_id = ctx.int_("id")
    row = db.query("SELECT * FROM returns WHERE id=?", (return_id,), one=True)
    if not row:
        raise ApiError("Return invoice not found.", 404)

    items = db.query("SELECT * FROM return_items WHERE return_id=?", (return_id,))
    for it in items:
        if not it["product_id"]:
            continue
        prod = db.query("SELECT stock_qty, name FROM products WHERE id=?",
                        (it["product_id"],), one=True)
        if prod and prod["stock_qty"] < it["qty"]:
            raise ApiError(
                f"'{prod['name']}' only has {_fmt_qty(prod['stock_qty'])} in stock, "
                f"which is less than the {_fmt_qty(it['qty'])} this return put back. "
                f"The return cannot be deleted."
            )

    conn = db.get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        for it in items:
            if it["sale_item_id"]:
                conn.execute(
                    "UPDATE sale_items SET returned_qty = "
                    "MAX(0, returned_qty - ?) WHERE id = ?",
                    (it["qty"], it["sale_item_id"]),
                )
            if it["product_id"]:
                conn.execute(
                    "UPDATE products SET stock_qty = stock_qty - ? WHERE id = ?",
                    (it["qty"], it["product_id"]),
                )
                bal = conn.execute(
                    "SELECT stock_qty FROM products WHERE id=?", (it["product_id"],)
                ).fetchone()[0]
                conn.execute(
                    """INSERT INTO stock_movements(product_id, change_qty, balance,
                                                   type, ref, user_id, date, note)
                       VALUES(?,?,?,'return_delete',?,?,?,'Return deleted')""",
                    (it["product_id"], -it["qty"], bal, row["return_no"], ctx.uid,
                     db.now()),
                )
        if row["sale_id"]:
            conn.execute(
                "UPDATE sales SET returned_total = MAX(0, returned_total - ?) "
                "WHERE id = ?",
                (row["total"], row["sale_id"]),
            )
            remaining = conn.execute(
                "SELECT COALESCE(SUM(returned_qty), 0) FROM sale_items "
                "WHERE sale_id = ?",
                (row["sale_id"],),
            ).fetchone()[0]
            full = conn.execute(
                "SELECT COALESCE(SUM(qty - returned_qty), 0) FROM sale_items "
                "WHERE sale_id = ?",
                (row["sale_id"],),
            ).fetchone()[0]
            status = ("completed" if remaining <= 0.0001
                      else "returned" if full <= 0.0001 else "partial_return")
            conn.execute("UPDATE sales SET status=? WHERE id=?",
                         (status, row["sale_id"]))
        conn.execute("DELETE FROM returns WHERE id=?", (return_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    db.log(ctx.uid, "return_delete", row["return_no"])
    return {"ok": True,
            "message": f"Return {row['return_no']} was deleted and the stock "
                       f"was taken back out."}
