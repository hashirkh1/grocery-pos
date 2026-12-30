"""Stock section - product list, edit, delete, adjust, categories."""
from .. import database as db
from ..router import ApiError, route


@route("GET", "/data/stock/list", perm="stock.view")
def stock_list(ctx):
    term = ctx.str_("q")
    category = ctx.int_("category_id", 0)
    status = ctx.str_("status")          # all | low | out | ok | inactive
    sort = ctx.str_("sort", "name")
    limit = min(ctx.int_("limit", 500), 2000)
    offset = max(0, ctx.int_("offset", 0))

    where = []
    params = []
    if status == "inactive":
        where.append("p.active = 0")
    else:
        where.append("p.active = 1")
    if term:
        where.append("(p.name LIKE ? OR p.barcode LIKE ?)")
        params += [f"%{term}%", f"%{term}%"]
    if category:
        where.append("p.category_id = ?")
        params.append(category)
    if status == "low":
        where.append("p.stock_qty > 0 AND p.stock_qty <= p.low_stock_alert")
    elif status == "out":
        where.append("p.stock_qty <= 0")
    elif status == "ok":
        where.append("p.stock_qty > p.low_stock_alert")
    clause = " AND ".join(where)

    order = {
        "name": "p.name ASC",
        "stock_asc": "p.stock_qty ASC",
        "stock_desc": "p.stock_qty DESC",
        "price_asc": "p.sale_price ASC",
        "price_desc": "p.sale_price DESC",
        "newest": "p.id DESC",
        "value": "(p.stock_qty * p.cost_price) DESC",
    }.get(sort, "p.name ASC")

    rows = db.query(
        f"""SELECT p.*, COALESCE(c.name,'') AS category,
                   ROUND(p.stock_qty * p.cost_price, 2) AS stock_cost,
                   ROUND(p.stock_qty * p.sale_price, 2) AS stock_value,
                   ROUND(p.sale_price - p.cost_price, 2) AS margin
            FROM products p LEFT JOIN categories c ON c.id = p.category_id
            WHERE {clause}
            ORDER BY {order} LIMIT ? OFFSET ?""",
        tuple(params) + (limit, offset),
    )
    summary = db.query(
        f"""SELECT COUNT(*) AS products,
                   COALESCE(SUM(p.stock_qty),0) AS units,
                   COALESCE(SUM(p.stock_qty * p.cost_price),0) AS cost_value,
                   COALESCE(SUM(p.stock_qty * p.sale_price),0) AS sale_value,
                   COALESCE(SUM(CASE WHEN p.stock_qty <= 0 THEN 1 ELSE 0 END),0) AS out_of_stock,
                   COALESCE(SUM(CASE WHEN p.stock_qty > 0 AND p.stock_qty <= p.low_stock_alert
                                     THEN 1 ELSE 0 END),0) AS low_stock
            FROM products p LEFT JOIN categories c ON c.id = p.category_id
            WHERE {clause}""",
        tuple(params),
        one=True,
    )
    summary["potential_profit"] = round(
        summary["sale_value"] - summary["cost_value"], 2
    )
    return {"products": rows, "summary": summary}


@route("GET", "/data/stock/detail", perm="stock.view")
def stock_detail(ctx):
    pid = ctx.int_("id")
    product = db.query(
        """SELECT p.*, COALESCE(c.name,'') AS category
           FROM products p LEFT JOIN categories c ON c.id = p.category_id
           WHERE p.id = ?""",
        (pid,),
        one=True,
    )
    if not product:
        raise ApiError("Product not found.", 404)
    product["movements"] = db.query(
        """SELECT m.*, COALESCE(u.full_name, u.username, '-') AS user_name
           FROM stock_movements m LEFT JOIN users u ON u.id = m.user_id
           WHERE m.product_id = ? ORDER BY m.id DESC LIMIT 100""",
        (pid,),
    )
    product["sales_30d"] = db.query(
        """SELECT COALESCE(SUM(si.qty),0) AS qty, COALESCE(SUM(si.total),0) AS amount
           FROM sale_items si JOIN sales s ON s.id = si.sale_id
           WHERE si.product_id = ? AND s.status='completed'
             AND date(s.date) >= date('now','-30 days')""",
        (pid,),
        one=True,
    )
    return {"product": product}


@route("POST", "/data/stock/save", perm="stock.edit")
def stock_save(ctx):
    pid = ctx.int_("id", 0)
    name = ctx.str_("name")
    if not name:
        raise ApiError("The product name is required.")

    barcode = ctx.str_("barcode")
    cost = ctx.num("cost_price", 0)
    sale = ctx.num("sale_price", 0)
    if cost < 0 or sale < 0:
        raise ApiError("The price cannot be negative.")

    category_id = ctx.int_("category_id", 0) or None
    unit = ctx.str_("unit", "pcs") or "pcs"
    low = ctx.num("low_stock_alert", 10)
    tax = ctx.num("tax_rate", 0)
    expiry = ctx.str_("expiry_date")
    active = 1 if ctx.bool_("active", True) else 0

    if barcode:
        dup = db.query(
            "SELECT id FROM products WHERE barcode=? AND barcode<>'' AND id<>?",
            (barcode, pid),
            one=True,
        )
        if dup:
            raise ApiError(f"Barcode '{barcode}' is already used by another product.")

    if pid:
        old = db.query("SELECT * FROM products WHERE id=?", (pid,), one=True)
        if not old:
            raise ApiError("Product not found.", 404)
        db.execute(
            """UPDATE products SET barcode=?, name=?, category_id=?, unit=?,
                                   cost_price=?, sale_price=?, low_stock_alert=?,
                                   tax_rate=?, expiry_date=?, active=?, updated_at=?
               WHERE id=?""",
            (barcode, name, category_id, unit, cost, sale, low, tax, expiry,
             active, db.now(), pid),
        )
        db.log(ctx.uid, "product_update", f"{name} (#{pid})")
        return {"ok": True, "id": pid, "message": "The product was updated."}

    qty = ctx.num("stock_qty", 0)
    pid = db.execute(
        """INSERT INTO products(barcode, name, category_id, unit, cost_price,
                                sale_price, stock_qty, low_stock_alert, tax_rate,
                                expiry_date, active, created_at, updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (barcode, name, category_id, unit, cost, sale, qty, low, tax, expiry,
         active, db.now(), db.now()),
    )
    if qty:
        db.record_movement(pid, qty, "opening", "", ctx.uid, "Opening stock")
    db.log(ctx.uid, "product_create", f"{name} (#{pid})")
    return {"ok": True, "id": pid, "message": "The new product was added."}


@route("POST", "/data/stock/adjust", perm="stock.adjust")
def stock_adjust(ctx):
    pid = ctx.int_("id")
    product = db.query("SELECT * FROM products WHERE id=?", (pid,), one=True)
    if not product:
        raise ApiError("Product not found.", 404)

    mode = ctx.str_("mode", "set")       # set | add | subtract
    value = ctx.num("qty", 0)
    reason = ctx.str_("reason") or "Manual adjustment"

    if mode == "set":
        new_qty = value
    elif mode == "add":
        new_qty = product["stock_qty"] + value
    elif mode == "subtract":
        new_qty = product["stock_qty"] - value
    else:
        raise ApiError("The adjustment mode is not valid.")

    if new_qty < 0:
        raise ApiError("Stock cannot go negative.")

    change = new_qty - product["stock_qty"]
    db.execute("UPDATE products SET stock_qty=?, updated_at=? WHERE id=?",
               (new_qty, db.now(), pid))
    db.record_movement(pid, change, "adjustment", "", ctx.uid, reason)
    db.log(ctx.uid, "stock_adjust",
           f"{product['name']}: {product['stock_qty']} -> {new_qty} ({reason})")
    return {"ok": True, "new_qty": new_qty,
            "message": f"Stock updated: {new_qty} {product['unit']}"}


@route("POST", "/data/stock/delete", perm="stock.delete")
def stock_delete(ctx):
    pid = ctx.int_("id")
    product = db.query("SELECT * FROM products WHERE id=?", (pid,), one=True)
    if not product:
        raise ApiError("Product not found.", 404)

    used = db.query(
        "SELECT COUNT(*) AS c FROM sale_items WHERE product_id=?", (pid,), one=True
    )["c"]
    if used:
        # Keep the history intact - mark the product inactive instead
        db.execute("UPDATE products SET active=0, updated_at=? WHERE id=?",
                   (db.now(), pid))
        db.log(ctx.uid, "product_disable", product["name"])
        return {"ok": True, "message":
                "This product has sales history, so it was marked INACTIVE "
                "instead of being deleted."}

    db.execute("DELETE FROM products WHERE id=?", (pid,))
    db.log(ctx.uid, "product_delete", product["name"])
    return {"ok": True, "message": "The product was deleted."}


@route("POST", "/data/stock/restore", perm="stock.edit")
def stock_restore(ctx):
    db.execute("UPDATE products SET active=1, updated_at=? WHERE id=?",
               (db.now(), ctx.int_("id")))
    return {"ok": True, "message": "The product is active again."}


@route("GET", "/data/stock/movements", perm="stock.view")
def movements(ctx):
    limit = min(ctx.int_("limit", 200), 1000)
    rows = db.query(
        """SELECT m.*, COALESCE(p.name,'(deleted)') AS product_name,
                  COALESCE(u.full_name, u.username, '-') AS user_name
           FROM stock_movements m
           LEFT JOIN products p ON p.id = m.product_id
           LEFT JOIN users u    ON u.id = m.user_id
           ORDER BY m.id DESC LIMIT ?""",
        (limit,),
    )
    return {"movements": rows}


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
@route("GET", "/data/categories", perm="stock.view")
def categories(ctx):
    rows = db.query(
        """SELECT c.id, c.name,
                  (SELECT COUNT(*) FROM products p
                    WHERE p.category_id = c.id AND p.active = 1) AS product_count
           FROM categories c ORDER BY c.name"""
    )
    return {"categories": rows}


@route("POST", "/data/categories/save", perm="stock.edit")
def category_save(ctx):
    name = ctx.str_("name")
    if not name:
        raise ApiError("The category name is required.")
    cid = ctx.int_("id", 0)
    dup = db.query(
        "SELECT id FROM categories WHERE name=? COLLATE NOCASE AND id<>?",
        (name, cid), one=True,
    )
    if dup:
        raise ApiError("That category already exists.")
    if cid:
        db.execute("UPDATE categories SET name=? WHERE id=?", (name, cid))
    else:
        cid = db.execute("INSERT INTO categories(name) VALUES(?)", (name,))
    return {"ok": True, "id": cid, "message": "The category was saved."}


@route("POST", "/data/categories/delete", perm="stock.delete")
def category_delete(ctx):
    cid = ctx.int_("id")
    count = db.query(
        "SELECT COUNT(*) AS c FROM products WHERE category_id=?", (cid,), one=True
    )["c"]
    if count:
        raise ApiError(
            f"This category still has {count} products. Move them to another "
            f"category first."
        )
    db.execute("DELETE FROM categories WHERE id=?", (cid,))
    return {"ok": True, "message": "The category was deleted."}
