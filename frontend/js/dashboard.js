/* ==========================================================================
   dashboard.js - Dashboard section
   ========================================================================== */
'use strict';

const Dashboard = {
  async render(view) {
    showLoader();
    let d;
    try {
      d = await Api.get('/data/dashboard');
    } catch (err) {
      hideLoader();
      view.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      return;
    }
    hideLoader();
    State.cache.dashboard = d;

    const k = d.kpi;
    const wrap = el('div', { class: 'stack' });

    /* ---------------- KPI cards ---------------- */
    const growth = k.sales_growth;
    const growthHtml = (growth >= 0
      ? '<span class="trend-up">▲ ' + Math.abs(growth) + '%</span>'
      : '<span class="trend-down">▼ ' + Math.abs(growth) + '%</span>') +
      ' vs yesterday';

    const cards = [
      kpiCard({ label: "Today's Sale", value: money(k.today_sales), icon: 'money',
                accent: '', sub: growthHtml }),
      kpiCard({ label: "Today's Invoices", value: String(k.today_invoices),
                icon: 'cart', accent: 'info',
                sub: 'Avg bill: ' + money(k.today_invoices ?
                  k.today_sales / k.today_invoices : 0) })
    ];
    if (d.show_profit) {
      cards.push(kpiCard({ label: "Today's Profit", value: money(k.today_profit),
        icon: 'trend', accent: 'good',
        sub: 'This month: ' + money(k.month_profit) }));
    }
    cards.push(
      kpiCard({ label: "Today's Returns", value: money(k.today_returns),
        icon: 'returns', accent: 'bad',
        sub: k.today_return_count + ' return invoice(s) today' }),
      kpiCard({ label: 'Morning Stock (Retail)', value: money(k.morning_stock_value),
        icon: 'box', accent: 'info', sub: 'Opening position today' }),
      kpiCard({ label: 'Evening Stock (Retail)', value: money(k.evening_stock_value),
        icon: 'box', accent: 'info', sub: 'Closing position today' }),
      kpiCard({ label: 'Sale This Month', value: money(k.month_sales),
        icon: 'sales', accent: '', sub: k.month_invoices + ' invoices' }),
      kpiCard({ label: 'Total Products', value: String(k.total_products),
        icon: 'box', accent: 'info',
        sub: num(k.total_units) + ' units in stock' }),
      d.show_profit
        ? kpiCard({ label: 'Stock Value (Cost)', value: money(k.stock_cost_value),
            icon: 'tag', accent: '',
            sub: 'Retail value: ' + money(k.stock_sale_value) })
        : kpiCard({ label: 'Stock Value (Retail)', value: money(k.stock_sale_value),
            icon: 'tag', accent: '', sub: 'At selling price' }),
      kpiCard({ label: 'Low Stock', value: String(k.low_stock), icon: 'alert',
        accent: 'warn', sub: 'Reorder these items soon' }),
      kpiCard({ label: 'Out of Stock', value: String(k.out_of_stock), icon: 'alert',
        accent: 'bad', sub: 'These items have run out' }),
      kpiCard({ label: 'Sale This Year', value: money(k.year_sales), icon: 'trend',
        accent: 'good', sub: d.show_profit
          ? 'Profit: ' + money(k.year_profit) : 'Year to date' })
    );
    if (d.show_purchase) {
      cards.push(kpiCard({ label: 'Purchase This Month',
        value: money(k.month_purchase), icon: 'truck', accent: 'info',
        sub: k.purchase_count + ' purchases' }));
    }
    if (can('widows.view')) {
      cards.push(kpiCard({ label: 'Widows Registered', value: String(k.widows),
        icon: 'widows', accent: 'info',
        sub: 'Monthly allowance: ' + money(k.widow_monthly_total) }));
      cards.push(kpiCard({ label: 'Widow Grocery This Month',
        value: money(k.widow_month_used), icon: 'heart', accent: 'brand',
        sub: k.widow_month_bills
          ? k.widow_month_bills + ' bill' + (k.widow_month_bills > 1 ? 's' : '') +
            ' by ' + k.widow_month_taken_by + ' widow' +
            (k.widow_month_taken_by > 1 ? 's' : '') + ' — ' +
            money(k.widow_month_remaining) + ' left'
          : 'No grocery taken yet this month' }));
    }

    const grid = el('div', { class: 'kpi-grid' });
    cards.forEach(c => grid.appendChild(c));
    wrap.appendChild(grid);

    /* ---------------- Charts ---------------- */
    const chartRow = el('div', { class: 'split-3' });

    const trendBody = el('div', { class: 'card-body' },
      areaChart(d.trend.map(t => ({ label: t.label, value: t.total })), { height: 240 }));
    const weekTotal = d.trend.reduce((s, t) => s + t.total, 0);
    chartRow.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Sale - Last 7 Days' }),
          el('p', { class: 'muted', text: 'Total: ' + money(weekTotal) })
        ]),
        can('reports.view')
          ? el('button', { class: 'btn btn-sm', text: 'Open Reports',
              onclick: () => App.go('reports') })
          : null
      ]),
      trendBody
    ]));

    chartRow.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Sale by Category' }),
          el('p', { class: 'muted', text: 'This month' })
        ])
      ]),
      el('div', { class: 'card-body' },
        donutChart(d.categories.map(c => ({ label: c.name, value: c.total })),
          { centerLabel: 'SALE' }))
    ]));
    wrap.appendChild(chartRow);

    /* ---------------- Monthly + top products ---------------- */
    const row2 = el('div', { class: 'split-3' });
    row2.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Monthly Sale Trend' }),
          el('p', { class: 'muted', text: 'Last 12 months' })
        ])
      ]),
      el('div', { class: 'card-body' },
        barChart(d.monthly.map(m => ({ label: m.ym, value: m.total })), { height: 230 }))
    ]));
    row2.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Top Selling Products' }),
          el('p', { class: 'muted', text: 'This month' })
        ])
      ]),
      el('div', { class: 'card-body' },
        hBarList(d.top_products.map(p => ({ label: p.name, value: p.amount }))))
    ]));
    wrap.appendChild(row2);

    /* ---------------- Recent sales + low stock ---------------- */
    const row3 = el('div', { class: 'split' });

    row3.appendChild(tableCard('Recent Sales', 'Last 8 invoices', [
      { key: 'invoice_no', label: 'Invoice' },
      { key: 'date', label: 'Time', type: 'datetime' },
      { key: 'customer_name', label: 'Customer' },
      { key: 'cashier', label: 'Cashier' },
      { key: 'total', label: 'Amount', type: 'money' }
    ], d.recent_sales, {
      emptyText: 'No sales recorded yet.',
      emptyIcon: '🧾',
      onRowClick: can('sales.view') ? row => POS.showInvoice(row.id) : null,
      headRight: can('sales.view')
        ? el('button', { class: 'btn btn-sm', text: 'View all',
            onclick: () => App.go('sales') })
        : null
    }));

    row3.appendChild(tableCard('Low / Out of Stock', 'These items need reordering', [
      { key: 'name', label: 'Product' },
      { key: 'category', label: 'Category' },
      {
        key: 'stock_qty', label: 'Stock', type: 'num',
        render: r => '<span class="badge ' + (r.stock_qty <= 0 ? 'bad' : 'warn') + '">' +
          num(r.stock_qty) + ' ' + esc(r.unit) + '</span>'
      },
      { key: 'low_stock_alert', label: 'Alert at', type: 'num' }
    ], d.low_stock_items, {
      emptyText: 'Stock levels are healthy. 👍',
      emptyIcon: '✅',
      headRight: can('stock.view')
        ? el('button', { class: 'btn btn-sm', text: 'Open Stock',
            onclick: () => App.go('stock') })
        : null
    }));
    wrap.appendChild(row3);

    /* ---------------- Payment + returns ---------------- */
    const row4 = el('div', { class: 'split' });
    row4.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: "Today's Payments" }),
          el('p', { class: 'muted', text: 'How the money came in' })
        ])
      ]),
      el('div', { class: 'card-body' },
        hBarList(d.payments.map(p => ({
          label: PAYMENT_LABELS[p.method] || p.method, value: p.total
        })), { emptyText: 'No payments received yet today.' }))
    ]));

    row4.appendChild(tableCard('Recent Returns', 'Last 6 return invoices', [
      { key: 'return_no', label: 'Return No' },
      { key: 'invoice_no', label: 'Against Invoice' },
      { key: 'date', label: 'Date', type: 'date' },
      { key: 'return_type', label: 'Type',
        render: r => '<span class="badge ' +
          (r.return_type === 'full' ? 'bad' : 'warn') + '">' +
          (r.return_type === 'full' ? 'Full' : 'Partial') + '</span>' },
      { key: 'total', label: 'Refunded', type: 'money' }
    ], d.recent_returns || [], {
      emptyText: 'No returns recorded.',
      emptyIcon: '↩️',
      headRight: can('returns.view')
        ? el('button', { class: 'btn btn-sm', text: 'Open Returns',
            onclick: () => App.go('returns') })
        : null
    }));
    wrap.appendChild(row4);

    /* ---------------- Expiry ---------------- */
    wrap.appendChild(tableCard('Expiry Alert', 'Items expiring within 30 days', [
      { key: 'name', label: 'Product' },
      { key: 'expiry_date', label: 'Expiry', type: 'date' },
      { key: 'stock_qty', label: 'Stock', type: 'num' }
    ], d.expiring, {
      emptyText: 'Nothing is expiring soon.',
      emptyIcon: '📅'
    }));

    view.appendChild(wrap);
  }
};

const PAYMENT_LABELS = {
  cash: 'Cash', card: 'Card', easypaisa: 'EasyPaisa',
  jazzcash: 'JazzCash', bank: 'Bank Transfer', credit: 'Credit (Udhaar)'
};
