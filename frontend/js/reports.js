/* ==========================================================================
   reports.js - Reports section
   Daily / Weekly / Monthly / Yearly sales, purchase, profit, stock reports
   ========================================================================== */
'use strict';

const REPORT_TYPES = [
  { key: 'sales',    label: 'Sales Report',      icon: '💰',
    desc: 'How much was sold — daily, weekly, monthly, yearly' },
  { key: 'profit',   label: 'Profit & Loss',     icon: '📈',
    desc: 'Sale, cost and net profit', perm: 'reports.profit' },
  { key: 'purchase', label: 'Purchase Report',   icon: '🚚',
    desc: 'What was bought, what is paid and what is owed' },
  { key: 'return',   label: 'Return Report',     icon: '↩️',
    desc: 'Returned invoices, refunds and reasons' },
  { key: 'product',  label: 'Product wise Sale', icon: '📦',
    desc: 'How much of each product was sold' },
  { key: 'category', label: 'Category wise',     icon: '🏷',
    desc: 'Which category brought in what' },
  { key: 'stock',    label: 'Current Stock',     icon: '🗃',
    desc: "Today's full stock position and its value" },
  { key: 'user',     label: 'Cashier wise Sale', icon: '👤',
    desc: 'How much each user sold' },
  { key: 'payment',  label: 'Payment Methods',   icon: '💳',
    desc: 'Cash, card, EasyPaisa — what came in how' }
];

const PERIODS = [
  { key: 'today', label: 'Today (Daily)' },
  { key: 'yesterday', label: 'Yesterday' },
  { key: 'last7', label: 'Last 7 days' },
  { key: 'week', label: 'This week (Weekly)' },
  { key: 'month', label: 'This month (Monthly)' },
  { key: 'last_month', label: 'Last month' },
  { key: 'year', label: 'This year (Yearly)' },
  { key: 'last_year', label: 'Last year' },
  { key: 'custom', label: 'Custom dates…' }
];

const Reports = {
  type: 'sales',
  period: 'month',
  from: todayStr(-30),
  to: todayStr(),
  group: '',
  data: null,

  async render(view) {
    const sidebar = el('div', { class: 'card', style: 'align-self:start' });
    const content = el('div');

    /* ---------- Report type list ---------- */
    const list = el('div', { class: 'card-body', style: 'padding:10px' });
    REPORT_TYPES.forEach(t => {
      if (t.perm && !can(t.perm)) return;
      list.appendChild(el('button', {
        class: 'nav-item' + (Reports.type === t.key ? ' active' : ''),
        style: Reports.type === t.key ? '' : 'color:var(--ink-2)',
        onclick: () => {
          Reports.type = t.key;
          view.innerHTML = '';
          Reports.render(view);
        }
      }, [
        el('span', { style: 'font-size:16px', text: t.icon }),
        el('span', { class: 'nav-label' }, [
          el('strong', { text: t.label, style: 'display:block;font-size:13px' }),
          el('small', { text: t.desc,
            style: 'font-size:11px;opacity:.72;display:block;line-height:1.35' })
        ])
      ]));
    });
    sidebar.appendChild(el('div', { class: 'card-head' },
      el('h3', { text: 'Choose a report' })));
    sidebar.appendChild(list);

    /* ---------- Filters ---------- */
    const periodSel = el('select');
    PERIODS.forEach(p => periodSel.appendChild(
      el('option', { value: p.key, text: p.label, selected: p.key === Reports.period })));

    const fromInput = el('input', { type: 'date', value: Reports.from });
    const toInput = el('input', { type: 'date', value: Reports.to });
    const customBox = el('div', {
      class: 'row' + (Reports.period === 'custom' ? '' : ' hidden')
    }, [
      el('span', { class: 'muted', text: 'From' }), fromInput,
      el('span', { class: 'muted', text: 'To' }), toInput
    ]);

    const groupSel = el('select', {}, [
      el('option', { value: '', text: 'Auto grouping' }),
      el('option', { value: 'day', text: 'Daily' }),
      el('option', { value: 'week', text: 'Weekly' }),
      el('option', { value: 'month', text: 'Monthly' }),
      el('option', { value: 'year', text: 'Yearly' })
    ]);
    groupSel.value = Reports.group;

    periodSel.addEventListener('change', () => {
      Reports.period = periodSel.value;
      customBox.classList.toggle('hidden', Reports.period !== 'custom');
      if (Reports.period !== 'custom') load();
    });
    [fromInput, toInput, groupSel].forEach(n => n.addEventListener('change', () => {
      Reports.from = fromInput.value;
      Reports.to = toInput.value;
      Reports.group = groupSel.value;
      load();
    }));

    const resultBox = el('div');

    const load = async () => {
      showLoader();
      try {
        Reports.data = await Api.get('/data/reports/generate', {
          type: Reports.type, period: Reports.period,
          from: fromInput.value, to: toInput.value, group: groupSel.value
        });
        Reports.paint(resultBox);
      } catch (err) {
        resultBox.innerHTML = '';
        resultBox.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };

    content.appendChild(el('div', { class: 'toolbar' }, [
      periodSel, customBox, groupSel,
      el('div', { class: 'grow' }),
      can('reports.export') ? el('button', { class: 'btn', text: '⬇ CSV',
        onclick: () => Reports.exportCsv() }) : null,
      can('reports.export') ? el('button', { class: 'btn btn-primary', text: '🖨 Print',
        onclick: () => Reports.print() }) : null
    ]));
    content.appendChild(resultBox);

    const layout = el('div', {
      style: 'display:grid;grid-template-columns:272px minmax(0,1fr);gap:16px;' +
             'align-items:start'
    }, [sidebar, content]);
    if (window.innerWidth < 980) layout.style.gridTemplateColumns = '1fr';
    view.appendChild(layout);

    await load();
  },

  paint(host) {
    const d = Reports.data;
    host.innerHTML = '';

    host.appendChild(el('div', { class: 'card', style: 'margin-bottom:16px' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: d.title }),
          el('p', { class: 'muted',
            text: d.range_label + '  •  ' + d.from + ' to ' + d.to +
              (d.note ? '  •  ' + d.note : '') })
        ]),
        el('span', { class: 'badge brand', text: 'Grouping: ' + d.group })
      ])
    ]));

    /* ---- Morning / evening stock retail value ---- */
    if (d.stock_position) {
      const sp = d.stock_position;
      const diff = round2(sp.evening.retail_value - sp.morning.retail_value);
      host.appendChild(el('div', { class: 'card stock-banner',
        style: 'margin-bottom:16px' }, [
        el('div', { class: 'card-head' }, [
          el('div', {}, [
            el('h3', { text: 'Stock Retail Value' }),
            el('p', { class: 'muted',
              text: 'Opening position on ' + sp.morning_date +
                    ' and closing position on ' + sp.evening_date +
                    ', valued at retail (sale) price.' })
          ])
        ]),
        el('div', { class: 'card-body' }, el('div', { class: 'grid-3' }, [
          el('div', { class: 'stock-pos' }, [
            el('div', { class: 'sp-label', text: 'Morning Stock Retail Value' }),
            el('div', { class: 'sp-value', text: money(sp.morning.retail_value) }),
            el('div', { class: 'sp-sub',
              text: num(sp.morning.units) + ' units  •  cost value ' +
                    money(sp.morning.cost_value) })
          ]),
          el('div', { class: 'stock-pos' }, [
            el('div', { class: 'sp-label', text: 'Evening Stock Retail Value' }),
            el('div', { class: 'sp-value', text: money(sp.evening.retail_value) }),
            el('div', { class: 'sp-sub',
              text: num(sp.evening.units) + ' units  •  cost value ' +
                    money(sp.evening.cost_value) })
          ]),
          el('div', { class: 'stock-pos' }, [
            el('div', { class: 'sp-label', text: 'Change Through the Day' }),
            el('div', { class: 'sp-value',
              style: 'color:' + (diff < 0 ? 'var(--bad)' : 'var(--accent)'),
              text: (diff >= 0 ? '+' : '') + money(diff) }),
            el('div', { class: 'sp-sub',
              text: diff < 0 ? 'Stock went out of the shop (sales)'
                             : 'Stock came into the shop (purchases)' })
          ])
        ]))
      ]));
    }

    /* ---- Summary cards ---- */
    if (d.cards && d.cards.length) {
      const grid = el('div', { class: 'kpi-grid', style: 'margin-bottom:16px' });
      d.cards.forEach(c => grid.appendChild(kpiCard({
        label: c.label,
        value: c.type === 'money' ? money(c.value)
          : c.type === 'percent' ? pct(c.value)
          : c.type === 'num' ? num(c.value)
          : Number(c.value || 0).toLocaleString('en-US'),
        sub: c.sub, accent: c.accent || '', icon: 'money'
      })));
      host.appendChild(grid);
    }

    /* ---- Chart ---- */
    if (d.series && d.series.length > 1) {
      const chart = ['sales', 'profit', 'purchase', 'return'].indexOf(d.type) !== -1
        && d.group === 'day'
        ? areaChart(d.series, { height: 250 })
        : barChart(d.series, { height: 250, alt: d.type === 'purchase' });
      host.appendChild(el('div', { class: 'card', style: 'margin-bottom:16px' }, [
        el('div', { class: 'card-head' },
          el('h3', { text: (d.series_label || 'Trend') + ' chart' })),
        el('div', { class: 'card-body' }, chart)
      ]));
    }

    /* ---- Main table ---- */
    host.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Details' }),
          el('p', { class: 'muted', text: d.rows.length + ' rows' })
        ])
      ]),
      el('div', { class: 'card-body tight' },
        dataTable(d.columns, d.rows, {
          totals: d.totals, totalsLabel: 'GRAND TOTAL',
          emptyText: 'No records found for this period.', emptyIcon: '📊'
        }))
    ]));

    /* ---- Extra tables ---- */
    [d.extra_table, d.second_table].forEach(tbl => {
      if (!tbl) return;
      host.appendChild(el('div', { class: 'card', style: 'margin-top:16px' }, [
        el('div', { class: 'card-head' }, el('h3', { text: tbl.title })),
        el('div', { class: 'card-body tight' },
          dataTable(tbl.columns, tbl.rows, {}))
      ]));
    });
  },

  exportCsv() {
    const d = Reports.data;
    if (!d) return;
    downloadCsv(d.type + '-report-' + d.from + '_' + d.to + '.csv', d.columns, d.rows);
  },

  print() {
    const d = Reports.data;
    if (!d) return;
    const s = d.shop;

    const fmt = (v, t) => t === 'money' ? money(v, false)
      : t === 'percent' ? pct(v)
      : t === 'num' ? num(v)
      : t === 'int' ? Number(v || 0).toLocaleString('en-US')
      : (v === null || v === undefined ? '-' : String(v));

    let head = '';
    d.columns.forEach(c => {
      head += '<th class="' + (isNumeric(c.type) ? 'num' : '') + '">' +
        esc(c.label) + '</th>';
    });

    let body = '';
    d.rows.forEach(r => {
      body += '<tr>';
      d.columns.forEach(c => {
        body += '<td class="' + (isNumeric(c.type) ? 'num' : '') + '">' +
          esc(fmt(r[c.key], c.type)) + '</td>';
      });
      body += '</tr>';
    });

    let foot = '<tr>';
    d.columns.forEach((c, i) => {
      if (i === 0) foot += '<td><b>GRAND TOTAL</b></td>';
      else if (d.totals && d.totals[c.key] !== undefined && isNumeric(c.type)) {
        foot += '<td class="num"><b>' + esc(fmt(d.totals[c.key], c.type)) + '</b></td>';
      } else foot += '<td></td>';
    });
    foot += '</tr>';

    let cards = '';
    (d.cards || []).forEach(c => {
      cards += '<div class="p-card">' + esc(c.label) + '<b>' +
        esc(fmt(c.value, c.type)) + '</b>' +
        (c.sub ? '<small>' + esc(c.sub) + '</small>' : '') + '</div>';
    });

    let extra = '';
    [d.extra_table, d.second_table].forEach(tbl => {
      if (!tbl) return;
      let eh = '', eb = '';
      tbl.columns.forEach(c => {
        eh += '<th class="' + (isNumeric(c.type) ? 'num' : '') + '">' +
          esc(c.label) + '</th>';
      });
      tbl.rows.forEach(r => {
        eb += '<tr>';
        tbl.columns.forEach(c => {
          eb += '<td class="' + (isNumeric(c.type) ? 'num' : '') + '">' +
            esc(fmt(r[c.key], c.type)) + '</td>';
        });
        eb += '</tr>';
      });
      extra += '<h2>' + esc(tbl.title) + '</h2><table><thead><tr>' + eh +
        '</tr></thead><tbody>' + eb + '</tbody></table>';
    });

    let stockLine = '';
    if (d.stock_position) {
      const sp = d.stock_position;
      stockLine =
        '<div class="p-cards"><div class="p-card">Morning Stock Retail Value<b>' +
        money(sp.morning.retail_value, false) + '</b><small>Opening on ' +
        esc(sp.morning_date) + '</small></div>' +
        '<div class="p-card">Evening Stock Retail Value<b>' +
        money(sp.evening.retail_value, false) + '</b><small>Closing on ' +
        esc(sp.evening_date) + '</small></div>' +
        '<div class="p-card">Change Through the Period<b>' +
        money(round2(sp.evening.retail_value - sp.morning.retail_value), false) +
        '</b></div></div>';
    }

    printHtml(
      '<div class="print-report">' +
      '<div class="p-head"><h1>' + esc(s.shop_name) + '</h1>' +
      '<div>' + esc(s.shop_address) +
      (s.shop_phone ? ' | Ph: ' + esc(s.shop_phone) : '') +
      (s.shop_website ? ' | ' + esc(s.shop_website) : '') + '</div>' +
      '<h2 style="border:0;margin:8px 0 0">' + esc(d.title) + '</h2>' +
      '<div style="font-size:11px">' + esc(d.range_label) + '</div></div>' +
      '<div class="p-meta"><span><b>Period:</b> ' + esc(d.from) + ' to ' +
      esc(d.to) + '</span><span><b>Generated:</b> ' + dateTimeFmt(d.generated_at) +
      '</span><span><b>By:</b> ' + esc(d.generated_by) + '</span></div>' +
      stockLine +
      (cards ? '<div class="p-cards">' + cards + '</div>' : '') +
      '<table><thead><tr>' + head + '</tr></thead><tbody>' + body +
      '</tbody><tfoot>' + foot + '</tfoot></table>' +
      extra +
      '<div class="p-sign"><div>Prepared By</div><div>Checked By</div>' +
      '<div>Authorised Signature</div></div>' +
      '<div class="p-foot">' + esc(s.shop_name) + ' — ' + esc(d.title) +
      ' — Computer generated report</div></div>'
    );
  }
};
