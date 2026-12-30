"""
Widow List endpoints.

A register of the widows who receive a monthly grocery allowance from the
shop: identity details plus the amount allotted to each one every month.
"""
import re
from datetime import datetime

from .. import database as db
from ..router import ApiError, route

CNIC_PATTERN = re.compile(r"^\d{5}-?\d{7}-?\d$")


def _clean_cnic(value):
    """Accept 3520112345671 or 35201-1234567-1 and store it formatted."""
    digits = re.sub(r"\D", "", value or "")
    if not digits:
        return ""
    if len(digits) != 13:
        raise ApiError(
            "The ID card number must have 13 digits, for example 35201-1234567-1."
        )
    return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"


def current_month():
    return datetime.now().strftime("%Y-%m")


def month_label(month):
    try:
        return datetime.strptime(month + "-01", "%Y-%m-%d").strftime("%B %Y")
    except ValueError:
        return month


def monthly_usage(month=None):
    """
    How much grocery each widow has taken in a month.

    Returns {widow_id: {"used": .., "invoices": .., "last_date": ..}}.
    A returned invoice is netted off, so a refund frees the allowance again.
    """
    month = month or current_month()
    rows = db.query(
        """SELECT s.widow_id                                       AS widow_id,
                  COALESCE(SUM(s.total - s.returned_total), 0)     AS used,
                  COUNT(*)                                         AS invoices,
                  MAX(s.date)                                      AS last_date
           FROM sales s
           WHERE s.widow_id IS NOT NULL AND s.status <> 'cancelled'
             AND strftime('%Y-%m', s.date) = ?
           GROUP BY s.widow_id""",
        (month,),
    )
    return {r["widow_id"]: r for r in rows}


def decorate(widow, usage, month):
    """Attach this month's figures to one widow record."""
    stat = usage.get(widow["id"], {})
    used = round(stat.get("used", 0) or 0, 2)
    allowed = round(widow["monthly_amount"] or 0, 2)
    widow["month"] = month
    widow["month_label"] = month_label(month)
    widow["month_used"] = used
    widow["month_invoices"] = stat.get("invoices", 0)
    widow["month_last_date"] = stat.get("last_date", "")
    widow["month_remaining"] = round(max(0.0, allowed - used), 2)
    widow["month_over"] = round(max(0.0, used - allowed), 2)
    widow["month_percent"] = round(used / allowed * 100, 1) if allowed else 0.0
    return widow


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------
@route("GET", "/data/widows/list", perm="widows.view")
def listing(ctx):
    term = ctx.str_("q")
    status = ctx.str_("status", "active")
    sort = ctx.str_("sort", "name")
    limit = min(ctx.int_("limit", 1000), 5000)

    where = ["1=1"]
    params = []
    if status in ("active", "inactive"):
        where.append("w.status = ?")
        params.append(status)
    if term:
        where.append("(w.widow_name LIKE ? OR w.id_card_number LIKE ? "
                     "OR w.hospital_copy_number LIKE ? OR w.phone LIKE ? "
                     "OR w.address LIKE ?)")
        params += [f"%{term}%"] * 5
    clause = " AND ".join(where)

    order = {
        "name": "w.widow_name ASC",
        "amount_desc": "w.monthly_amount DESC",
        "amount_asc": "w.monthly_amount ASC",
        "newest": "w.id DESC",
    }.get(sort, "w.widow_name ASC")

    rows = db.query(
        f"SELECT w.* FROM widows w WHERE {clause} ORDER BY {order} LIMIT ?",
        tuple(params) + (limit,),
    )

    month = ctx.str_("month") or current_month()
    usage = monthly_usage(month)
    for row in rows:
        decorate(row, usage, month)
    summary = db.query(
        f"""SELECT COUNT(*) AS widows,
                   COALESCE(SUM(w.monthly_amount),0) AS monthly_total,
                   COALESCE(AVG(w.monthly_amount),0) AS average_amount,
                   COALESCE(MAX(w.monthly_amount),0) AS highest
            FROM widows w WHERE {clause}""",
        tuple(params), one=True,
    )
    summary["monthly_total"] = round(summary["monthly_total"], 2)
    summary["average_amount"] = round(summary["average_amount"], 2)
    summary["yearly_total"] = round(summary["monthly_total"] * 12, 2)
    summary["month"] = month
    summary["month_label"] = month_label(month)
    summary["used_total"] = round(sum(r["month_used"] for r in rows), 2)
    summary["remaining_total"] = round(sum(r["month_remaining"] for r in rows), 2)
    summary["over_total"] = round(sum(r["month_over"] for r in rows), 2)
    summary["taken_count"] = sum(1 for r in rows if r["month_used"] > 0)

    counts = db.query(
        """SELECT COALESCE(SUM(CASE WHEN status='active'   THEN 1 ELSE 0 END),0) AS active,
                  COALESCE(SUM(CASE WHEN status='inactive' THEN 1 ELSE 0 END),0) AS inactive,
                  COUNT(*) AS total
           FROM widows""",
        one=True,
    )

    return {"widows": rows, "summary": summary, "counts": counts,
            "months": recent_months(), "settings": db.get_settings()}


def recent_months(count=13):
    """The current month and the ones before it, for the month picker."""
    now = datetime.now()
    out = []
    year, mon = now.year, now.month
    for _ in range(count):
        key = f"{year:04d}-{mon:02d}"
        out.append({"key": key, "label": month_label(key)})
        mon -= 1
        if mon == 0:
            mon, year = 12, year - 1
    return out


@route("GET", "/data/widows/detail", perm="widows.view")
def detail(ctx):
    row = db.query("SELECT * FROM widows WHERE id=?", (ctx.int_("id"),), one=True)
    if not row:
        raise ApiError("This record was not found.", 404)
    month = ctx.str_("month") or current_month()
    decorate(row, monthly_usage(month), month)
    return {"widow": row, "purchases": _purchases(row["id"], month),
            "history": _month_history(row["id"]),
            "months": recent_months()}


def _purchases(widow_id, month):
    """Every bill this widow took in the given month."""
    return db.query(
        """SELECT s.id, s.invoice_no, s.date, s.total, s.returned_total,
                  ROUND(s.total - s.returned_total, 2) AS net_total,
                  s.payment_method, s.status,
                  COALESCE(u.full_name, u.username, '-') AS cashier,
                  (SELECT COUNT(*) FROM sale_items si
                    WHERE si.sale_id = s.id) AS item_count
           FROM sales s LEFT JOIN users u ON u.id = s.user_id
           WHERE s.widow_id = ? AND s.status <> 'cancelled'
             AND strftime('%Y-%m', s.date) = ?
           ORDER BY s.id DESC""",
        (widow_id, month),
    )


def _month_history(widow_id, months=12):
    """Month by month, how much this widow has taken."""
    rows = db.query(
        """SELECT strftime('%Y-%m', s.date) AS month,
                  COUNT(*) AS invoices,
                  ROUND(COALESCE(SUM(s.total - s.returned_total), 0), 2) AS used
           FROM sales s
           WHERE s.widow_id = ? AND s.status <> 'cancelled'
           GROUP BY month ORDER BY month DESC LIMIT ?""",
        (widow_id, months),
    )
    for r in rows:
        r["month_label"] = month_label(r["month"])
    return rows


@route("GET", "/data/widows/purchases", perm="widows.view")
def purchases(ctx):
    widow = db.query("SELECT * FROM widows WHERE id=?", (ctx.int_("id"),), one=True)
    if not widow:
        raise ApiError("This record was not found.", 404)
    month = ctx.str_("month") or current_month()
    decorate(widow, monthly_usage(month), month)
    return {"widow": widow, "purchases": _purchases(widow["id"], month),
            "settings": db.get_settings()}


# ---------------------------------------------------------------------------
# Create / update
# ---------------------------------------------------------------------------
@route("POST", "/data/widows/save", perm="widows.manage")
def save(ctx):
    wid = ctx.int_("id", 0)
    name = ctx.str_("widow_name")
    if not name:
        raise ApiError("The widow's name is required.")

    cnic = _clean_cnic(ctx.str_("id_card_number"))
    hospital = ctx.str_("hospital_copy_number")
    phone = ctx.str_("phone")
    address = ctx.str_("address")
    amount = ctx.num("monthly_amount", 0)
    note = ctx.str_("note")
    status = ctx.str_("status", "active")
    if status not in ("active", "inactive"):
        status = "active"
    if amount < 0:
        raise ApiError("The monthly amount cannot be negative.")

    if cnic:
        dup = db.query(
            "SELECT id, widow_name FROM widows WHERE id_card_number=? AND id<>?",
            (cnic, wid), one=True,
        )
        if dup:
            raise ApiError(
                f"ID card number {cnic} is already registered "
                f"for {dup['widow_name']}."
            )

    if wid:
        if not db.query("SELECT id FROM widows WHERE id=?", (wid,), one=True):
            raise ApiError("This record was not found.", 404)
        db.execute(
            """UPDATE widows SET widow_name=?, id_card_number=?,
                                 hospital_copy_number=?, phone=?, address=?,
                                 monthly_amount=?, status=?, note=?, updated_at=?
               WHERE id=?""",
            (name, cnic, hospital, phone, address, amount, status, note,
             db.now(), wid),
        )
        db.log(ctx.uid, "widow_update", f"{name} (#{wid})")
        return {"ok": True, "id": wid, "message": f"{name}'s record was updated."}

    wid = db.execute(
        """INSERT INTO widows(widow_name, id_card_number, hospital_copy_number,
                              phone, address, monthly_amount, status, note,
                              created_at, updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (name, cnic, hospital, phone, address, amount, status, note,
         db.now(), db.now()),
    )
    db.log(ctx.uid, "widow_create", f"{name} (#{wid})")
    return {"ok": True, "id": wid, "message": f"{name} was added to the widow list."}


@route("POST", "/data/widows/toggle", perm="widows.manage")
def toggle(ctx):
    wid = ctx.int_("id")
    row = db.query("SELECT * FROM widows WHERE id=?", (wid,), one=True)
    if not row:
        raise ApiError("This record was not found.", 404)
    new_status = "inactive" if row["status"] == "active" else "active"
    db.execute("UPDATE widows SET status=?, updated_at=? WHERE id=?",
               (new_status, db.now(), wid))
    db.log(ctx.uid, "widow_toggle", f"{row['widow_name']} -> {new_status}")
    return {"ok": True, "status": new_status,
            "message": f"{row['widow_name']} was marked {new_status}."}


@route("POST", "/data/widows/delete", perm="widows.manage")
def delete(ctx):
    wid = ctx.int_("id")
    row = db.query("SELECT * FROM widows WHERE id=?", (wid,), one=True)
    if not row:
        raise ApiError("This record was not found.", 404)

    bills = db.query(
        "SELECT COUNT(*) AS c FROM sales WHERE widow_id = ?", (wid,), one=True
    )["c"]
    if bills:
        # Keep the purchase history intact - disable the record instead.
        db.execute("UPDATE widows SET status='inactive', updated_at=? WHERE id=?",
                   (db.now(), wid))
        db.log(ctx.uid, "widow_disable", f"{row['widow_name']} ({bills} bills)")
        return {"ok": True, "disabled": True,
                "message": f"{row['widow_name']} has {bills} bill(s) on record, so "
                           f"the entry was marked INACTIVE instead of deleted, to "
                           f"keep the purchase history."}

    db.execute("DELETE FROM widows WHERE id=?", (wid,))
    db.log(ctx.uid, "widow_delete", row["widow_name"])
    return {"ok": True,
            "message": f"{row['widow_name']} was removed from the widow list."}
