/* ==========================================================================
   widows.js - Widow List section
   A register of the widows who receive a monthly grocery allowance.
   ========================================================================== */
'use strict';

const Widows = {
  data: { widows: [], summary: {}, counts: {} },
  filters: { q: '', status: 'active', sort: 'name', month: '' },

  /* ==================================================== SCREEN ========= */
  async render(view) {
    const toolbar = el('div', { class: 'toolbar' });
    const body = el('div');

    const searchBox = el('input', { type: 'search', value: Widows.filters.q,
      placeholder: 'Name, ID card, hospital copy, phone…' });
    const statusSel = el('select', {}, [
      el('option', { value: 'active', text: 'Active only' }),
      el('option', { value: 'inactive', text: 'Inactive only' }),
      el('option', { value: 'all', text: 'All records' })
    ]);
    statusSel.value = Widows.filters.status;
    const sortSel = el('select', {}, [
      el('option', { value: 'name', text: 'Sort: Name (A-Z)' }),
      el('option', { value: 'amount_desc', text: 'Sort: Amount (high to low)' }),
      el('option', { value: 'amount_asc', text: 'Sort: Amount (low to high)' }),
      el('option', { value: 'newest', text: 'Sort: Newest first' })
    ]);
    sortSel.value = Widows.filters.sort;

    const monthSel = el('select', { id: 'widow-month',
      title: 'Which month to show the purchases for' });

    const load = async () => {
      Widows.filters.q = searchBox.value.trim();
      Widows.filters.status = statusSel.value;
      Widows.filters.sort = sortSel.value;
      Widows.filters.month = monthSel.value || '';
      showLoader();
      try {
        Widows.data = await Api.get('/data/widows/list', Widows.filters);
        if (!monthSel.options.length) {
          (Widows.data.months || []).forEach(m => monthSel.appendChild(
            el('option', { value: m.key, text: m.label })));
          monthSel.value = (Widows.data.summary || {}).month || '';
          Widows.filters.month = monthSel.value;
        }
        Widows.paint(body);
      } catch (err) {
        body.innerHTML = '';
        body.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };
    Widows.reload = load;

    searchBox.addEventListener('input', debounce(load, 320));
    [statusSel, sortSel, monthSel].forEach(n => n.addEventListener('change', load));

    toolbar.appendChild(el('div', { class: 'search' }, searchBox));
    toolbar.appendChild(statusSel);
    toolbar.appendChild(sortSel);
    toolbar.appendChild(monthSel);
    const right = el('div', { class: 'row', style: 'margin-left:auto;gap:8px' });
    if (can('widows.export')) {
      right.appendChild(el('button', { class: 'btn', text: 'Export CSV',
        title: 'Export the list to Excel / CSV', onclick: () => Widows.exportCsv() }));
      right.appendChild(el('button', { class: 'btn', text: 'Print List',
        onclick: () => Widows.print() }));
    }
    if (can('widows.manage')) {
      right.appendChild(el('button', { class: 'btn btn-primary',
        text: '+ Add Widow', onclick: () => Widows.edit(null) }));
    }
    toolbar.appendChild(right);

    view.appendChild(toolbar);
    view.appendChild(body);
    await load();
  },

  paint(host) {
    const d = Widows.data;
    const s = d.summary || {};
    host.innerHTML = '';

    host.appendChild(statStrip([
      { label: 'Widows Listed', value: String(s.widows || 0) },
      { label: 'Monthly Allowance', value: money(s.monthly_total) },
      { label: 'Taken in ' + (s.month_label || ''), value: money(s.used_total),
        color: 'var(--brand)' },
      { label: 'Still Remaining', value: money(s.remaining_total) },
      { label: 'Widows Who Took', value: String(s.taken_count || 0) + ' of ' +
        String(s.widows || 0) },
      { label: 'Yearly Commitment', value: money(s.yearly_total) },
      { label: 'Active', value: String((d.counts || {}).active || 0) },
      { label: 'Inactive', value: String((d.counts || {}).inactive || 0) }
    ]));

    host.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Widow List' }),
          el('p', { class: 'muted',
            text: 'Monthly grocery allowance allotted to each widow, and how '
              + 'much of it has been taken in ' + (s.month_label || 'this month')
              + '. Click a row to see the bills.' })
        ])
      ]),
      el('div', { class: 'card-body tight' }, dataTable([
        { key: 'widow_name', label: 'Widow Name',
          render: r => '<strong>' + esc(r.widow_name) + '</strong>' +
            (r.note ? '<br><span class="muted" style="font-size:11.5px">' +
              esc(r.note) + '</span>' : '') },
        { key: 'id_card_number', label: 'ID Card Number',
          render: r => r.id_card_number
            ? '<span class="mono">' + esc(r.id_card_number) + '</span>' : '-' },
        { key: 'hospital_copy_number', label: 'Hospital Copy No' },
        { key: 'phone', label: 'Phone Number' },
        { key: 'address', label: 'Address',
          render: r => esc(truncate(r.address || '-', 42)) },
        { key: 'monthly_amount', label: 'Allotted / Month', type: 'money' },
        { key: 'month_used', label: 'Taken This Month', type: 'money',
          render: r => r.month_used
            ? '<strong>' + esc(money(r.month_used)) + '</strong>' +
              '<br><span class="muted" style="font-size:11px">' +
              r.month_invoices + ' bill' + (r.month_invoices > 1 ? 's' : '') +
              '</span>'
            : '<span class="muted">Not taken yet</span>' },
        { key: 'month_remaining', label: 'Remaining', type: 'money',
          render: r => r.month_over
            ? '<span class="badge bad">Over by ' + esc(money(r.month_over)) +
              '</span>'
            : '<span class="' + (r.month_remaining <= 0 ? 'badge good' : '') +
              '">' + esc(money(r.month_remaining)) +
              (r.month_remaining <= 0 ? ' — fully used' : '') + '</span>' },
        { key: 'month_percent', label: 'Used',
          render: r => Widows.bar(r.month_percent) },
        { key: 'status', label: 'Status',
          render: r => '<span class="badge ' +
            (r.status === 'active' ? 'good' : 'bad') + '">' +
            (r.status === 'active' ? 'Active' : 'Inactive') + '</span>' }
      ], d.widows, {
        emptyText: 'No widow has been added yet.',
        emptyIcon: '📋',
        onRowClick: row => Widows.detail(row),
        totals: { monthly_amount: s.monthly_total, month_used: s.used_total,
                  month_remaining: s.remaining_total },
        totalsLabel: 'TOTAL',
        actions: row => can('widows.manage') ? [
          smallBtn('Edit', '', () => Widows.edit(row)),
          smallBtn(row.status === 'active' ? 'Disable' : 'Enable', '',
            () => Widows.toggle(row)),
          smallBtn('🗑', 'btn-danger', () => Widows.remove(row), 'Delete')
        ] : [smallBtn('View', '', () => Widows.detail(row))]
      }))
    ]));
  },

  /** A thin bar showing how much of the allowance has been used. */
  bar(percent) {
    const pct = Math.min(100, Math.max(0, Number(percent) || 0));
    const colour = pct >= 100 ? 'var(--bad)'
                 : pct >= 80  ? 'var(--warn)' : 'var(--good)';
    return '<div class="use-bar" title="' + pct + '% used">' +
      '<i style="width:' + pct + '%;background:' + colour + '"></i></div>' +
      '<span class="use-pct">' + pct + '%</span>';
  },

  /* ==================================================== DETAIL ========= */
  async detail(row) {
    showLoader();
    let d;
    try {
      d = await Api.get('/data/widows/detail',
        { id: row.id, month: Widows.filters.month || '' });
    } catch (err) {
      hideLoader(); toast(err.message, 'error'); return;
    }
    hideLoader();

    const w = d.widow;
    const info = el('table', { class: 'data' }, el('tbody', {}, [
      ['Widow Name', w.widow_name],
      ['ID Card Number', w.id_card_number || '-'],
      ['Hospital Copy Number', w.hospital_copy_number || '-'],
      ['Phone Number', w.phone || '-'],
      ['Address', w.address || '-'],
      ['Monthly Amount Allotted', money(w.monthly_amount)],
      ['Yearly Amount', money(w.monthly_amount * 12)],
      ['Status', w.status === 'active' ? 'Active' : 'Inactive'],
      ['Note', w.note || '-'],
      ['Added On', dateFmt(w.created_at)]
    ].map(([k, v]) => el('tr', {}, [
      el('td', { html: '<span class="muted">' + esc(k) + '</span>',
                 style: 'width:46%' }),
      el('td', { html: '<strong>' + esc(v) + '</strong>' })
    ]))));

    /* --- this month's position --- */
    const pct = Math.min(100, w.month_percent);
    const month = el('div', { class: 'widow-month' }, [
      el('div', { class: 'wm-head' }, [
        el('strong', { text: 'Grocery taken in ' + w.month_label }),
        el('span', { class: 'badge ' + (w.month_over ? 'bad'
            : w.month_remaining <= 0 ? 'good' : 'info'),
          text: w.month_over ? 'Over the allowance'
              : w.month_remaining <= 0 ? 'Fully used'
              : w.month_used ? pct + '% used' : 'Nothing taken yet' })
      ]),
      el('div', { class: 'wm-figs' }, [
        el('div', {}, [ el('span', { text: 'Allotted' }),
                        el('b', { text: money(w.monthly_amount) }) ]),
        el('div', {}, [ el('span', { text: 'Taken' }),
                        el('b', { text: money(w.month_used) }) ]),
        el('div', {}, [ el('span', { text: w.month_over ? 'Over by' : 'Remaining' }),
                        el('b', { class: w.month_over ? 'over' : '',
                          text: money(w.month_over || w.month_remaining) }) ])
      ]),
      el('div', { class: 'wc-bar' },
        el('i', { style: 'width:' + pct + '%;background:' +
          (pct >= 100 ? 'var(--bad)' : pct >= 80 ? 'var(--warn)' : 'var(--good)') }))
    ]);

    /* --- the bills of that month --- */
    let handle = null;
    const bills = (d.purchases || []).length
      ? dataTable([
          { key: 'invoice_no', label: 'Invoice',
            render: r => '<strong>' + esc(r.invoice_no) + '</strong>' },
          { key: 'date', label: 'Date', type: 'datetime' },
          { key: 'item_count', label: 'Items', type: 'int' },
          { key: 'total', label: 'Bill', type: 'money' },
          { key: 'returned_total', label: 'Returned', type: 'money' },
          { key: 'net_total', label: 'Counted', type: 'money' },
          { key: 'cashier', label: 'Cashier' }
        ], d.purchases, {
          totals: { net_total: w.month_used },
          totalsLabel: 'TOTAL TAKEN',
          onRowClick: r => { if (handle) handle.close(); POS.showInvoice(r.id); }
        })
      : el('p', { class: 'muted',
          text: 'No grocery was taken in ' + w.month_label + '.' });

    /* --- month by month --- */
    const history = (d.history || []).length
      ? dataTable([
          { key: 'month_label', label: 'Month' },
          { key: 'invoices', label: 'Bills', type: 'int' },
          { key: 'used', label: 'Grocery Taken', type: 'money' }
        ], d.history, {})
      : null;

    handle = openModal({
      title: w.widow_name,
      subtitle: 'Monthly allowance ' + money(w.monthly_amount) +
        '  •  ' + money(w.month_used) + ' taken in ' + w.month_label,
      size: 'wide',
      body: el('div', { class: 'widow-detail' }, [
        el('div', { class: 'widow-split' }, [ info, month ]),
        el('h4', { class: 'sec-title', text: 'Bills of ' + w.month_label }),
        bills,
        history ? el('h4', { class: 'sec-title', text: 'Month by month' }) : null,
        history
      ]),
      footer: [
        can('widows.manage')
          ? { label: 'Edit', class: 'btn-primary',
              onClick: close => { close(); Widows.edit(w); } }
          : null,
        { label: 'Close' }
      ]
    });
  },

  /* ================================================ ADD / EDIT ========= */
  edit(row) {
    const r = row || {};
    const f = {
      widow_name: el('input', { type: 'text', value: r.widow_name || '',
        placeholder: 'Full name', required: 'required' }),
      id_card_number: el('input', { type: 'text', value: r.id_card_number || '',
        placeholder: '35201-1234567-1', maxlength: '15' }),
      hospital_copy_number: el('input', { type: 'text',
        value: r.hospital_copy_number || '', placeholder: 'HC-2024-0101' }),
      phone: el('input', { type: 'text', value: r.phone || '',
        placeholder: '0300-1234567' }),
      monthly_amount: el('input', { type: 'number', step: '1', min: '0',
        value: r.monthly_amount !== undefined ? r.monthly_amount : 0 }),
      status: el('select', {}, [
        el('option', { value: 'active', text: 'Active' }),
        el('option', { value: 'inactive', text: 'Inactive' })
      ]),
      address: el('textarea', { rows: '2', placeholder: 'House / street / area' }),
      note: el('input', { type: 'text', value: r.note || '',
        placeholder: 'Any extra detail (optional)' })
    };
    f.status.value = r.status || 'active';
    f.address.value = r.address || '';

    /* Format the CNIC as it is typed: 35201-1234567-1 */
    f.id_card_number.addEventListener('input', () => {
      const digits = f.id_card_number.value.replace(/\D/g, '').slice(0, 13);
      let out = digits;
      if (digits.length > 5) out = digits.slice(0, 5) + '-' + digits.slice(5);
      if (digits.length > 12) out = digits.slice(0, 5) + '-' + digits.slice(5, 12) +
        '-' + digits.slice(12);
      f.id_card_number.value = out;
    });

    const field = (label, node, hint) => el('label', { class: 'field' }, [
      el('span', { text: label }), node,
      hint ? el('small', { class: 'muted', text: hint }) : null
    ]);

    const body = el('div', { class: 'stack-sm' }, [
      el('div', { class: 'grid-2' }, [
        field('Widow Name *', f.widow_name),
        field('Phone Number', f.phone)
      ]),
      el('div', { class: 'grid-2' }, [
        field('ID Card Number (CNIC)', f.id_card_number, '13 digits'),
        field('Hospital Copy Number', f.hospital_copy_number)
      ]),
      el('div', { class: 'grid-2' }, [
        field('Monthly Amount Allotted (' + currency() + ') *', f.monthly_amount),
        field('Status', f.status)
      ]),
      field('Address', f.address),
      field('Note', f.note)
    ]);

    const modal = openModal({
      title: row ? 'Edit Widow Record' : 'Add New Widow',
      subtitle: row ? r.widow_name
        : 'Enter the widow\u2019s details and the amount allotted each month.',
      body,
      footer: [
        { label: 'Cancel' },
        { label: row ? 'Save Changes' : 'Add to List', class: 'btn-primary',
          onClick: async () => {
            const payload = { id: r.id || 0 };
            Object.keys(f).forEach(k => { payload[k] = f[k].value; });
            if (!payload.widow_name.trim()) {
              toast('The widow\u2019s name is required.', 'error');
              f.widow_name.focus();
              return;
            }
            showLoader();
            try {
              const res = await Api.post('/data/widows/save', payload);
              toast(res.message, 'success');
              modal.close();
              Widows.reload();
            } catch (err) { toast(err.message, 'error'); }
            finally { hideLoader(); }
          } }
      ]
    });
  },

  async toggle(row) {
    try {
      const res = await Api.post('/data/widows/toggle', { id: row.id });
      toast(res.message, 'success');
      Widows.reload();
    } catch (err) { toast(err.message, 'error'); }
  },

  async remove(row) {
    const ok = await confirmDialog({
      title: 'Delete this record?',
      message: row.widow_name + ' will be removed from the widow list.',
      warning: 'To keep the record but stop the allowance, use Disable instead.',
      danger: true, confirmLabel: 'Yes, delete'
    });
    if (!ok) return;
    try {
      const res = await Api.post('/data/widows/delete', { id: row.id });
      toast(res.message, 'success');
      Widows.reload();
    } catch (err) { toast(err.message, 'error'); }
  },

  /* ============================================== EXPORT / PRINT ======= */
  exportCsv() {
    const cols = [
      { key: 'widow_name', label: 'Widow Name' },
      { key: 'id_card_number', label: 'ID Card Number' },
      { key: 'hospital_copy_number', label: 'Hospital Copy Number' },
      { key: 'phone', label: 'Phone Number' },
      { key: 'address', label: 'Address' },
      { key: 'monthly_amount', label: 'Monthly Amount (PKR)' },
      { key: 'month_label', label: 'Month' },
      { key: 'month_used', label: 'Grocery Taken (PKR)' },
      { key: 'month_invoices', label: 'Bills' },
      { key: 'month_remaining', label: 'Remaining (PKR)' },
      { key: 'status', label: 'Status' },
      { key: 'note', label: 'Note' }
    ];
    downloadCsv('widow-list-' + todayStr() + '.csv', cols, Widows.data.widows);
  },

  print() {
    const s = State.settings;
    const sum = Widows.data.summary || {};
    let rows = '';
    Widows.data.widows.forEach((w, i) => {
      rows += '<tr><td>' + (i + 1) + '</td><td>' + esc(w.widow_name) + '</td><td>' +
        esc(w.id_card_number || '-') + '</td><td>' +
        esc(w.hospital_copy_number || '-') + '</td><td>' + esc(w.phone || '-') +
        '</td><td>' + esc(w.address || '-') + '</td><td class="num">' +
        money(w.monthly_amount, false) + '</td><td class="num">' +
        money(w.month_used, false) + '</td><td class="num">' +
        (w.month_over ? '(' + money(w.month_over, false) + ' over)'
                      : money(w.month_remaining, false)) +
        '</td><td></td></tr>';
    });
    printHtml(
      '<div class="print-report">' +
      '<div class="p-head"><h1>' + esc(s.shop_name) + '</h1>' +
      '<div>' + esc(s.shop_address) + ' | ' + esc(s.shop_phone) + '</div>' +
      '<h2 style="border:0;margin:6px 0 0">Widow List — Monthly Grocery Allowance</h2>' +
      '<div style="margin-top:3px">' + esc(sum.month_label || '') + '</div>' +
      '</div>' +
      '<div class="p-meta"><span>Date: ' + dateTimeFmt(new Date().toISOString()) +
      '</span><span>Records: ' + Widows.data.widows.length + '</span></div>' +
      '<div class="p-cards">' +
      '<div class="p-card">Widows<b>' + (sum.widows || 0) + '</b></div>' +
      '<div class="p-card">Monthly Total<b>' + money(sum.monthly_total, false) +
      '</b></div><div class="p-card">Grocery Taken<b>' +
      money(sum.used_total, false) + '</b></div>' +
      '<div class="p-card">Still Remaining<b>' +
      money(sum.remaining_total, false) + '</b></div>' +
      '<div class="p-card">Yearly Total<b>' +
      money(sum.yearly_total, false) + '</b></div></div>' +
      '<table><thead><tr><th>#</th><th>Widow Name</th><th>ID Card No</th>' +
      '<th>Hospital Copy No</th><th>Phone</th><th>Address</th>' +
      '<th class="num">Allotted</th><th class="num">Taken</th>' +
      '<th class="num">Remaining</th><th style="width:14%">Receiver Signature</th>' +
      '</tr></thead><tbody>' + rows +
      '<tr><td colspan="6"><b>TOTAL</b></td><td class="num"><b>' +
      money(sum.monthly_total, false) + '</b></td><td class="num"><b>' +
      money(sum.used_total, false) + '</b></td><td class="num"><b>' +
      money(sum.remaining_total, false) + '</b></td><td></td></tr>' +
      '</tbody></table>' +
      '<div class="p-sign"><div>Prepared By</div><div>Checked By</div>' +
      '<div>Authorised Signature</div></div>' +
      '<div class="p-foot">' + esc(s.shop_name) + ' — Widow List — ' +
      esc(s.shop_website || '') + '</div></div>'
    );
  }
};
