# Grocery POS — Point of Sale & Inventory System

A complete point-of-sale and inventory system for a grocery / kiryana store.
**Fully offline** — no internet, no outside service, no third-party library.

Version **1.1.1** · Currency **PKR (Pakistani Rupee)**

---

> **Cloned this from GitHub?** Read [SETUP.md](SETUP.md) first. Two private
> files are deliberately not in the repository, and you make your own.

## 1. How to run it (3 steps)

### The easiest way
**Double-click `START.bat`.** The browser opens by itself.

### From VS Code
```powershell
code GroceryPOS
```
Then press **`F5`** — the server starts and the browser opens by itself.

The first time, VS Code asks to install the **Python** extension; say yes
(`.vscode/extensions.json` suggests it). Everything else is already set up.

Or run it in the VS Code terminal (**Ctrl + `**):
```powershell
python run.py
```
and open **http://127.0.0.1:8000/**.

### First login
| | |
|---|---|
| Username | `admin` |
| Password | `admin123` |

> **Important:** after your first sign-in, go to Settings → "Change my password"
> and set a password of your own.

---

## 2. Working on it in VS Code

Everything in `.vscode/` is ready — nothing to configure.

### Run and Debug (`F5`, or `Ctrl + Shift + D`)

| Configuration | What it does |
|---|---|
| **Start Grocery POS** | The normal way — starts the server and opens the browser |
| **Start without opening the browser** | For when you already have the page open |
| **Start on port 9000** | If port 8000 is being used by something else |
| **Start for the whole shop network** | Lets other computers in the shop use it |
| **Debug (step into the library code too)** | Full debugging |
| **Make a licence key** | Asks for the customer name and expiry, then prints the key |

Put a breakpoint on any line (click to the left of the line number) and press
`F5` — the code stops there and you can look at every value.

### Tasks (**Terminal → Run Task…**)

| Task | What it does |
|---|---|
| **Start Grocery POS** | Same as `Ctrl + Shift + B` |
| **Check the code compiles** | Compiles every Python file and reports any error |
| **Add demo data** | Fills the shop with a demonstration shop |
| **Reset the shop (delete all data)** | Back to factory defaults (it asks first) |
| **Make a licence key** | Generates a key for a customer |

### From the terminal

```powershell
python tools/manage.py status
```
```powershell
python tools/manage.py demo
```
```powershell
python tools/manage.py backup
```
```powershell
python tools/manage.py reset
```

### Finding your way around the code

| You want to change | Open |
|---|---|
| A screen's look or behaviour | `frontend/js/<screen>.js` |
| Colours, spacing, the whole design | `frontend/css/styles.css` |
| Receipt or report printing | `frontend/css/print.css` |
| What a screen's data is | `backend/routes/<screen>.py` |
| The database tables | `backend/database.py` |
| Permissions, roles, defaults | `backend/config.py` |
| Licence keys | `backend/licensing.py` |

After changing a Python file, restart (`Ctrl + Shift + F5`). After changing a
JavaScript or CSS file, just refresh the page with `Ctrl + F5`.

---

## 3. Requirements

| Item | Detail |
|---|---|
| Python | 3.8 or newer (3.12 recommended) |
| Browser | Chrome / Edge / Firefox — any modern browser |
| Internet | **Not required** |
| pip install | **Nothing at all** — no package has to be installed |

---

## 4. Sections

| Section | What it does |
|---|---|
| **Dashboard** | Today / week / month / year sales, profit, returns, morning and evening stock value, stock value, low-stock alerts, charts, recent sales and returns |
| **POS Sale** | Billing by barcode scan or click, discount, 6 payment methods, change calculation, hold and resume a bill, receipt printing. A bill can be charged to a widow from the **Widow List dropdown** in the billing area |
| **Return Invoice** | Look up a sale by invoice number and return **the full invoice** or **only selected items** (even part of a quantity). Stock goes back in, a return invoice is printed, and the reports are adjusted |
| **Sale Invoices** | Past sales, filters, gross / returned / net totals, view, print, return |
| **Stock** | All goods, stock value, margin, low / out of stock, edit, adjust, categories, CSV export, print |
| **Add New Stock** | Purchase entry — supplier, items, cost and sale price, expiry; the stock goes straight into inventory |
| **Widow List** | Register of widows who receive a monthly grocery allowance — name, ID card number (CNIC), hospital copy number, phone, address and the amount allotted each month. Shows **how much each widow has taken this month**, how much is left, and every bill; CSV export and a printable list with a signature column |
| **Reports** | 9 reports × 9 time periods — sales, profit, purchase, return, product, category, stock, cashier, payment |
| **User Access** | Create users, 28 separate permissions, activity log |
| **Settings** | Shop name / address / contact number / website, tax, invoice prefixes, licence, backup |

---

## 5. The daily sales report

Open **Reports → Sales Report → Today (Daily)**. At the very top you will see:

- **Morning Stock Retail Value** — the stock position at the start of the day,
  valued at retail (sale) price
- **Evening Stock Retail Value** — the stock position at the end of the day
- **Change Through the Day** — evening minus morning

These figures are reconstructed from the stock movement log, so no background
job has to run and nothing has to be entered by hand. When the report is grouped
by day, each row also carries its own morning and evening column.

---

## 6. Giving grocery to a widow

1. Open **POS Sale** and put the goods in the bill as usual.
2. In the billing area, under the cart, pick the widow from the
   **Widow List** dropdown. The dropdown shows how much allowance each widow
   has left this month.
3. A panel appears with the amount allotted for the month, the amount already
   taken and what is left. Under TOTAL you see what will be left after this bill
   — in red if the bill goes over the allowance.
4. Complete the bill normally. The customer name is filled in with the widow's
   name, and the receipt prints the widow's name and CNIC.

Nothing is blocked if a bill goes over the allowance — the software records it
and marks it as over, so the decision stays with the shopkeeper.

In **Widow List** each widow then shows **Taken This Month**, **Remaining** and
a usage bar. Click a widow to see every bill of that month, and the month by
month history. The month picker at the top lets you look at any earlier month.
If grocery is returned, the amount goes back into that widow's allowance.

---

## 7. Returning an invoice

1. Open **Return Invoice** (or press **F3**).
2. Type or scan the invoice number and press Enter.
3. The invoice opens with every item, how much was sold, how much was already
   returned and how much can still be returned.
4. Either:
   - tick the items and press **Return Selected Items** (type a smaller quantity
     to return only part of a line), or
   - press **Return Full Invoice** to return everything that is left.
5. Choose a reason and refund method, then confirm. A return invoice
   (RET-…) is produced and can be printed.

The stock is put back automatically, the sale is marked *Part Returned* or
*Returned*, and the sales, profit and return reports are updated for that date.
A return entered by mistake can be deleted from **Return History**.

---

## 8. Keyboard Shortcuts

| Key | Action |
|---|---|
| `F1` | Open the shortcut help |
| `F2` | POS Sale screen |
| `F3` | Return Invoice screen |
| `F4` | Jump to product search |
| `F7` | Hold the current bill |
| `F8` | View held bills |
| `F9` | Open the payment screen |
| `Enter` | Scan barcode / confirm payment |
| `Esc` | Clear the cart / close the dialog |

---

## 9. Folder structure

```
GroceryPOS/
├── run.py                  Entry point
├── START.bat               One-click launcher
├── backend/                Backend — Python, standard library only
│   ├── config.py           Settings, permissions, roles
│   ├── database.py         SQLite schema, migrations, helpers
│   ├── security.py         PBKDF2 password hashing
│   ├── auth.py             Login, sessions, permission checks
│   ├── licensing.py        Offline licence keys
│   ├── router.py           Routing
│   ├── server.py           HTTP server
│   └── routes/             One module per section of the software
│       ├── login.py        Login / logout / profile
│       ├── dashboard.py    Dashboard
│       ├── pos.py          POS Sale, invoices, held bills
│       ├── returns.py      Return Invoice
│       ├── stock.py        Stock and categories
│       ├── purchase.py     Add New Stock, suppliers
│       ├── widows.py       Widow List
│       ├── reports.py      All reports, stock valuation
│       ├── users.py        User Access
│       └── settings.py     Settings, licence, backup
├── frontend/               Frontend — plain HTML / CSS / JavaScript
│   ├── index.html
│   ├── css/styles.css      Design system
│   ├── css/print.css       Receipt and A4 report printing
│   └── js/                 One file per screen
├── data/                   Database, licence file, backups
│   └── grocerypos.db
├── tools/
│   ├── keygen.py           Licence key generator (for the vendor only)
│   └── manage.py           status / demo / reset / backup from the terminal
└── .vscode/
    ├── launch.json         The F5 run configurations
    ├── tasks.json          Terminal -> Run Task...
    ├── settings.json       Workspace settings
    └── extensions.json     Suggests the Python extension
```

---

## 10. Licence keys (for the software vendor)

Generate a key for a customer:

```powershell
python tools/keygen.py "Customer Name" --expiry 2027-12-31
```

For a lifetime licence leave the expiry out:

```powershell
python tools/keygen.py "Customer Name"
```

Check an existing key:

```powershell
python tools/keygen.py --verify GPOS-XXXXXXXXXXXX-XXXXXXXXXXXX
```

The customer pastes the key into **Settings → Software License → Activate**.
Verification happens entirely offline.

> **Before you sell:** change `LICENSE_SECRET` in `backend/config.py` to a long
> random value of your own, and never ship `tools/keygen.py` to a customer.

---

## 11. Demo data (for showing the software to a customer)

**Settings → Add demo data** fills the software with a sample shop that looks
like it has been trading for two months:

| | |
|---|---|
| Products | 35, with stock, cost and sale prices across 9 categories |
| Suppliers / Customers | 5 / 8 |
| Staff logins | `manager` / `Manager@123`, `cashier1` / `Cashier@123`, `cashier2` / `Cashier@123`, `storekeep` / `Store@123` |
| Widows | 7, with monthly allowances |
| Sales | about 800 bills over 60 days, across all 6 payment methods |
| Purchases | 12 deliveries, including a restocking run and one part delivery |
| Returns | about 27 |
| Widow grocery | monthly bills for each widow, in each month |

Every screen then has something real to show — the dashboard charts, all nine
reports, the low-stock alerts, the widow list and the return history.

The sample shop is built to read like a real one: busier on Friday, Saturday
and Sunday; milk, bread, sugar, eggs and vegetables moving far more often than
shampoo or tea; everything written to the ledger in the order it happened. Two
items (bread and buns) are sold out and five are running low, because the last
delivery only came in part — not because stock was written off. So the daily
report's morning and evening figures always make sense against the day's
sales.

> This is only for demonstrations. To get a clean shop back, close the software,
> delete `data/grocerypos.db`, and start it again — that resets everything to
> factory defaults, including the admin password.

---

## 11a. How the software was tested

Every screen was driven by hand, the way a shopkeeper would use it: signing in
with the wrong password, ringing up a bill, holding it and resuming it,
returning part of an invoice and then the whole of it, adjusting stock below
zero, entering an incomplete ID card number, creating a staff login and signing
in as them, activating a wrong licence key and then a real one.

On top of that there are two test files that exercise the software through its
own addresses — **195 checks in all** — covering login and permissions, the
whole sale-to-return cycle, stock adjustment, purchases, every report over
every period, and widow billing including going over an allowance. They are run
several times in a row against a freshly built database.

The database is also checked for things that should never be true: stock below
zero, bills dated in the future, a return dated before the sale it undoes, an
invoice returned for more than it was worth, a stock ledger that disagrees with
the quantity on the shelf, or entries out of time order.

---

## 12. Backups

**Settings → Create Backup Now** writes a copy of the database into
`data/backups/`. To restore, stop the software, copy the backup file over
`data/grocerypos.db` and start it again.

---

## 13. Running it on more than one computer

By default the software only listens on this machine. To let other computers
on the same shop network use it:

```powershell
python run.py --host 0.0.0.0 --port 8000
```

Other machines then open `http://<this-computer-ip>:8000/`. Only do this on a
trusted local network.

---

## 13a. The Android app (APK)

> **Version 1.1.1.** Installing it over an older copy keeps the shop's own
> book, settings and licence: they live in the phone, not in the app.


The same software also runs on an Android phone or tablet, on its own. The app
carries Python and the whole shop book inside it, so **no PC and no Wi-Fi are
needed** — it works with the phone in flight mode.

### Installing it on a phone

1. Copy `GroceryPOS.apk` to the phone (by cable, or onto the memory card).
2. Open it with the phone's Files app.
3. Android will warn that the app is not from the Play Store. Allow it once.
4. Open **Grocery POS** from the home screen. The first start takes a few
   seconds while the shop book is prepared.
5. Sign in with **admin / admin123**, then change the password.

Each phone keeps its own shop book, in the app's private folder. Removing the
app removes that book with it, so take a backup first
(**Settings → Create Backup Now**).

### What is different on a phone

| | |
|---|---|
| The sidebar | Hidden behind the **☰** button |
| The bill | Behind the **🛒** button, which shows how many items are on it; **✕** goes back to the products |
| Function keys | Not shown — a phone has none |
| Printing a receipt | Goes to Android's own printing, which reaches a Bluetooth or Wi-Fi till printer, or saves the receipt as a PDF |
| The signed-in name | Shown as the round badge only, to leave room for the heading |

Everything else is the same software, screen for screen: the same dashboard,
POS, returns, stock, widow list, reports, users and settings; the same licence
key; the same backups.

A 7-inch tablet or larger shows the products and the bill side by side, as a PC
does. On a phone they take turns.

### Building the APK yourself

Double-click **`android/BUILD-APK.bat`**. It carries the latest `backend/` and
`frontend/` into the app, builds it, signs it, and leaves `GroceryPOS.apk` in
the project folder. Change the software on the PC, run it again, and the phone
app is up to date.

It needs the Android build tools, which live outside this project in
`%USERPROFILE%\android-build` (Java 17, the Android SDK and Gradle). They are
build tools only: nothing from them is in the finished app, and the app still
speaks to nothing outside the phone — it does not even ask Android for
permission to use the internet.

> **Keep `android/keystore/grocerypos.keystore` and `android/gradle.properties`
> safe, and never give them to a customer.** They are your signature on the
> app. If they are lost, a new version cannot replace one already installed —
> every customer would have to remove the app and install it again.

---

## 14. Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognised | Install Python from python.org and tick "Add Python to PATH" |
| `F5` in VS Code does nothing | Install the **Python** extension (Extensions panel → search `ms-python.python`), then reopen the folder |
| VS Code picks the wrong Python | `Ctrl + Shift + P` → "Python: Select Interpreter" → choose Python 3.8 or newer |
| Port already in use | `python run.py --port 9000` (the software also tries the next 10 ports by itself) |
| Forgotten admin password | Stop the software, delete `data/grocerypos.db`, start again — this resets everything to factory defaults |
| Page looks broken | Refresh with `Ctrl + F5` |
| Database is locked | Make sure only one copy of the software is running |
