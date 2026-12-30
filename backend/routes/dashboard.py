"""Dashboard summary endpoint."""
from datetime import datetime, timedelta

from .. import auth, database as db
from ..router import route
from .reports import evening_of, morning_of

# A sale that still counts towards turnover. Returns are subtracted
# separately through sales.returned_total.
LIVE = "status <> 'cancelled'"


def _d(dt):
    return dt.strftime("%Y-%m-%d")


@route("GET", "/data/dashboard", perm="dashboard.view")
def dashboard(ctx):
    today = _d(datetime.now())
    yday = _d(datetime.now() - timedelta(days=1))
    month_start = datetime.now().strftime("%Y-%m-01")
    year_start = datetime.now().strftime("%Y-01-01")
    week_start = _d(datetime.now() - timedelta(days=6))

    show_profit = auth.has_perm(ctx.user, "reports.profit")

    def sales_sum(frm, to=None):
        to = to or frm
        row = db.query(
            f"""SELECT COALESCE(SUM(total),0)          AS gross,
                       COALESCE(SUM(returned_total),0) AS returned,
                       COALESCE(SUM(cost_total),0)     AS cost,
                       COALESCE(SUM(discount),0)       AS discount,
                       COUNT(*)                        AS invoices
                FROM sales
                WHERE {LIVE} AND date(date) BETWEEN ? AND ?""",
            (frm, to),
            one=True,
        )
        ret_cost = db.query(
            "SELECT COALESCE(SUM(cost_total),0) AS cost FROM returns "
            "WHERE date(date) BETWEEN ? AND ?",
            (frm, to),
            one=True,
        )["cost"]
        row["total"] = round(row["gross"] - row["returned"], 2)
        row["profit"] = round(row["total"] - (row["cost"] - ret_cost), 2)
        return row

    today_s = sales_sum(today)
    yday_s = sales_sum(yday)
    month_s = sales_sum(month_start, today)
    year_s = sales_sum(year_start, today)
    week_s = sales_sum(week_start, today)

    returns_today = db.query(
        "SELECT COALESCE(SUM(total),0) AS total, COUNT(*) AS cnt FROM returns "
        "WHERE date(date)=?",
        (today,),
        one=True,
    )
    returns_month = db.query(
        "SELECT COALESCE(SUM(total),0) AS total, COUNT(*) AS cnt FROM returns "
        "WHERE date(date) BETWEEN ? AND ?",
        (month_start, today),
        one=True,
    )

    purch_today = db.query(
        "SELECT COALESCE(SUM(total),0) AS total, COUNT(*) AS cnt FROM purchases "
        "WHERE date(date)=?",
        (today,),
        one=True,
    )
    purch_month = db.query(
        "SELECT COALESCE(SUM(total),0) AS total, COUNT(*) AS cnt FROM purchases "
        "WHERE date(date) BETWEEN ? AND ?",
        (month_start, today),
        one=True,
    )

    stock = db.query(
        """SELECT COUNT(*) AS products,
                  COALESCE(SUM(stock_qty * cost_price),0) AS cost_value,
                  COALESCE(SUM(stock_qty * sale_price),0) AS sale_value,
                  COALESCE(SUM(stock_qty),0)              AS units
           FROM products WHERE active=1""",
        one=True,
    )
    low_count = db.query(
        "SELECT COUNT(*) AS c FROM products "
        "WHERE active=1 AND stock_qty > 0 AND stock_qty <= low_stock_alert",
        one=True,
    )["c"]
    out_count = db.query(
        "SELECT COUNT(*) AS c FROM products WHERE active=1 AND stock_qty <= 0",
        one=True,
    )["c"]

    # --- Stock retail value at the start and end of today ---
    morning = morning_of(today)
    evening = evening_of(today)

    # --- 7 day sale trend ---
    trend = []
    for i in range(6, -1, -1):
        day = datetime.now() - timedelta(days=i)
        key = _d(day)
        row = db.query(
            f"""SELECT COALESCE(SUM(total),0) AS gross,
                       COALESCE(SUM(returned_total),0) AS returned,
                       COUNT(*) AS invoices
                FROM sales WHERE {LIVE} AND date(date)=?""",
            (key,),
            one=True,
        )
        trend.append(
            {
                "date": key,
                "label": day.strftime("%d %b"),
                "day": day.strftime("%a"),
                "total": round(row["gross"] - row["returned"], 2),
                "invoices": row["invoices"],
            }
        )

    # --- 12 month trend ---
    monthly = db.query(
        f"""SELECT strftime('%Y-%m', date) AS ym,
                   ROUND(COALESCE(SUM(total),0) - COALESCE(SUM(returned_total),0), 2)
                       AS total,
                   COUNT(*) AS invoices
            FROM sales
            WHERE {LIVE}
              AND date(date) >= date('now','-11 months','start of month')
            GROUP BY ym ORDER BY ym"""
    )

    # --- Top products (this month) ---
    top_products = db.query(
        f"""SELECT si.product_name AS name,
                   SUM(si.qty - si.returned_qty) AS qty,
                   SUM(si.total * (CASE WHEN si.qty > 0
                        THEN (si.qty - si.returned_qty) / si.qty ELSE 0 END)) AS amount
            FROM sale_items si JOIN sales s ON s.id = si.sale_id
            WHERE s.{LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY si.product_name
            HAVING qty > 0
            ORDER BY amount DESC LIMIT 8""",
        (month_start, today),
    )

    # --- Payment method breakdown (today) ---
    payments = db.query(
        f"""SELECT payment_method AS method, COALESCE(SUM(total),0) AS total,
                   COUNT(*) AS invoices
            FROM sales WHERE {LIVE} AND date(date)=?
            GROUP BY payment_method""",
        (today,),
    )

    # --- Category wise sale (this month) ---
    categories = db.query(
        f"""SELECT COALESCE(c.name,'Uncategorised') AS name,
                   COALESCE(SUM(si.total),0)        AS total
            FROM sale_items si
            JOIN sales s     ON s.id = si.sale_id
            LEFT JOIN products p ON p.id = si.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE s.{LIVE} AND date(s.date) BETWEEN ? AND ?
            GROUP BY COALESCE(c.name,'Uncategorised')
            ORDER BY total DESC LIMIT 8""",
        (month_start, today),
    )

    recent_sales = db.query(
        """SELECT s.id, s.invoice_no, s.date, s.total, s.returned_total,
                  s.payment_method, s.customer_name, s.status,
                  COALESCE(u.full_name, u.username,'-') AS cashier
           FROM sales s LEFT JOIN users u ON u.id = s.user_id
           ORDER BY s.id DESC LIMIT 8"""
    )

    recent_returns = db.query(
        """SELECT r.id, r.return_no, r.invoice_no, r.date, r.total, r.return_type,
                  r.reason, COALESCE(u.full_name, u.username,'-') AS user_name
           FROM returns r LEFT JOIN users u ON u.id = r.user_id
           ORDER BY r.id DESC LIMIT 6"""
    )

    low_stock_items = db.query(
        """SELECT p.id, p.name, p.barcode, p.stock_qty, p.low_stock_alert, p.unit,
                  COALESCE(c.name,'-') AS category
           FROM products p LEFT JOIN categories c ON c.id = p.category_id
           WHERE p.active=1 AND p.stock_qty <= p.low_stock_alert
           ORDER BY p.stock_qty ASC LIMIT 10"""
    )

    expiring = db.query(
        """SELECT id, name, expiry_date, stock_qty, unit FROM products
           WHERE active=1 AND expiry_date <> ''
             AND date(expiry_date) <= date('now','+30 days')
           ORDER BY expiry_date ASC LIMIT 10"""
    )

    widows = db.query(
        """SELECT COUNT(*) AS total,
                  COALESCE(SUM(CASE WHEN status='active' THEN 1 ELSE 0 END),0) AS active,
                  COALESCE(SUM(CASE WHEN status='active' THEN monthly_amount
                                    ELSE 0 END),0) AS monthly_total
           FROM widows""",
        one=True,
    )
    widow_month = db.query(
        """SELECT COALESCE(SUM(s.total - s.returned_total), 0) AS used,
                  COUNT(*)                                     AS bills,
                  COUNT(DISTINCT s.widow_id)                   AS widows
           FROM sales s
           WHERE s.widow_id IS NOT NULL AND s.status <> 'cancelled'
             AND strftime('%Y-%m', s.date) = strftime('%Y-%m', 'now', 'localtime')""",
        one=True,
    )

    def growth(curr, prev):
        if prev <= 0:
            return 100.0 if curr > 0 else 0.0
        return round((curr - prev) / prev * 100, 1)

    result = {
        "today": today,
        "kpi": {
            "today_sales": today_s["total"],
            "today_invoices": today_s["invoices"],
            "today_discount": round(today_s["discount"], 2),
            "yesterday_sales": yday_s["total"],
            "sales_growth": growth(today_s["total"], yday_s["total"]),
            "week_sales": week_s["total"],
            "month_sales": month_s["total"],
            "month_invoices": month_s["invoices"],
            "year_sales": year_s["total"],
            "today_returns": round(returns_today["total"], 2),
            "today_return_count": returns_today["cnt"],
            "month_returns": round(returns_month["total"], 2),
            "month_return_count": returns_month["cnt"],
            "today_purchase": round(purch_today["total"], 2),
            "month_purchase": round(purch_month["total"], 2),
            "purchase_count": purch_month["cnt"],
            "total_products": stock["products"],
            "total_units": round(stock["units"], 2),
            "stock_cost_value": round(stock["cost_value"], 2),
            "stock_sale_value": round(stock["sale_value"], 2),
            "morning_stock_value": morning["retail_value"],
            "evening_stock_value": evening["retail_value"],
            "low_stock": low_count,
            "out_of_stock": out_count,
            "widows": widows["active"],
            "widow_monthly_total": round(widows["monthly_total"], 2),
            "widow_month_used": round(widow_month["used"], 2),
            "widow_month_bills": widow_month["bills"],
            "widow_month_taken_by": widow_month["widows"],
            "widow_month_remaining": round(
                max(0.0, widows["monthly_total"] - widow_month["used"]), 2),
            "customers": db.query("SELECT COUNT(*) AS c FROM customers", one=True)["c"],
            "suppliers": db.query("SELECT COUNT(*) AS c FROM suppliers", one=True)["c"],
            "users": db.query("SELECT COUNT(*) AS c FROM users WHERE active=1",
                              one=True)["c"],
        },
        "trend": trend,
        "monthly": monthly,
        "top_products": top_products,
        "payments": payments,
        "categories": categories,
        "recent_sales": recent_sales,
        "recent_returns": recent_returns,
        "low_stock_items": low_stock_items,
        "expiring": expiring,
        "show_profit": show_profit,
        "show_purchase": auth.has_perm(ctx.user, "purchase.view"),
    }

    # What the shop pays for its goods is not for the counter staff: strip the
    # cost figures out of the answer rather than only hiding them on screen.
    if not show_profit:
        result["kpi"].pop("stock_cost_value", None)
    if not result["show_purchase"]:
        result["kpi"].pop("today_purchase", None)
        result["kpi"].pop("month_purchase", None)
        result["kpi"].pop("purchase_count", None)

    if show_profit:
        result["kpi"]["today_profit"] = today_s["profit"]
        result["kpi"]["month_profit"] = month_s["profit"]
        result["kpi"]["year_profit"] = year_s["profit"]
        result["kpi"]["week_profit"] = week_s["profit"]

    return result
