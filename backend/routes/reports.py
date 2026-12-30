"""
Reports.

A single endpoint `/data/reports/generate` serves every report:
  type   = sales | profit | purchase | return | product | stock | user
           | category | payment
  period = today | yesterday | last7 | week | month | last_month | year
           | last_year | custom

Every report returns the same shape (columns + rows + totals + cards +
series), so the front end renders them all through one generic table/chart.
"""
from datetime import date, datetime, timedelta

from .. import auth, database as db
from ..router import ApiError, route

# A sale that still counts towards turnover.
LIVE = "s.status <> 'cancelled'"


# ---------------------------------------------------------------------------
# Date range helper
# ---------------------------------------------------------------------------
def resolve_range(period, frm, to):
    today = date.today()
    if period == "today":
        return today.isoformat(), today.isoformat(), "Today"
    if period == "yesterday":
        d = today - timedelta(days=1)
        return d.isoformat(), d.isoformat(), "Yesterday"
    if period == "week":
        start = today - timedelta(days=today.weekday())
        return start.isoformat(), today.isoformat(), "This Week"
    if period == "last7":
        start = today - timedelta(days=6)
        return start.isoformat(), today.isoformat(), "Last 7 Days"
    if period == "month":
        start = today.replace(day=1)
        return start.isoformat(), today.isoformat(), "This Month"
    if period == "last_month":
        first = today.replace(day=1)
        last_end = first - timedelta(days=1)
        return (last_end.replace(day=1).isoformat(), last_end.isoformat(),
                "Last Month")
    if period == "year":
        return (today.replace(month=1, day=1).isoformat(), today.isoformat(),
                "This Year")
    if period == "last_year":
        y = today.year - 1
        return f"{y}-01-01", f"{y}-12-31", f"Year {y}"

    frm = frm or today.replace(day=1).isoformat()
    to = to or today.isoformat()
    try:
        datetime.strptime(frm, "%Y-%m-%d")
        datetime.strptime(to, "%Y-%m-%d")
    except ValueError:
        raise ApiError("Dates must be in YYYY-MM-DD format.")
    if frm > to:
        frm, to = to, frm
    return frm, to, f"{frm} to {to}"


GROUP_SQL = {
    "day": "date({col})",
    "week": "strftime('%Y-W%W', {col})",
    "month": "strftime('%Y-%m', {col})",
    "year": "strftime('%Y', {col})",
}


def pick_group(frm, to, requested):
    if requested in GROUP_SQL:
        return requested
    days = (datetime.strptime(to, "%Y-%m-%d") - datetime.strptime(frm, "%Y-%m-%d")).days
    if days <= 31:
        return "day"
    if days <= 120:
        return "week"
    if days <= 1100:
        return "month"
    return "year"


def money(v):
    return round(float(v or 0), 2)


# ---------------------------------------------------------------------------
# Stock value at a point in time
# ---------------------------------------------------------------------------
def stock_snapshot(before_ts):
    """
    Stock position immediately BEFORE `before_ts` ("YYYY-MM-DD HH:MM:SS").

    It is reconstructed from the live quantity minus every movement recorded
    from that moment onwards, so no nightly job or snapshot table is needed.
    Values are priced at today's retail (sale) and cost price.
    """
    # A shelf cannot hold less than nothing, so each item's reconstructed
    # quantity is floored at zero. Without that, a ledger that has been
    # tampered with could make a whole day's opening position come out
    # negative, which would be nonsense on a report.
    row = db.query(
        """SELECT
             COALESCE(SUM(MAX(p.stock_qty - COALESCE(m.delta,0), 0) * p.sale_price),0) AS retail_value,
             COALESCE(SUM(MAX(p.stock_qty - COALESCE(m.delta,0), 0) * p.cost_price),0) AS cost_value,
             COALESCE(SUM(MAX(p.stock_qty - COALESCE(m.delta,0), 0)),0)                AS units
           FROM products p
           LEFT JOIN (SELECT product_id, SUM(change_qty) AS delta
                        FROM stock_movements WHERE date >= ?
                       GROUP BY product_id) m ON m.product_id = p.id
           WHERE p.active = 1""",
        (before_ts,), one=True,
    )
    return {
        "retail_value": money(row["retail_value"]),
        "cost_value": money(row["cost_value"]),
        "units": money(row["units"]),
    }


def morning_of(day_iso):
    """Stock position at the start of a day."""
    return stock_snapshot(f"{day_iso} 00:00:00")


def evening_of(day_iso):
    """Stock position at the end of a day."""
    nxt = (datetime.strptime(day_iso, "%Y-%m-%d") + timedelta(days=1)).date()
    return stock_snapshot(f"{nxt.isoformat()} 00:00:00")


# ---------------------------------------------------------------------------
# Main endpoint
# ---------------------------------------------------------------------------
@route("GET", "/data/reports/generate", perm="reports.view")
def generate(ctx):
    rtype = ctx.str_("type", "sales")
    period = ctx.str_("period", "month")
    frm, to, label = resolve_range(period, ctx.str_("from"), ctx.str_("to"))
    group = pick_group(frm, to, ctx.str_("group"))
    can_profit = auth.has_perm(ctx.user, "reports.profit")

    builders = {
        "sales": _sales_report,
        "profit": _profit_report,
        "purchase": _purchase_report,
        "return": _return_report,
        "product": _product_report,
        "stock": _stock_report,
        "user": _user_report,
        "category": _category_report,
        "payment": _payment_report,
    }
    builder = builders.get(rtype)
    if builder is None:
        raise ApiError(f"There is no report called '{rtype}'.")
    if rtype == "profit" and not can_profit:
        raise ApiError("You do not have permission to view the profit report.", 403)

    data = builder(frm, to, group, can_profit)
    data.update({
        "type": rtype,
        "period": period,
        "from": frm,
        "to": to,
        "range_label": label,
        "group": group,
        "generated_at": db.now(),
        "generated_by": ctx.user.get("full_name") or ctx.user.get("username"),
        "shop": db.get_settings(),
        "can_profit": can_profit,
    })
    return data


# ---------------------------------------------------------------------------
# Sales report
# ---------------------------------------------------------------------------
def _returns_by_bucket(frm, to, group):
    expr = GROUP_SQL[group].format(col="r.date")
    rows = db.query(
        f"""SELECT {expr} AS period, COUNT(*) AS returns_count,
                   COALESCE(SUM(r.total),0)      AS returns_total,
                   COALESCE(SUM(r.cost_total),0) AS returns_cost
            FROM returns r WHERE date(r.date) BETWEEN ? AND ?
            GROUP BY period""",
        (frm, to),
    )
    return {r["period"]: r for r in rows}


def _sales_report(frm, to, group, can_profit):
    expr = GROUP_SQL[group].format(col="s.date")
    rows = db.query(
        f"""SELECT {expr}                        AS period,
                   COUNT(*)                      AS invoices,
                   COALESCE(SUM(s.subtotal),0)   AS subtotal,
                   COALESCE(SUM(s.discount),0)   AS discount,
                   COALESCE(SUM(s.tax),0)        AS tax,
                   COALESCE(SUM(s.total),0)      AS gross,
                   COALESCE(SUM(s.cost_total),0) AS cost
            FROM sales s
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY period ORDER BY period""",
        (frm, to),
    )
    returns_map = _returns_by_bucket(frm, to, group)

    daily = group == "day"
    stock_cache = {}

    for r in rows:
        ret = returns_map.get(r["period"], {})
        for k in ("subtotal", "discount", "tax", "gross", "cost"):
            r[k] = money(r[k])
        r["returns"] = money(ret.get("returns_total", 0))
        r["net"] = money(r["gross"] - r["returns"])
        r["avg_bill"] = money(r["net"] / r["invoices"] if r["invoices"] else 0)
        net_cost = money(r["cost"] - money(ret.get("returns_cost", 0)))
        r["cost"] = net_cost
        r["profit"] = money(r["net"] - net_cost) if can_profit else None
        if daily and len(rows) <= 62:
            day = r["period"]
            if day not in stock_cache:
                stock_cache[day] = (morning_of(day), evening_of(day))
            r["morning_stock"] = stock_cache[day][0]["retail_value"]
            r["evening_stock"] = stock_cache[day][1]["retail_value"]

    units = db.query(
        f"""SELECT COALESCE(SUM(si.qty),0) AS units
            FROM sale_items si JOIN sales s ON s.id = si.sale_id
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?""",
        (frm, to), one=True,
    )["units"]

    totals = _accumulate(rows, ["invoices", "subtotal", "discount", "tax",
                                "gross", "returns", "net", "cost", "profit"])
    totals["units"] = round(units, 2)
    totals["avg_bill"] = money(
        totals["net"] / totals["invoices"] if totals["invoices"] else 0
    )

    # ---- opening / closing stock for the whole range ----------------------
    opening = morning_of(frm)
    closing = evening_of(to)

    columns = [
        {"key": "period", "label": "Period", "type": "text"},
        {"key": "invoices", "label": "Invoices", "type": "int"},
        {"key": "subtotal", "label": "Subtotal", "type": "money"},
        {"key": "discount", "label": "Discount", "type": "money"},
        {"key": "tax", "label": "Tax", "type": "money"},
        {"key": "gross", "label": "Gross Sale", "type": "money"},
        {"key": "returns", "label": "Returns", "type": "money"},
        {"key": "net", "label": "Net Sale", "type": "money"},
        {"key": "avg_bill", "label": "Avg Bill", "type": "money"},
    ]
    if daily and len(rows) <= 62:
        columns += [
            {"key": "morning_stock", "label": "Morning Stock (Retail)",
             "type": "money"},
            {"key": "evening_stock", "label": "Evening Stock (Retail)",
             "type": "money"},
        ]
    if can_profit:
        columns += [
            {"key": "cost", "label": "Cost", "type": "money"},
            {"key": "profit", "label": "Profit", "type": "money"},
        ]

    single_day = frm == to
    stock_cards = [
        {"label": "Morning Stock Retail Value", "value": opening["retail_value"],
         "type": "money", "accent": "info",
         "sub": ("Opening position on " + frm) if not single_day
                else "Opening position today"},
        {"label": "Evening Stock Retail Value", "value": closing["retail_value"],
         "type": "money", "accent": "info",
         "sub": ("Closing position on " + to) if not single_day
                else "Closing position today"},
        {"label": "Stock Movement", "value": money(
            closing["retail_value"] - opening["retail_value"]), "type": "money",
         "accent": "warn", "sub": "Evening minus morning (retail)"},
    ]

    return {
        "title": "Sales Report",
        "columns": columns,
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["period"], "value": r["net"]} for r in rows],
        "series_label": "Net Sale",
        "cards": stock_cards + _sales_cards(frm, to, can_profit, totals),
        "stock_position": {
            "morning": opening, "evening": closing,
            "morning_date": frm, "evening_date": to,
        },
    }


def _sales_cards(frm, to, can_profit, totals):
    cards = [
        {"label": "Gross Sale", "value": totals["gross"], "type": "money"},
        {"label": "Returns", "value": totals["returns"], "type": "money",
         "accent": "bad"},
        {"label": "Net Sale", "value": totals["net"], "type": "money",
         "accent": "good"},
        {"label": "Invoices", "value": totals["invoices"], "type": "int"},
        {"label": "Avg Bill", "value": totals["avg_bill"], "type": "money"},
        {"label": "Discount Given", "value": totals["discount"], "type": "money"},
    ]
    if can_profit:
        margin = (round(totals["profit"] / totals["net"] * 100, 1)
                  if totals["net"] else 0)
        cards.insert(3, {"label": "Profit", "value": totals["profit"],
                         "type": "money", "sub": f"{margin}% margin",
                         "accent": "good"})
    return cards


# ---------------------------------------------------------------------------
# Profit report
# ---------------------------------------------------------------------------
def _profit_report(frm, to, group, can_profit):
    expr = GROUP_SQL[group].format(col="s.date")
    rows = db.query(
        f"""SELECT {expr}                        AS period,
                   COUNT(*)                      AS invoices,
                   COALESCE(SUM(s.total),0)      AS gross,
                   COALESCE(SUM(s.cost_total),0) AS cost,
                   COALESCE(SUM(s.discount),0)   AS discount
            FROM sales s
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY period ORDER BY period""",
        (frm, to),
    )
    returns_map = _returns_by_bucket(frm, to, group)
    for r in rows:
        ret = returns_map.get(r["period"], {})
        r["gross"] = money(r["gross"])
        r["discount"] = money(r["discount"])
        r["returns"] = money(ret.get("returns_total", 0))
        r["sale"] = money(r["gross"] - r["returns"])
        r["cost"] = money(money(r["cost"]) - money(ret.get("returns_cost", 0)))
        r["profit"] = money(r["sale"] - r["cost"])
        r["margin"] = round(r["profit"] / r["sale"] * 100, 1) if r["sale"] else 0

    totals = _accumulate(rows, ["invoices", "gross", "returns", "sale", "cost",
                                "discount", "profit"])
    totals["margin"] = (round(totals["profit"] / totals["sale"] * 100, 1)
                        if totals["sale"] else 0)

    best = db.query(
        f"""SELECT si.product_name AS name,
                   SUM(si.qty - si.returned_qty) AS qty,
                   SUM(si.total * (CASE WHEN si.qty > 0
                        THEN (si.qty - si.returned_qty) / si.qty ELSE 0 END)) AS sale,
                   SUM(si.cost_price * (si.qty - si.returned_qty)) AS cost
            FROM sale_items si JOIN sales s ON s.id = si.sale_id
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY si.product_name
            HAVING qty > 0
            ORDER BY (sale - cost) DESC LIMIT 20""",
        (frm, to),
    )
    for r in best:
        for k in ("qty", "sale", "cost"):
            r[k] = money(r[k])
        r["profit"] = money(r["sale"] - r["cost"])

    return {
        "title": "Profit & Loss Report",
        "columns": [
            {"key": "period", "label": "Period", "type": "text"},
            {"key": "invoices", "label": "Invoices", "type": "int"},
            {"key": "gross", "label": "Gross Sale", "type": "money"},
            {"key": "returns", "label": "Returns", "type": "money"},
            {"key": "sale", "label": "Net Sale", "type": "money"},
            {"key": "cost", "label": "Cost (COGS)", "type": "money"},
            {"key": "discount", "label": "Discount", "type": "money"},
            {"key": "profit", "label": "Gross Profit", "type": "money"},
            {"key": "margin", "label": "Margin %", "type": "percent"},
        ],
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["period"], "value": r["profit"]} for r in rows],
        "series_label": "Profit",
        "cards": [
            {"label": "Net Sale", "value": totals["sale"], "type": "money"},
            {"label": "Total Cost", "value": totals["cost"], "type": "money"},
            {"label": "Gross Profit", "value": totals["profit"], "type": "money",
             "accent": "good"},
            {"label": "Margin", "value": totals["margin"], "type": "percent"},
            {"label": "Returns", "value": totals["returns"], "type": "money",
             "accent": "bad"},
        ],
        "extra_table": {
            "title": "Most profitable products",
            "columns": [
                {"key": "name", "label": "Product", "type": "text"},
                {"key": "qty", "label": "Qty", "type": "num"},
                {"key": "sale", "label": "Sale", "type": "money"},
                {"key": "cost", "label": "Cost", "type": "money"},
                {"key": "profit", "label": "Profit", "type": "money"},
            ],
            "rows": best,
        },
    }


# ---------------------------------------------------------------------------
# Purchase report
# ---------------------------------------------------------------------------
def _purchase_report(frm, to, group, can_profit):
    expr = GROUP_SQL[group].format(col="p.date")
    rows = db.query(
        f"""SELECT {expr}                      AS period,
                   COUNT(*)                    AS purchases,
                   COALESCE(SUM(p.subtotal),0) AS subtotal,
                   COALESCE(SUM(p.discount),0) AS discount,
                   COALESCE(SUM(p.total),0)    AS total,
                   COALESCE(SUM(p.paid),0)     AS paid
            FROM purchases p
            WHERE date(p.date) BETWEEN ? AND ?
            GROUP BY period ORDER BY period""",
        (frm, to),
    )
    for r in rows:
        for k in ("subtotal", "discount", "total", "paid"):
            r[k] = money(r[k])
        r["balance"] = money(r["total"] - r["paid"])

    totals = _accumulate(rows, ["purchases", "subtotal", "discount", "total",
                                "paid", "balance"])
    by_supplier = db.query(
        """SELECT COALESCE(s.name,'-') AS supplier, COUNT(*) AS purchases,
                  COALESCE(SUM(p.total),0) AS total
           FROM purchases p LEFT JOIN suppliers s ON s.id = p.supplier_id
           WHERE date(p.date) BETWEEN ? AND ?
           GROUP BY supplier ORDER BY total DESC LIMIT 15""",
        (frm, to),
    )
    for r in by_supplier:
        r["total"] = money(r["total"])

    return {
        "title": "Purchase Report",
        "columns": [
            {"key": "period", "label": "Period", "type": "text"},
            {"key": "purchases", "label": "Purchases", "type": "int"},
            {"key": "subtotal", "label": "Subtotal", "type": "money"},
            {"key": "discount", "label": "Discount", "type": "money"},
            {"key": "total", "label": "Net Purchase", "type": "money"},
            {"key": "paid", "label": "Paid", "type": "money"},
            {"key": "balance", "label": "Balance", "type": "money"},
        ],
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["period"], "value": r["total"]} for r in rows],
        "series_label": "Purchase",
        "cards": [
            {"label": "Total Purchase", "value": totals["total"], "type": "money"},
            {"label": "Purchases", "value": totals["purchases"], "type": "int"},
            {"label": "Paid", "value": totals["paid"], "type": "money"},
            {"label": "Balance Payable", "value": totals["balance"],
             "type": "money", "accent": "warn"},
        ],
        "extra_table": {
            "title": "Purchases by supplier",
            "columns": [
                {"key": "supplier", "label": "Supplier", "type": "text"},
                {"key": "purchases", "label": "Purchases", "type": "int"},
                {"key": "total", "label": "Amount", "type": "money"},
            ],
            "rows": by_supplier,
        },
    }


# ---------------------------------------------------------------------------
# Return report
# ---------------------------------------------------------------------------
def _return_report(frm, to, group, can_profit):
    expr = GROUP_SQL[group].format(col="r.date")
    rows = db.query(
        f"""SELECT {expr}                        AS period,
                   COUNT(*)                      AS returns_count,
                   COALESCE(SUM(r.subtotal),0)   AS subtotal,
                   COALESCE(SUM(r.total),0)      AS total,
                   COALESCE(SUM(r.cost_total),0) AS cost,
                   COALESCE(SUM(CASE WHEN r.return_type='full' THEN 1 ELSE 0 END),0) AS full_returns,
                   COALESCE(SUM(CASE WHEN r.return_type='partial' THEN 1 ELSE 0 END),0) AS partial_returns
            FROM returns r
            WHERE date(r.date) BETWEEN ? AND ?
            GROUP BY period ORDER BY period""",
        (frm, to),
    )
    for r in rows:
        for k in ("subtotal", "total", "cost"):
            r[k] = money(r[k])

    totals = _accumulate(rows, ["returns_count", "subtotal", "total", "cost",
                                "full_returns", "partial_returns"])

    by_reason = db.query(
        """SELECT COALESCE(NULLIF(reason,''),'Not specified') AS reason,
                  COUNT(*) AS returns_count, COALESCE(SUM(total),0) AS total
           FROM returns WHERE date(date) BETWEEN ? AND ?
           GROUP BY reason ORDER BY total DESC""",
        (frm, to),
    )
    for r in by_reason:
        r["total"] = money(r["total"])

    by_product = db.query(
        """SELECT ri.product_name AS name, SUM(ri.qty) AS qty,
                  SUM(ri.total) AS total
           FROM return_items ri JOIN returns r ON r.id = ri.return_id
           WHERE date(r.date) BETWEEN ? AND ?
           GROUP BY ri.product_name ORDER BY total DESC LIMIT 20""",
        (frm, to),
    )
    for r in by_product:
        r["qty"] = money(r["qty"])
        r["total"] = money(r["total"])

    return {
        "title": "Return Report",
        "columns": [
            {"key": "period", "label": "Period", "type": "text"},
            {"key": "returns_count", "label": "Returns", "type": "int"},
            {"key": "full_returns", "label": "Full", "type": "int"},
            {"key": "partial_returns", "label": "Partial", "type": "int"},
            {"key": "subtotal", "label": "Items Value", "type": "money"},
            {"key": "total", "label": "Refunded", "type": "money"},
        ],
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["period"], "value": r["total"]} for r in rows],
        "series_label": "Refunded",
        "cards": [
            {"label": "Total Refunded", "value": totals["total"], "type": "money",
             "accent": "bad"},
            {"label": "Return Invoices", "value": totals["returns_count"],
             "type": "int"},
            {"label": "Full Returns", "value": totals["full_returns"], "type": "int"},
            {"label": "Partial Returns", "value": totals["partial_returns"],
             "type": "int"},
        ],
        "extra_table": {
            "title": "Most returned products",
            "columns": [
                {"key": "name", "label": "Product", "type": "text"},
                {"key": "qty", "label": "Qty", "type": "num"},
                {"key": "total", "label": "Refunded", "type": "money"},
            ],
            "rows": by_product,
        },
        "second_table": {
            "title": "Reasons for return",
            "columns": [
                {"key": "reason", "label": "Reason", "type": "text"},
                {"key": "returns_count", "label": "Returns", "type": "int"},
                {"key": "total", "label": "Refunded", "type": "money"},
            ],
            "rows": by_reason,
        },
    }


# ---------------------------------------------------------------------------
# Product / stock / user / category / payment
# ---------------------------------------------------------------------------
def _product_report(frm, to, group, can_profit):
    rows = db.query(
        f"""SELECT si.product_name            AS name,
                   COALESCE(c.name,'-')       AS category,
                   SUM(si.qty)                AS qty_sold,
                   SUM(si.returned_qty)       AS qty_returned,
                   COUNT(DISTINCT s.id)       AS invoices,
                   SUM(si.total)              AS gross,
                   SUM(si.cost_price*si.qty)  AS cost,
                   COALESCE(p.stock_qty, 0)   AS stock_left
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            LEFT JOIN products p   ON p.id = si.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY si.product_name, category, stock_left
            ORDER BY gross DESC LIMIT 300""",
        (frm, to),
    )
    for r in rows:
        r["qty_sold"] = money(r["qty_sold"])
        r["qty_returned"] = money(r["qty_returned"])
        r["qty_net"] = money(r["qty_sold"] - r["qty_returned"])
        r["gross"] = money(r["gross"])
        r["cost"] = money(r["cost"])
        r["stock_left"] = money(r["stock_left"])
        r["profit"] = money(r["gross"] - r["cost"]) if can_profit else None

    keys = (["qty_sold", "qty_returned", "qty_net", "invoices", "gross", "cost"]
            + (["profit"] if can_profit else []))
    totals = _accumulate(rows, keys)

    columns = [
        {"key": "name", "label": "Product", "type": "text"},
        {"key": "category", "label": "Category", "type": "text"},
        {"key": "qty_sold", "label": "Qty Sold", "type": "num"},
        {"key": "qty_returned", "label": "Returned", "type": "num"},
        {"key": "invoices", "label": "Invoices", "type": "int"},
        {"key": "gross", "label": "Sale Amount", "type": "money"},
        {"key": "stock_left", "label": "Stock Left", "type": "num"},
    ]
    if can_profit:
        columns.insert(6, {"key": "cost", "label": "Cost", "type": "money"})
        columns.insert(7, {"key": "profit", "label": "Profit", "type": "money"})

    return {
        "title": "Product wise Sale Report",
        "columns": columns,
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["name"], "value": r["gross"]} for r in rows[:12]],
        "series_label": "Sale",
        "cards": [
            {"label": "Products Sold", "value": len(rows), "type": "int"},
            {"label": "Units Sold", "value": totals["qty_sold"], "type": "num"},
            {"label": "Units Returned", "value": totals["qty_returned"],
             "type": "num", "accent": "bad"},
            {"label": "Sale Amount", "value": totals["gross"], "type": "money"},
        ],
    }


def _stock_report(frm, to, group, can_profit):
    rows = db.query(
        """SELECT p.name, p.barcode, COALESCE(c.name,'-') AS category, p.unit,
                  p.stock_qty, p.low_stock_alert, p.cost_price, p.sale_price,
                  ROUND(p.stock_qty*p.cost_price,2) AS cost_value,
                  ROUND(p.stock_qty*p.sale_price,2) AS retail_value,
                  CASE WHEN p.stock_qty <= 0 THEN 'Out of Stock'
                       WHEN p.stock_qty <= p.low_stock_alert THEN 'Low Stock'
                       ELSE 'OK' END AS status
           FROM products p LEFT JOIN categories c ON c.id = p.category_id
           WHERE p.active = 1
           ORDER BY p.stock_qty ASC"""
    )
    totals = _accumulate(rows, ["stock_qty", "cost_value", "retail_value"])
    totals["potential_profit"] = money(totals["retail_value"] - totals["cost_value"])
    out = sum(1 for r in rows if r["status"] == "Out of Stock")
    low = sum(1 for r in rows if r["status"] == "Low Stock")

    opening = morning_of(frm)
    closing = evening_of(to)

    return {
        "title": "Current Stock Report",
        "note": "The stock list always shows today's position; the morning and "
                "evening values follow the selected date range.",
        "columns": [
            {"key": "name", "label": "Product", "type": "text"},
            {"key": "category", "label": "Category", "type": "text"},
            {"key": "stock_qty", "label": "Stock", "type": "num"},
            {"key": "unit", "label": "Unit", "type": "text"},
            {"key": "cost_price", "label": "Cost", "type": "money"},
            {"key": "sale_price", "label": "Retail Price", "type": "money"},
            {"key": "cost_value", "label": "Value (Cost)", "type": "money"},
            {"key": "retail_value", "label": "Value (Retail)", "type": "money"},
            {"key": "status", "label": "Status", "type": "status"},
        ],
        "rows": rows,
        "totals": totals,
        "series": [],
        "series_label": "",
        "cards": [
            {"label": "Morning Stock Retail Value", "value": opening["retail_value"],
             "type": "money", "accent": "info", "sub": "Opening on " + frm},
            {"label": "Evening Stock Retail Value", "value": closing["retail_value"],
             "type": "money", "accent": "info", "sub": "Closing on " + to},
            {"label": "Total Products", "value": len(rows), "type": "int"},
            {"label": "Stock Value (Cost)", "value": totals["cost_value"],
             "type": "money"},
            {"label": "Stock Value (Retail)", "value": totals["retail_value"],
             "type": "money"},
            {"label": "Low Stock", "value": low, "type": "int", "accent": "warn"},
            {"label": "Out of Stock", "value": out, "type": "int", "accent": "bad"},
        ],
        "stock_position": {
            "morning": opening, "evening": closing,
            "morning_date": frm, "evening_date": to,
        },
    }


def _user_report(frm, to, group, can_profit):
    rows = db.query(
        f"""SELECT COALESCE(u.full_name, u.username, 'Deleted user') AS user_name,
                   COALESCE(u.role,'-')          AS role,
                   COUNT(*)                      AS invoices,
                   COALESCE(SUM(s.total),0)      AS gross,
                   COALESCE(SUM(s.returned_total),0) AS returns,
                   COALESCE(SUM(s.discount),0)   AS discount,
                   COALESCE(SUM(s.cost_total),0) AS cost
            FROM sales s LEFT JOIN users u ON u.id = s.user_id
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY s.user_id ORDER BY gross DESC""",
        (frm, to),
    )
    for r in rows:
        for k in ("gross", "returns", "discount", "cost"):
            r[k] = money(r[k])
        r["net"] = money(r["gross"] - r["returns"])
        r["avg_bill"] = money(r["net"] / r["invoices"] if r["invoices"] else 0)
        r["profit"] = money(r["net"] - r["cost"]) if can_profit else None

    keys = (["invoices", "gross", "returns", "net", "discount"]
            + (["profit"] if can_profit else []))
    totals = _accumulate(rows, keys)

    columns = [
        {"key": "user_name", "label": "User", "type": "text"},
        {"key": "role", "label": "Role", "type": "text"},
        {"key": "invoices", "label": "Invoices", "type": "int"},
        {"key": "gross", "label": "Gross Sale", "type": "money"},
        {"key": "returns", "label": "Returns", "type": "money"},
        {"key": "net", "label": "Net Sale", "type": "money"},
        {"key": "avg_bill", "label": "Avg Bill", "type": "money"},
        {"key": "discount", "label": "Discount", "type": "money"},
    ]
    if can_profit:
        columns.append({"key": "profit", "label": "Profit", "type": "money"})

    return {
        "title": "Cashier wise Sale Report",
        "columns": columns,
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["user_name"], "value": r["net"]} for r in rows],
        "series_label": "Net Sale",
        "cards": [
            {"label": "Active Cashiers", "value": len(rows), "type": "int"},
            {"label": "Net Sale", "value": totals["net"], "type": "money"},
            {"label": "Invoices", "value": totals["invoices"], "type": "int"},
        ],
    }


def _category_report(frm, to, group, can_profit):
    rows = db.query(
        f"""SELECT COALESCE(c.name,'Uncategorised') AS category,
                   SUM(si.qty)                      AS qty,
                   SUM(si.total)                    AS sale,
                   SUM(si.cost_price*si.qty)        AS cost
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            LEFT JOIN products p   ON p.id = si.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY COALESCE(c.name,'Uncategorised') ORDER BY sale DESC""",
        (frm, to),
    )
    for r in rows:
        r["qty"] = money(r["qty"])
        r["sale"] = money(r["sale"])
        r["cost"] = money(r["cost"])
        r["profit"] = money(r["sale"] - r["cost"]) if can_profit else None
    grand = sum(r["sale"] for r in rows) or 1
    for r in rows:
        r["share"] = round(r["sale"] / grand * 100, 1)

    keys = ["qty", "sale"] + (["profit"] if can_profit else [])
    totals = _accumulate(rows, keys)

    columns = [
        {"key": "category", "label": "Category", "type": "text"},
        {"key": "qty", "label": "Qty", "type": "num"},
        {"key": "sale", "label": "Sale", "type": "money"},
        {"key": "share", "label": "Share %", "type": "percent"},
    ]
    if can_profit:
        columns.insert(3, {"key": "profit", "label": "Profit", "type": "money"})

    return {
        "title": "Category wise Sale Report",
        "columns": columns,
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["category"], "value": r["sale"]} for r in rows],
        "series_label": "Sale",
        "cards": [
            {"label": "Categories", "value": len(rows), "type": "int"},
            {"label": "Total Sale", "value": totals["sale"], "type": "money"},
        ],
    }


def _payment_report(frm, to, group, can_profit):
    rows = db.query(
        f"""SELECT s.payment_method AS method, COUNT(*) AS invoices,
                   COALESCE(SUM(s.total),0) AS total,
                   COALESCE(SUM(s.paid),0) AS received,
                   COALESCE(SUM(s.change_amount),0) AS change_given
            FROM sales s
            WHERE {LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY s.payment_method ORDER BY total DESC""",
        (frm, to),
    )
    for r in rows:
        for k in ("total", "received", "change_given"):
            r[k] = money(r[k])
    grand = sum(r["total"] for r in rows) or 1
    for r in rows:
        r["share"] = round(r["total"] / grand * 100, 1)

    totals = _accumulate(rows, ["invoices", "total", "received", "change_given"])
    return {
        "title": "Payment Method Report",
        "columns": [
            {"key": "method", "label": "Payment Method", "type": "text"},
            {"key": "invoices", "label": "Invoices", "type": "int"},
            {"key": "total", "label": "Amount", "type": "money"},
            {"key": "share", "label": "Share %", "type": "percent"},
        ],
        "rows": rows,
        "totals": totals,
        "series": [{"label": r["method"], "value": r["total"]} for r in rows],
        "series_label": "Amount",
        "cards": [
            {"label": "Total Collected", "value": totals["total"], "type": "money"},
            {"label": "Invoices", "value": totals["invoices"], "type": "int"},
        ],
    }


def _accumulate(rows, keys):
    out = {}
    for k in keys:
        total = 0.0
        for r in rows:
            v = r.get(k)
            if isinstance(v, (int, float)):
                total += v
        out[k] = round(total, 2)
    return out


# ---------------------------------------------------------------------------
# Stock position endpoint (used by the dashboard)
# ---------------------------------------------------------------------------
@route("GET", "/data/reports/stock-position", perm="reports.view")
def stock_position(ctx):
    day = ctx.str_("date") or db.today()
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        raise ApiError("Dates must be in YYYY-MM-DD format.")
    return {"date": day, "morning": morning_of(day), "evening": evening_of(day)}


@route("GET", "/data/reports/invoices", perm="reports.view")
def invoices_report(ctx):
    frm, to, label = resolve_range(
        ctx.str_("period", "month"), ctx.str_("from"), ctx.str_("to")
    )
    rows = db.query(
        """SELECT s.invoice_no, s.date, s.customer_name, s.payment_method,
                  s.subtotal, s.discount, s.tax, s.total, s.returned_total,
                  s.status, COALESCE(u.full_name, u.username,'-') AS cashier,
                  (SELECT COUNT(*) FROM sale_items si WHERE si.sale_id=s.id) AS items
           FROM sales s LEFT JOIN users u ON u.id = s.user_id
           WHERE date(s.date) BETWEEN ? AND ?
           ORDER BY s.id DESC LIMIT 2000""",
        (frm, to),
    )
    return {"rows": rows, "from": frm, "to": to, "range_label": label,
            "shop": db.get_settings(), "generated_at": db.now()}
