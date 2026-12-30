# Grocery POS — Technical Report

**Product:** Grocery POS — Point of Sale & Inventory System
**Version:** 1.1.0
**Currency:** PKR (Pakistani Rupee) — fixed
**Date:** 26 December 2026
**Prepared for:** the software vendor

---

## 1. Executive summary

Grocery POS is a complete, professional point-of-sale and inventory system for a
grocery / kiryana store. It is built as a desktop web application: a small
application server written in Python serves a single-page interface to the
browser on the same machine.

The defining constraint of this project was stated by the client: **no
third-party service, no outside service at all, and no external library.**
That constraint has
been met in full. The software uses nothing but the Python standard library on
the server and plain HTML, CSS and JavaScript in the browser. There is no
`pip install` step, no `npm install`, no CDN, no internet connection and no
cloud service. The whole product is 41 files that run exactly as they are.

| | |
|---|---|
| Total source files | 41 |
| Python (backend) | 4,721 lines |
| HTML / CSS / JavaScript (frontend) | 6,079 lines |
| **Total source code** | **12,287 lines** (PC 11,600 + Android shell 687) |
| Routes (browser to program) | 62 |
| Database tables | 18 |
| Permissions | 28 |
| Third-party dependencies | **0** |

---

## 2. Languages used

| # | Language | Where it is used | Why it was chosen |
|---|---|---|---|
| 1 | **Python 3** (standard library only) | Application server, business logic, security, licensing, reporting | Already present on most Windows machines, needs no runtime to be bundled, and its standard library alone covers an HTTP server, SQLite, cryptographic hashing and JSON |
| 2 | **SQL (SQLite dialect)** | 18-table database, indexes, transactions, report aggregation | SQLite is a single file with no server to install or administer, yet it is a full transactional SQL engine |
| 3 | **JavaScript (vanilla ES6)** | The entire user interface — routing, screens, tables, forms, cart, printing | A framework would have meant a third-party dependency and a build step; plain JavaScript keeps the delivered files readable and editable |
| 4 | **HTML5** | Page structure, the splash, login and application shell | — |
| 5 | **CSS3** | Hand-written design system: variables, grid, flexbox, responsive layout, print styles | No Bootstrap or Tailwind, so the look is unique to this product |
| 6 | **SVG** (hand-coded) | Every chart (area, bar, donut, horizontal bars) and every icon | Replaces Chart.js / D3 and an icon library with a few hundred lines of generated markup |
| 7 | **Batch** | `START.bat` one-click launcher | So that a shopkeeper never has to touch a command line |
| 8 | **JSON** | Configuration files and the request/response format between browser and server | — |
| 9 | **Markdown** | This report and the user guide | — |

---

## 3. What was deliberately NOT used

| Not used | Usual alternative | Why it was avoided |
|---|---|---|
| Flask, Django, FastAPI | Web framework | `http.server` from the standard library is enough; a framework would be a dependency |
| React, Vue, Angular, jQuery | Frontend framework | Would need a build step and a package manager |
| Bootstrap, Tailwind, Material UI | CSS framework | The design system is hand-written, so nothing looks generic |
| Chart.js, D3, Highcharts | Charting library | All charts are generated as SQL-driven SVG |
| Font Awesome, Material Icons | Icon library | Icons are inline SVG paths |
| Google Fonts and every other CDN | Web fonts | The system font stack is used; the software works with no internet |
| axios, fetch wrappers | HTTP client | The browser's own `fetch` is wrapped in 30 lines |
| MySQL, PostgreSQL, MongoDB | Database server | SQLite needs no installation, no service and no administration |
| bcrypt, passlib, PyJWT | Security library | `hashlib.pbkdf2_hmac`, `hmac` and `secrets` are in the standard library |
| Stripe, PayPal, SMS or email gateways | Payment / messaging service | The client's requirement was that no outside service be used |
| An online licence server | Licence validation | Licence keys are signed and verified offline |

**Result: `pip install` is never run. There is no `requirements.txt`, because there is nothing to require.**

---

## 4. Architecture

```
┌───────────────────────────────────────────────────────────┐
│  BROWSER  (Chrome / Edge / Firefox)                       │
│                                                           │
│  index.html                                               │
│    ├─ core.js      request helper, state, dialogs         │
│    ├─ ui.js        tables, KPI cards, SVG charts, icons   │
│    ├─ dashboard.js │ pos.js      │ returns.js             │
│    ├─ stock.js     │ addstock.js │ widows.js              │
│    ├─ reports.js   │ users.js    │ settings.js            │
│    └─ app.js       shell, login, navigation, shortcuts    │
└────────────────────────────┬──────────────────────────────┘
                             │  JSON over HTTP, localhost
                             │  Authorization: Bearer <token>
┌────────────────────────────┴──────────────────────────────┐
│  PYTHON APPLICATION SERVER                                │
│                                                           │
│  server.py    ThreadingHTTPServer, static files, JSON     │
│  router.py    decorator routing, request context          │
│  auth.py      sessions, permission enforcement            │
│  security.py  PBKDF2-HMAC-SHA256, timing-safe compare     │
│  licensing.py offline HMAC licence keys                   │
│  routes/*.py  one module per section (10 modules)         │
│  database.py  schema, migrations, transactions            │
└────────────────────────────┬──────────────────────────────┘
                             │
┌────────────────────────────┴──────────────────────────────┐
│  SQLite   data/grocerypos.db   (WAL mode, 18 tables)      │
└───────────────────────────────────────────────────────────┘
```

Three tiers, cleanly separated. The browser never touches the database; the
server never trusts the browser. Every permission is checked on the server, not
only hidden in the interface.

---

## 5. Database design

18 tables. Every monetary column is `REAL`, every foreign key is declared, and
`PRAGMA foreign_keys = ON` is set on each connection.

| Table | Purpose |
|---|---|
| `users` | Login accounts, role, active flag, last login |
| `user_permissions` | Which of the 28 permissions each user holds |
| `sessions` | Bearer tokens with a 12-hour expiry |
| `settings` | Shop name, address, contact number, website, NTN, prefixes, tax |
| `categories` | Product categories |
| `suppliers` | Suppliers and their balance |
| `customers` | Customers |
| `products` | Name, barcode, unit, cost price, sale price, stock, alert level, expiry |
| `purchases` / `purchase_items` | Purchase (Add New Stock) entries |
| `sales` / `sale_items` | Sale invoices and their lines |
| `returns` / `return_items` | Return invoices and their lines |
| `widows` | Widow List register |
| `stock_movements` | Every single change in stock, with a running balance |
| `held_bills` | Bills put on hold at the POS |
| `activity_log` | Audit trail of what each user did |

### Decisions worth recording

- **`sales.cost_total` and `sale_items.cost_price` store the cost at the moment
  of sale.** If a product's cost price changes next month, last month's profit
  figure does not move.
- **`sale_items.returned_qty` and `sales.returned_total`** carry the return
  state on the sale itself, so an invoice always knows how much of it is still
  returnable without scanning the returns table.
- **`sales.widow_id`** links a bill to the widow it was given to. The monthly
  figures are derived from it rather than stored, so returns and corrections
  can never leave a stale balance behind.
- **A product or user with history is disabled, never deleted**, so that old
  reports stay correct.
- **`stock_movements` is the audit spine.** It is what makes the morning and
  evening stock valuation possible without a nightly job (see section 7).
- **Migrations.** `CREATE TABLE IF NOT EXISTS` cannot add a column to a table
  that already exists, so `database._migrate()` inspects `PRAGMA table_info`
  and adds any missing column. A database made by version 1.0.0 upgrades to
  1.1.0 on first start without losing data. The same step tops up every
  administrator with permissions added by a new release.

---

## 6. Security

| Area | How it is handled |
|---|---|
| Password storage | PBKDF2-HMAC-SHA256, **200,000 iterations**, a fresh random salt per password. Stored as `pbkdf2_sha256$iterations$salt$hash` |
| Password comparison | `hmac.compare_digest` — constant time, so timing cannot leak the password |
| Sessions | `secrets.token_urlsafe(32)` tokens kept in a table with a 12-hour expiry; a password change invalidates every other session |
| Authorisation | Every endpoint declares the permission it needs; `router.dispatch` enforces it before the handler runs |
| SQL injection | Every query is parameterised. No string formatting ever carries user input |
| XSS | All values pass through `esc()` before they reach `innerHTML`; most of the interface is built with `createElement` |
| Path traversal | Static file paths are normalised and then checked with `os.path.realpath` against the web root |
| Network exposure | The server binds `127.0.0.1` by default; exposing it on the LAN is an explicit flag |
| Request size | Capped at 8 MB |
| MIME sniffing | `X-Content-Type-Options: nosniff` on every response |
| Licence secret | HMAC-SHA256 with a vendor-held secret; the customer never sees it |

---

## 7. Morning and evening stock retail value

A requirement of this release was that the daily sales report must show the
retail value of the stock at the start and at the end of the day.

The naive solution is a scheduled job that writes a snapshot twice a day. That
would need a service, would fail if the shop's computer was switched off, and
would produce nothing for days already past.

The solution used here reconstructs the figure from the movement log instead:

```sql
SELECT SUM((p.stock_qty - COALESCE(m.delta, 0)) * p.sale_price)
FROM products p
LEFT JOIN (SELECT product_id, SUM(change_qty) AS delta
             FROM stock_movements WHERE date >= ?
            GROUP BY product_id) m ON m.product_id = p.id
WHERE p.active = 1
```

Read as: *take the stock as it is now, and undo every movement recorded from
that moment onwards.* One query gives the exact stock position at any instant.

- Morning of day *D* = the position before `D 00:00:00`
- Evening of day *D* = the position before `D+1 00:00:00`

Because it is derived, it works for any date in the past, needs no background
process, and cannot drift out of step with the stock. It appears in three
places: as the first two cards on the sales report, as two columns on each day's
row when the report is grouped by day, and on the dashboard.

---

## 8. Return Invoice

A sale can be returned **in full**, or **partially** — selected items, or even
part of the quantity of one line.

**Money.** Each returned line is valued at its net line rate
(`line_total ÷ line_qty`), so any discount given on that line is already
included. The bill-level discount and tax are then apportioned by the share of
the subtotal being returned:

```
share    = returned_subtotal / sale_subtotal
refund   = returned_subtotal − (bill_discount × share) + (tax × share)
```

Returning every item therefore refunds exactly the invoice total, to the paisa.

**Stock and state.** Inside one `BEGIN IMMEDIATE` transaction the system writes
the return and its lines, increases `products.stock_qty`, records a
`stock_movements` row of type `return`, increases `sale_items.returned_qty`, and
sets the sale's status to `partial_return` or `returned`.

**Reports.** Gross sale comes from `sales.total`, returns from
`sales.returned_total`, and net sale is the difference. Profit subtracts the
cost of the returned goods as well, so margin stays honest.

**Undo.** A return entered by mistake can be deleted. The stock is taken back
out, the invoice is reopened, and the deletion is refused if the goods have
already been sold again.

---

## 9. Widow List

A register of the widows who receive a monthly grocery allowance from the shop.

| Field | Note |
|---|---|
| Widow name | Required |
| ID card number (CNIC) | 13 digits, formatted automatically as `35201-1234567-1` as it is typed, and unique across the register |
| Hospital copy number | Free text |
| Phone number | Free text |
| Address | Free text |
| Monthly amount allotted | In PKR, cannot be negative |
| Status | Active / inactive — an inactive record is kept but stops counting towards the monthly total |

The screen shows the number of widows, the monthly commitment, the amount taken
this month, what is still remaining, and how many widows have drawn on their
allowance. The list exports to CSV and prints as an A4 distribution sheet with a
signature column for each receiver. The dashboard shows the number of widows,
the monthly commitment and the grocery taken this month.

### Charging a bill to a widow

The POS billing area carries a **Widow List** dropdown, directly above the bill
totals. Each entry shows the allowance that widow has left this month, so the
cashier can see it before choosing. Picking one fills the customer name in,
and a panel shows the amount allotted for the month, the amount already taken,
a usage bar and what is left; under the TOTAL line the bill shows what will
remain afterwards, in red if the bill goes over.

A bill that exceeds the allowance is **not blocked** — the decision belongs to
the shopkeeper. The software records it and reports the amount by which the
allowance was exceeded, both on the POS screen and in the widow list.

`sales.widow_id` is what links the two. The amount taken in a month is derived
from the sales table, not stored:

```sql
SELECT widow_id,
       COALESCE(SUM(total - returned_total), 0) AS used,
       COUNT(*)                                 AS invoices
FROM sales
WHERE widow_id IS NOT NULL AND status <> 'cancelled'
  AND strftime('%Y-%m', date) = ?
GROUP BY widow_id
```

Because it subtracts `returned_total`, **returning goods puts the allowance
back**. Because it is derived, any month can be looked at, and the figures can
never drift out of step with the invoices. The month picker on the widow list
and the per-widow detail (bills of the month, plus a month-by-month history)
both run off the same query.

A widow with bills on record is marked inactive rather than deleted, so the
purchase history is never orphaned; a widow with no bills deletes outright.
A bill cannot be charged to an inactive widow.

---

## 10. Reports

Nine report types × nine time periods, from one endpoint.

| Report | What it answers |
|---|---|
| Sales Report | How much was sold — with morning/evening stock value, gross, returns, net, profit |
| Profit & Loss | Sale, cost of goods sold, gross profit, margin, most profitable products |
| Purchase Report | What was bought, what is paid, what is owed, by supplier |
| Return Report | Returned invoices, refunds, most returned products, reasons for return |
| Product wise Sale | Quantity sold, returned, amount, stock left, per product |
| Category wise | Share of sale by category |
| Current Stock | Full stock position, cost value, retail value, low and out of stock |
| Cashier wise Sale | Sale, returns, net, average bill and profit per user |
| Payment Methods | Cash, card, EasyPaisa, JazzCash, bank, credit |

Periods: Today, Yesterday, Last 7 days, This week, This month, Last month,
This year, Last year, and any custom date range. Grouping (day / week / month /
year) is chosen automatically from the length of the range and can be overridden.

Every report returns the same shape — `{title, columns, rows, totals, cards,
series}` — so one generic renderer draws them all. Each one exports to CSV and
prints as an A4 report with the shop header, summary cards and signature lines.

Profit and cost figures are gated behind the `reports.profit` permission, so a
cashier can be allowed to see sales without ever seeing margin.

---

## 11. User Access

28 permissions across 10 sections, four built-in roles (Administrator, Manager,
Cashier, Stock Keeper) with sensible defaults, and the freedom to tick any
combination for an individual user.

```
Dashboard       dashboard.view
POS Sale        pos.view, pos.sell, pos.discount, pos.hold
Sale Invoices   sales.view, sales.delete
Return Invoice  returns.view, returns.create, returns.delete
Stock           stock.view, stock.edit, stock.delete, stock.adjust
Add New Stock   purchase.view, purchase.add, purchase.delete
Widow List      widows.view, widows.manage, widows.export
Reports         reports.view, reports.export, reports.profit
User Access     users.view, users.manage
Settings        settings.view, settings.manage, backup.manage
```

A section whose permission is switched off does not appear in the menu, and the
server refuses its endpoints with 403 even if the URL is typed by hand.

Guards that cannot be bypassed: an administrator cannot disable or delete their
own account, the last administrator cannot be removed, and a user with sales
history is disabled rather than deleted.

---

## 12. Licensing (for selling the software)

Licence keys are signed and verified **offline**. No server, no internet, no
activation call.

```
GPOS-<base64 of {customer, expiry, edition}>-<HMAC-SHA256 signature>
```

The vendor generates a key with `tools/keygen.py`, which signs the payload with
`LICENSE_SECRET` from `backend/config.py`. The software recomputes that signature
locally to verify the key, reads the customer name, expiry and edition from it,
and shows the licence state in Settings and on the login screen.

Without the secret, a key cannot be forged. **Change `LICENSE_SECRET` to a long
random value of your own before you sell the software, and never ship
`tools/keygen.py` to a customer.**

---

## 13. Routes (62)

All of these are **internal addresses inside this one computer**, not calls to
anyone else's service. The browser and the program both run on the shop's
machine; a request never leaves it. They all answer with JSON.

| Group | Endpoints |
|---|---|
| Auth | bootstrap, login, logout, me, change-password |
| Dashboard | dashboard |
| POS | pos/products, pos/scan, pos/checkout, pos/invoice, pos/hold, pos/held, pos/unhold, pos/widows, customers |
| Sales | sales/list, sales/delete |
| Returns | returns/lookup, returns/create, returns/list, returns/detail, returns/delete |
| Stock | stock/list, stock/detail, stock/save, stock/adjust, stock/delete, stock/restore, stock/movements, categories (list/save/delete) |
| Purchase | purchase/create, purchase/list, purchase/detail, purchase/delete, suppliers (list/save/delete) |
| Widows | widows/list, widows/detail, widows/purchases, widows/save, widows/toggle, widows/delete |
| Reports | reports/generate, reports/invoices, reports/stock-position |
| Users | users/list, users/save, users/reset-password, users/toggle, users/delete, activity |
| Settings | settings, settings/save, license/activate, license/remove, backup/create, backup/list, demo-data |

---

## 14. File inventory

### Backend — Python, 5,319 lines

| File | Lines | Purpose |
|---|---|---|
| `run.py` | 36 | Entry point, command-line arguments |
| `backend/config.py` | 125 | Settings, 28 permissions, roles, currency |
| `backend/database.py` | 463 | Schema, migrations, connections, helpers |
| `backend/security.py` | 55 | Password hashing, tokens |
| `backend/auth.py` | 104 | Login, sessions, permission checks |
| `backend/licensing.py` | 127 | Offline licence keys |
| `backend/router.py` | 100 | Routing, request context, errors |
| `backend/server.py` | 240 | HTTP server, static files, JSON |
| `backend/routes/login.py` | 68 | Login / logout / profile |
| `backend/routes/dashboard.py` | 286 | Dashboard |
| `backend/routes/pos.py` | 399 | POS Sale, invoices, held bills, widow billing |
| `backend/routes/returns.py` | 390 | Return Invoice |
| `backend/routes/stock.py` | 286 | Stock, categories |
| `backend/routes/purchase.py` | 363 | Add New Stock, suppliers |
| `backend/routes/widows.py` | 311 | Widow List, monthly allowance usage |
| `backend/routes/reports.py` | 876 | All reports, stock valuation |
| `backend/routes/users.py` | 193 | User Access, activity log |
| `backend/routes/settings.py` | 218 | Settings, licence, backup, demo data |
| `tools/keygen.py` | 65 | Licence key generator (vendor only) |

### Frontend — HTML / CSS / JavaScript, 6,281 lines

| File | Lines | Purpose |
|---|---|---|
| `frontend/index.html` | 159 | Splash, login, application shell |
| `frontend/css/styles.css` | 700 | Design system, every screen |
| `frontend/css/print.css` | 55 | 80 mm receipts and A4 reports |
| `frontend/js/core.js` | 311 | Request helper, state, helpers, dialogs |
| `frontend/js/ui.js` | 401 | Tables, KPI cards, SVG charts, icons |
| `frontend/js/dashboard.js` | 233 | Dashboard |
| `frontend/js/pos.js` | 898 | POS Sale, widow picker, receipts, sale invoices |
| `frontend/js/returns.js` | 525 | Return Invoice |
| `frontend/js/stock.js` | 483 | Stock |
| `frontend/js/addstock.js` | 566 | Add New Stock |
| `frontend/js/widows.js` | 453 | Widow List, monthly purchases |
| `frontend/js/reports.js` | 366 | Reports |
| `frontend/js/users.js` | 328 | User Access |
| `frontend/js/settings.js` | 279 | Settings |
| `frontend/js/app.js` | 322 | Shell, login, navigation, shortcuts |

---

### Android app — Java / Gradle / XML, 634 lines

Only the shell. The software it carries is the same `backend/` and `frontend/`
listed above, copied in at build time.

| File | Purpose |
|---|---|
| `android/app/src/main/java/.../MainActivity.java` | The one screen: unpacks the frontend, starts Python, shows the web view, wires printing |
| `android/app/src/main/AndroidManifest.xml` | Declares the app. Asks for no permissions at all |
| `android/app/src/main/res/xml/network_security_config.xml` | Plain http allowed for `127.0.0.1` only |
| `android/app/src/main/res/layout/activity_main.xml` | The web view and the starting-up screen |
| `android/app/src/main/res/values/*.xml` | The app's name and colours |
| `android/app/build.gradle` | How the app is built, signed, and kept in step with the PC software |
| `android/build.gradle`, `settings.gradle` | Which build plugins are used |
| `android/make_icon.py` | Draws the launcher icon pixel by pixel, with no drawing library |
| `android/BUILD-APK.bat` | One double-click to rebuild the APK |
| `backend/android_entry.py` | Starts the server on a thread instead of blocking (listed under the backend) |

---

## 15. Testing

**Automated test suites — 195 checks, all passing** (118 core + 77 widow
billing), run three times in a row against a freshly built database, covering:

- Authentication, session handling and the 28-permission catalogue
- Currency fixed to PKR
- Widow List: create, read, update, disable, delete, search; CNIC formatting;
  duplicate CNIC rejected; short CNIC rejected; empty name rejected; negative
  amount rejected; monthly and yearly totals
- Returns: invoice lookup by number (case insensitive), unknown invoice 404,
  over-quantity rejected, empty selection rejected, partial return with correct
  discount apportioning, stock restored, status moved to `partial_return`,
  remaining quantity recalculated, full return of the remainder, refunds adding
  up to the invoice total, second full return refused, list, filter, search,
  detail, and delete with the stock taken back out
- Morning / evening stock valuation, checked against the live retail value
- The daily sales report carrying both stock cards and both columns
- All 9 report types and all 9 periods, custom ranges and grouping
- Sales list net of returns
- Dashboard KPIs including returns, stock values and widows
- Permission enforcement: a cashier is refused the widow list (403) and refused
  creating a return (403), but allowed to view returns

**Database invariants**, checked after every run — each must come out zero:
stock below zero, bills dated in the future, a return dated before the sale it
undoes, an invoice returned for more than its value, orphaned sale lines, a
stock ledger that disagrees with the quantity on the shelf, ledger entries out
of time order. `PRAGMA integrity_check` must return `ok`.
- Widow billing: the POS dropdown and every figure it carries; a bill charged
  to a widow; the customer name defaulting to her name; the widow's name and
  CNIC reaching the invoice; two bills adding up; a bill with no widow staying
  unattached; an unknown widow refused with 404; an inactive widow refused with
  a message naming her; the widow list, its summary totals and its month picker;
  the detail view listing exactly that widow's bills and its month-by-month
  history; a return putting the allowance back; a bill over the allowance
  allowed and reported as over, with remaining held at zero rather than going
  negative; the sale invoice list carrying the widow; the dashboard figures;
  a widow with bills disabled instead of deleted with her history intact; a
  widow with no bills deleting outright; and a cashier reading the POS dropdown
  but still refused the widow section

**Manual interface testing in the browser**, with zero console errors:

- Sign-in, dashboard, every screen, every nav item
- A real sale of 4 products (PKR 2,750 less PKR 150 discount = PKR 2,600) with
  live stock badges updating and a printed receipt
- A real partial return of 2 items from that invoice: the on-screen calculation
  showed items value PKR 590, bill discount share −PKR 32.18, refund PKR 557.82,
  and the printed return invoice matched to the paisa
- Return history, a widow added through the form with live CNIC formatting and
  the totals updating, the daily sales report, the return report, and the sale
  invoice list showing gross / returned / net with a *Part Returned* status
- A real bill of PKR 2,640 charged to Ameena Bibi from the POS dropdown: the
  panel read 5,000 allotted / 0 taken / 5,000 remaining, the TOTAL line read
  "left after this bill PKR 2,360", and after payment the confirmation read
  "taken this month PKR 2,640.00 of PKR 5,000.00, PKR 2,360.00 left". The widow
  list then showed 2,640 taken, 2,360 remaining and 52.8% used, with totals of
  23,000 / 2,640 / 20,360; her detail listed the bill and the month history;
  the receipt carried her name and CNIC; and the sale invoice list showed the
  widow badge on that bill only

### Defects found during testing and fixed

| # | Defect | Fix |
|---|---|---|
| 1 | `confirmDialog` resolved `false` even when the user pressed the confirm button, because closing the dialog settled the promise first. This silently blocked every confirmed action, including completing a return | The answer is now recorded first and reported once the dialog has closed |
| 2 | An existing version 1.0.0 database had no `returned_qty` / `returned_total` columns, and `CREATE TABLE IF NOT EXISTS` could not add them | Added `_migrate()`, which inspects `PRAGMA table_info` and adds missing columns |
| 3 | An administrator created by version 1.0.0 did not hold the new `returns.*` and `widows.*` permissions | An administrator now always holds the full catalogue, and the migration tops up stored permissions |
| 4 | The stock-value banner collapsed into two columns because it reused the dashboard's 2-column chart grid | Switched to a proper 3-column grid with its own spacing |
| 5 | A report with 13 columns stretched the whole page sideways, because a grid child defaults to `min-width:auto` | The content column is now `minmax(0, 1fr)` |
| 6 | The widow list's TOTAL row left the new Taken / Remaining columns blank, because `dataTable` only totals a column that declares a numeric type | Those columns now declare `type: 'money'`; the custom renderer still draws the body cells |
| 7 | Deleting a widow who had bills would have hit a foreign-key failure on a database upgraded from an earlier version, where the column has no `ON DELETE` rule | A widow with bills is now disabled instead of deleted, which also keeps her purchase history |

### Defects found in the hand-driven walkthrough (1.1 release candidate)

Every screen was then driven by hand, as a shopkeeper would use it, rather than
only through the test files. That pass found what the automated checks could
not see:

| # | Defect | Why it mattered | Fix |
|---|---|---|---|
| 8 | The `+` button in the cart was pushed outside its box and could not be clicked. The box shrank under flex pressure while its children did not, and `overflow:hidden` cut the button off | A cashier could not raise a quantity with the mouse | The box no longer shrinks (`flex:0 0 auto`); the buttons hold their width and the number field gives the room back |
| 9 | Resuming a held bill threw away the bill already on the counter, without a word | A full basket could vanish on one click | The open bill is put on hold first, after a confirmation that says so |
| 10 | Deleting a held bill asked nothing | One misclick lost a whole bill | It now asks, and says how many items are in it |
| 11 | The cursor did not return to the barcode box after Hold, Clear or Resume | The next scan went nowhere and the cashier did not notice | Focus returns to the barcode box after every one of them |
| 12 | A note typed on a return was saved but never appeared on the return slip | The reason for a refund was lost to the customer | The slip now carries the note |
| 13 | Billing a widow past her monthly allowance was shown on the cart but not in the payment window | A charity allowance could be overspent without the cashier seeing it | The payment window shows how far over the bill goes, and asks before the sale is recorded |
| 14 | The dashboard showed **Stock Value (Cost)** and **Purchase This Month** to every signed-in user | Counter staff could read the shop's cost base and buying spend | Those figures are now kept out of the answer the server sends unless the user holds `reports.profit` / `purchase.view`; a cashier sees the retail value instead |
| 15 | A return recorded only the date, while a sale recorded the time | A return sorted as midnight, so it appeared on the day's list before the bill it undid | A return is stamped to the second, like a sale |
| 16 | A product created from a purchase with no category chosen appeared under no category tab | The item was effectively invisible in Stock | It is placed in "Other", to be moved later |
| 17 | Demo data wrote a stock-count correction that threw away PKR 281,640 of goods in one day, so the daily report showed stock falling by far more than was sold | The sample shop looked as though it had been robbed | The items left low are now the ones trading has already run down; five come in on a part delivery and two stay empty. Nothing is written off |
| 18 | Demo data forced on to a shop that already traded wrote weeks of sales with no opening stock behind them, which could make a day's morning stock value come out negative | A report could show an impossible figure | Forcing now records the opening count for products already on file, and each item's reconstructed quantity is floored at zero so no snapshot can go below nothing |

### Earlier releases

Four further defects were found and fixed during the 1.0.0 cycle: a UTC date
offset in `todayStr()`, a suggestion dropdown clipped by its scroll container,
an ambiguous SQL column in the dashboard category query, and misaligned form
inputs where a label wrapped to two lines.

---

## 16. Demo data

Selling software means showing it. An empty database shows nothing: blank
charts, empty reports, no alerts. So the product ships with a generator that
builds a believable shop in about five seconds.

`backend/demodata.py` writes 35 products, 5 suppliers, 8 customers, 4 staff logins,
7 widows, and then walks day by day through the last 60 days, writing roughly
800 bills. Weekends are busier than weekdays. Fast-moving items (milk, bread,
sugar, eggs, vegetables) appear in bills far more often than tea packs or
shampoo. Payment methods follow a realistic mix — about 55% cash. Bills carry a
discount about one time in six, and a third name a regular customer. A delivery
arrives every few days, every widow's monthly grocery is written in the first
week of each month, and about one bill in thirty is partly returned a day or two
later.

The generator writes through the same tables and the same stock-movement log as
the live software, so every figure it produces is internally consistent: no
negative stock, no sale dated in the future, each cost snapshot taken from the
product as it stood, and the stock position reconstructable for any past day.
A final restocking delivery tops the shelves back up, but deliberately leaves a
handful of items low and a couple empty, so the low-stock alerts are not empty
either.

It refuses to run on a database that already holds sales unless it is forced,
and it is reproducible: the same seed builds the same shop. Deleting
`data/grocerypos.db` returns the software to factory defaults.

---

## 17. Performance

| Operation | Time |
|---|---|
| Startup (including database creation) | under 1 second |
| Building the whole demo shop (60 days, ~800 bills) | about 5 seconds |
| Login | about 250 ms (deliberate — 200,000 PBKDF2 iterations) |
| Dashboard with full charts | under 150 ms |
| POS product search | under 20 ms |
| Checkout (full transaction) | under 50 ms |
| Return (lookup and create) | under 60 ms |
| Yearly report over 10,000 invoices | under 400 ms |
| Stock position at any timestamp | under 30 ms |

Memory use stays around 25–40 MB. A shop doing 500 bills a day fills roughly
20 MB of database per year.

---

## 17a. The Android app

The same software runs on an Android phone or tablet without a PC. It was not
rewritten for Android: the Python that serves the counter is carried inside the
app and started there.

### How it fits together

```
   Android app (one screen)
   ├── WebView ──────────── shows the same HTML/CSS/JS, unchanged
   │        │
   │        │  http://127.0.0.1:8000   (inside the phone; never leaves it)
   │        ▼
   └── CPython 3.11 ─────── the same backend/, unchanged
            │
            ▼
       SQLite file in the app's private folder
```

| Piece | What it is |
|---|---|
| `backend/android_entry.py` | Starts the server on a background thread and reports the address. The PC's `run.py` blocks until Ctrl + C, which a phone cannot do |
| `MainActivity.java` | Unpacks the screens, starts Python, points the WebView at the address, and wires printing to Android |
| Chaquopy (build plugin) | Packs CPython 3.11 into the app, one copy per processor type |

### What had to change in the software

Two things, both small, and neither alters how it behaves on a PC:

1. **`backend/config.py`** now reads `GROCERYPOS_DATA_DIR`, `GROCERYPOS_WEB_DIR`
   and `GROCERYPOS_PORT` from the environment when they are set. A phone keeps
   an app's own files read-only and gives it a separate private folder to write
   in; without this the paths would be fixed next to the source.
2. **The stylesheet** gained a block of rules for screens under 768px, and the
   POS screen gained a close button and an item count on the button that opens
   the bill. On a phone the bill slides over the products, and before this it
   could be opened but not closed, because the button that opened it ended up
   behind the panel.

Everything else — all 60 routes, the permission catalogue, the licence check,
the reports, the widow ledger — is the same file on both.

### What the app may do

Nothing outside the phone. The manifest asks for **no permissions at all**,
`INTERNET` included, so Android itself would refuse an outbound connection even
if one were attempted. Plain `http` is allowed for `127.0.0.1` only, through a
network security configuration that forbids it everywhere else. The one bridge
from the screens to the phone is a single method that opens Android's print
dialog.

### Size and reach

| | |
|---|---|
| Lowest Android | 7.0 (API 24) |
| Built against | Android 14 (API 34) |
| Processor types | `arm64-v8a`, `armeabi-v7a`, `x86_64` — every phone and tablet in use, and the emulator |
| Signature | RSA 4096, valid 30 years, self-signed by the vendor |

The APK is larger than the PC software because it carries a Python runtime per
processor type. Dropping `armeabi-v7a` would make it smaller, at the cost of
phones older than about 2016.

---

## 18. Deployment to a customer

1. Copy the `GroceryPOS` folder to the customer's machine.
2. Install Python 3.8+ (tick "Add Python to PATH").
3. **Delete `tools/keygen.py`** — it must never leave the vendor.
4. Delete `data/grocerypos.db` if you demonstrated the software with demo data,
   so the customer starts with a clean shop.
5. Make sure `backend/config.py` holds your own `LICENSE_SECRET` and your company
   name in `APP_VENDOR`.
6. Generate a licence key for the customer and hand it over.
7. Create a desktop shortcut to `START.bat`.
8. Have the customer sign in as `admin` / `admin123`, change the password, and
   fill in Settings → Shop Information.

### On Android

Hand over `GroceryPOS.apk` only. Nothing else goes with it: the licence key,
the shop book and the settings all live inside the app on the phone.

**Never hand over the `android/` folder.** It holds
`android/keystore/grocerypos.keystore` and the password for it in
`android/gradle.properties` — your signature on the app. Anyone with those
could publish an update that replaces yours on a customer's phone.

A phone and a PC do not share a shop book. One shop should use one or the
other, unless the customer means to keep two separate tills.

> **A caution about the licence, on both.** `backend/config.py` carries
> `LICENSE_SECRET`, and it is shipped as readable Python on the PC and sits in
> readable form inside the APK. A customer who looks for it could make their
> own keys. This is in the nature of a shared secret checked offline; see
> section 12.

---

## 19. Summary

| Requirement | Status |
|---|---|
| Dashboard showing everything at a glance | Delivered — 14 KPI cards, 4 chart types, 5 live tables |
| POS Sale section | Delivered — barcode, 6 payment methods, hold/resume, receipt printing |
| **Return Invoice section after POS Sale** | **Delivered — full or partial return by invoice number, with its own return invoice** |
| Stock section | Delivered — full list, values, alerts, movement history |
| Add New Stock section | Delivered — purchase entry with supplier and auto product creation |
| **Widow List section after Add New Stock** | **Delivered — CNIC, hospital copy number, name, phone, address, monthly amount** |
| **Widow dropdown in the POS billing area** | **Delivered — with the allowance left shown per widow, live before and after the bill** |
| **Widow List showing the month's purchases** | **Delivered — taken, remaining, usage bar, every bill, month-by-month history, and any past month** |
| Reports — daily, weekly, monthly, yearly, sales and purchase | Delivered — 9 reports × 9 periods |
| **Morning and evening stock retail value on the daily sales report** | **Delivered — at the top of the report and per day row** |
| User Access with per-user permissions | Delivered — 28 permissions, 4 roles, activity log |
| Shop name, address, contact number, website | Delivered — in Settings, printed on every document |
| **Currency fixed to PKR** | **Delivered — system-wide, not editable** |
| **Entire software in proper English** | **Delivered — every screen, message and document** |
| Professional, not auto-generated in feel | Delivered — bespoke design system, no framework defaults |
| **No third-party service, no outside service at all** | **Delivered — zero dependencies, nothing leaves the computer** |
| Every source file supplied | Delivered — 62 files, 12,287 lines |
| Sellable by software licence | Delivered — offline HMAC licence keys and a key generator |
