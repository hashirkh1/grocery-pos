/* ==========================================================================
   returns.js - Return Invoice section
   Look up a sale invoice and return it in full, or only selected items.
   ========================================================================== */
'use strict';

const Returns = {
  tab: 'new',
  sale: null,          // the invoice currently loaded
  lines: {},           // sale_item_id -> qty being returned
  reasons: [],
  pendingInvoice: '',  // set when another screen jumps here

  /** Called from the POS / Sale Invoices screens. */
  openInvoice(invoiceNo) {
    Returns.pendingInvoice = invoiceNo || '';
    Returns.tab = 'new';
    App.go('returns');
  },

  /* ==================================================== SHELL ========== */
  async render(view) {
    const tabs = el('div', { class: 'tabs' });
    const panel = el('div');

    const paint = () => {
      $$('.tab', tabs).forEach(b =>
        b.classList.toggle('active', b.dataset.tab === Returns.tab));
      panel.innerHTML = '';
      if (Returns.tab === 'new') Returns.renderNew(panel);
      else Returns.renderHistory(panel);
    };

    [['new', 'New Return'], ['history', 'Return History']].forEach(([key, label]) => {
      if (key === 'new' && !can('returns.create')) return;
      tabs.appendChild(el('button', {
        class: 'tab', dataset: { tab: key }, text: label,
        onclick: () => { Returns.tab = key; paint(); }
      }));
    });

    if (!can('returns.create')) Returns.tab = 'history';

    view.appendChild(tabs);
    view.appendChild(panel);
    paint();
  },

  /* ================================================ NEW RETURN ========= */
  renderNew(panel) {
    const stack = el('div', { class: 'stack' });

    const invInput = el('input', {
      type: 'search', id: 'return-invoice-no', autocomplete: 'off',
      placeholder: 'Invoice number, e.g. INV-2612-00001',
      value: Returns.pendingInvoice || ''
    });
    const resultBox = el('div');

    const search = async () => {
      const value = invInput.value.trim();
      if (!value) { toast('Enter an invoice number first.', 'warn'); return; }
      showLoader();
      try {
        const res = await Api.get('/data/returns/lookup', { invoice_no: value });
        Returns.sale = res.sale;
        Returns.reasons = res.reasons || [];
        Returns.lines = {};
        resultBox.innerHTML = '';
        resultBox.appendChild(Returns.invoiceCard(res, resultBox));
      } catch (err) {
        Returns.sale = null;
        resultBox.innerHTML = '';
        resultBox.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };

    invInput.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); search(); }
    });

    stack.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Find the invoice' }),
          el('p', { class: 'muted',
            text: 'Type or scan the invoice number of the sale you want to return.' })
        ])
      ]),
      el('div', { class: 'card-body' }, [
        el('div', { class: 'row', style: 'gap:10px;align-items:stretch' }, [
          el('div', { class: 'search', style: 'flex:1' }, invInput),
          el('button', { class: 'btn btn-primary', text: 'Load Invoice',
            onclick: search })
        ])
      ])
    ]));

    stack.appendChild(resultBox);
    panel.appendChild(stack);

    if (Returns.pendingInvoice) {
      const pending = Returns.pendingInvoice;
      Returns.pendingInvoice = '';
      setTimeout(search, 50);
      invInput.value = pending;
    } else {
      setTimeout(() => invInput.focus(), 60);
    }
  },

  /** The loaded invoice: header, items to pick, refund summary. */
  invoiceCard(res, host) {
    const sale = res.sale;
    const stack = el('div', { class: 'stack' });

    /* ---- header ---- */
    stack.appendChild(statStrip([
      { label: 'Invoice', value: sale.invoice_no },
      { label: 'Date', value: dateTimeFmt(sale.date) },
      { label: 'Customer', value: sale.customer_name || '-' },
      { label: 'Cashier', value: sale.cashier || '-' },
      { label: 'Invoice Total', value: money(sale.total) },
      { label: 'Already Returned', value: money(sale.already_returned) },
      { label: 'Still Returnable', value: money(sale.returnable_total) },
      { label: 'Status',
        value: (SALE_STATUS[sale.status] || {}).label || sale.status }
    ]));

    if (!sale.can_return) {
      stack.appendChild(el('div', { class: 'alert alert-warn',
        text: 'This invoice has already been returned in full - there is nothing '
            + 'left to return.' }));
      if ((res.history || []).length) stack.appendChild(Returns.historyCard(res.history));
      return stack;
    }

    /* ---- items ---- */
    const rowsBox = el('tbody');
    const summaryBox = el('div', { class: 'total-box' });

    const recalc = () => {
      let subtotal = 0, units = 0;
      (sale.items || []).forEach(it => {
        const qty = Number(Returns.lines[it.id] || 0);
        if (qty > 0) {
          subtotal += qty * it.unit_price_net;
          units += qty;
        }
      });
      subtotal = round2(subtotal);
      const share = sale.subtotal ? subtotal / sale.subtotal : 0;
      const disc = round2(sale.discount * share);
      const tax = round2(sale.tax * share);
      const refund = round2(subtotal - disc + tax);

      summaryBox.innerHTML = '';
      [
        ['Items selected', num(units, 2) + ' unit(s)'],
        ['Items value', money(subtotal)],
        ['Share of bill discount', '-' + money(disc)],
        ['Share of tax', money(tax)]
      ].forEach(([label, value]) => {
        summaryBox.appendChild(el('div', { class: 'total-line' }, [
          el('span', { text: label }), el('span', { text: value })
        ]));
      });
      summaryBox.appendChild(el('div', { class: 'total-line grand' }, [
        el('span', { text: 'REFUND' }), el('span', { text: money(refund) })
      ]));
      return { subtotal: subtotal, refund: refund, units: units };
    };

    (sale.items || []).forEach(it => {
      const returnable = it.returnable_qty;
      const qtyInput = el('input', {
        type: 'number', min: '0', step: '0.01', value: '0',
        max: String(returnable), style: 'width:110px;text-align:right',
        disabled: returnable <= 0
      });
      const check = el('input', { type: 'checkbox', disabled: returnable <= 0 });

      const sync = () => {
        let q = Number(qtyInput.value) || 0;
        if (q < 0) q = 0;
        if (q > returnable) { q = returnable; qtyInput.value = String(returnable); }
        Returns.lines[it.id] = q;
        check.checked = q > 0;
        recalc();
      };
      qtyInput.addEventListener('input', sync);
      check.addEventListener('change', () => {
        qtyInput.value = check.checked ? String(returnable) : '0';
        sync();
      });

      rowsBox.appendChild(el('tr', { class: returnable <= 0 ? 'muted-row' : '' }, [
        el('td', {}, check),
        el('td', { html: '<strong>' + esc(it.product_name) + '</strong>' }),
        el('td', { class: 'num', text: num(it.qty) + ' ' + (it.unit || '') }),
        el('td', { class: 'num', text: num(it.returned_qty) }),
        el('td', { class: 'num',
          html: '<span class="badge ' + (returnable > 0 ? 'good' : 'bad') + '">' +
                num(returnable) + '</span>' }),
        el('td', { class: 'num', text: money(it.price, false) }),
        el('td', { class: 'num', text: money(it.total, false) }),
        el('td', { class: 'num' }, qtyInput)
      ]));
    });

    const table = el('table', { class: 'data' }, [
      el('thead', {}, el('tr', {}, [
        el('th', { style: 'width:1%' }),
        el('th', { text: 'Product' }),
        el('th', { class: 'num', text: 'Sold' }),
        el('th', { class: 'num', text: 'Returned' }),
        el('th', { class: 'num', text: 'Returnable' }),
        el('th', { class: 'num', text: 'Rate' }),
        el('th', { class: 'num', text: 'Line Total' }),
        el('th', { class: 'num', text: 'Return Qty' })
      ])),
      rowsBox
    ]);

    /* ---- reason / method / note ---- */
    const reasonSel = el('select', {},
      (Returns.reasons.length ? Returns.reasons : ['Other'])
        .map(r => el('option', { value: r, text: r })));
    const methodSel = el('select', {},
      Object.entries(PAYMENT_LABELS)
        .filter(([k]) => k !== 'credit')
        .map(([k, v]) => el('option', { value: k, text: v })));
    methodSel.value = sale.payment_method === 'credit' ? 'cash' : sale.payment_method;
    const noteInput = el('input', { type: 'text',
      placeholder: 'Optional note for this return' });
    const dateInput = el('input', { type: 'date', value: todayStr() });

    const form = el('div', { class: 'grid-4' }, [
      el('label', { class: 'field' }, [el('span', { text: 'Reason' }), reasonSel]),
      el('label', { class: 'field' }, [el('span', { text: 'Refund Method' }), methodSel]),
      el('label', { class: 'field' }, [el('span', { text: 'Return Date' }), dateInput]),
      el('label', { class: 'field' }, [el('span', { text: 'Note' }), noteInput])
    ]);

    const submit = async (type) => {
      const totals = recalc();
      const payload = {
        sale_id: sale.id,
        return_type: type,
        reason: reasonSel.value,
        refund_method: methodSel.value,
        note: noteInput.value.trim(),
        date: dateInput.value || todayStr()
      };
      if (type === 'partial') {
        const items = Object.entries(Returns.lines)
          .filter(([, q]) => Number(q) > 0)
          .map(([id, q]) => ({ sale_item_id: Number(id), qty: Number(q) }));
        if (!items.length) {
          toast('Select at least one item, or use "Return Full Invoice".', 'warn');
          return;
        }
        payload.items = items;
      }

      const ok = await confirmDialog({
        title: type === 'full' ? 'Return the whole invoice?' : 'Return selected items?',
        message: type === 'full'
          ? 'Every remaining item on invoice ' + sale.invoice_no + ' will be returned '
            + 'and the stock will be put back. Refund: '
            + money(sale.returnable_total) + '.'
          : 'The selected items will be returned and the stock will be put back. '
            + 'Refund: ' + money(totals.refund) + '.',
        warning: 'This also updates the sales and profit reports for that date.',
        danger: true,
        confirmLabel: type === 'full' ? 'Yes, return everything' : 'Yes, return these'
      });
      if (!ok) return;

      showLoader();
      try {
        const res = await Api.post('/data/returns/create', payload);
        toast(res.message, 'success');
        Returns.showReturn(res.receipt);
        Returns.sale = null;
        Returns.lines = {};
        App.reload();
      } catch (err) {
        toast(err.message, 'error');
      } finally { hideLoader(); }
    };

    const actions = el('div', { class: 'row wrap', style: 'gap:10px' }, [
      el('button', { class: 'btn btn-warn', text: 'Return Selected Items',
        onclick: () => submit('partial') }),
      el('button', { class: 'btn btn-danger', text: 'Return Full Invoice',
        onclick: () => submit('full') }),
      el('button', { class: 'btn', text: 'Select All',
        onclick: () => {
          $$('input[type=checkbox]', rowsBox).forEach(c => {
            if (!c.disabled && !c.checked) c.click();
          });
        } }),
      el('button', { class: 'btn', text: 'Clear Selection',
        onclick: () => {
          $$('input[type=checkbox]', rowsBox).forEach(c => {
            if (!c.disabled && c.checked) c.click();
          });
        } }),
      can('sales.view') ? el('button', { class: 'btn btn-ghost', text: 'View Receipt',
        onclick: () => POS.showInvoice(sale.id) }) : null
    ]);

    stack.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Choose what to return' }),
          el('p', { class: 'muted',
            text: 'Tick an item to return all of it, or type a smaller quantity.' })
        ])
      ]),
      el('div', { class: 'card-body tight' }, el('div', { class: 'table-wrap' }, table)),
      el('div', { class: 'card-body' }, [form, summaryBox, actions])
    ]));

    if ((res.history || []).length) stack.appendChild(Returns.historyCard(res.history));

    recalc();
    return stack;
  },

  historyCard(history) {
    return tableCard('Earlier returns on this invoice', history.length + ' record(s)', [
      { key: 'return_no', label: 'Return No' },
      { key: 'date', label: 'Date', type: 'date' },
      { key: 'return_type', label: 'Type',
        render: r => r.return_type === 'full' ? 'Full' : 'Partial' },
      { key: 'reason', label: 'Reason' },
      { key: 'user_name', label: 'By' },
      { key: 'total', label: 'Refunded', type: 'money' }
    ], history, { emptyText: 'No earlier returns.' });
  },

  /* ============================================== RETURN HISTORY ======= */
  async renderHistory(panel) {
    const fromInput = el('input', { type: 'date', value: todayStr(-30) });
    const toInput = el('input', { type: 'date', value: todayStr() });
    const searchBox = el('input', { type: 'search',
      placeholder: 'Return no / invoice no / customer…' });
    const typeSel = el('select', {}, [
      el('option', { value: '', text: 'Full and partial' }),
      el('option', { value: 'full', text: 'Full returns only' }),
      el('option', { value: 'partial', text: 'Partial returns only' })
    ]);
    const resultBox = el('div');

    const load = async () => {
      showLoader();
      try {
        const res = await Api.get('/data/returns/list', {
          from: fromInput.value, to: toInput.value,
          q: searchBox.value.trim(), return_type: typeSel.value, limit: 500
        });
        resultBox.innerHTML = '';
        resultBox.appendChild(statStrip([
          { label: 'Return Invoices', value: String(res.totals.count) },
          { label: 'Total Refunded', value: money(res.totals.total) },
          { label: 'Average Refund', value: money(res.totals.count
            ? res.totals.total / res.totals.count : 0) }
        ]));
        resultBox.appendChild(el('div', { class: 'card' }, [
          el('div', { class: 'card-body tight' }, dataTable([
            { key: 'return_no', label: 'Return No',
              render: r => '<strong>' + esc(r.return_no) + '</strong>' },
            { key: 'invoice_no', label: 'Against Invoice' },
            { key: 'date', label: 'Date', type: 'date' },
            { key: 'customer_name', label: 'Customer' },
            { key: 'user_name', label: 'By' },
            { key: 'return_type', label: 'Type',
              render: r => '<span class="badge ' +
                (r.return_type === 'full' ? 'bad' : 'warn') + '">' +
                (r.return_type === 'full' ? 'Full' : 'Partial') + '</span>' },
            { key: 'item_count', label: 'Items', type: 'int' },
            { key: 'total_qty', label: 'Qty', type: 'num' },
            { key: 'reason', label: 'Reason' },
            { key: 'total', label: 'Refunded', type: 'money' }
          ], res.returns, {
            emptyText: 'No returns in this period.',
            emptyIcon: '↩️',
            onRowClick: row => Returns.showDetail(row.id),
            actions: row => [
              smallBtn('View', '', () => Returns.showDetail(row.id)),
              can('returns.delete')
                ? smallBtn('🗑', 'btn-danger', () => Returns.remove(row), 'Delete return')
                : null
            ].filter(Boolean),
            totals: { total: res.totals.total }
          }))
        ]));
      } catch (err) {
        resultBox.innerHTML = '';
        resultBox.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };

    [fromInput, toInput, typeSel].forEach(n => n.addEventListener('change', load));
    searchBox.addEventListener('input', debounce(load, 350));

    const toolbar = el('div', { class: 'toolbar' }, [
      el('div', { class: 'search' }, searchBox),
      el('div', { class: 'row' }, [
        el('span', { class: 'muted', text: 'From' }), fromInput,
        el('span', { class: 'muted', text: 'To' }), toInput
      ]),
      typeSel,
      el('button', { class: 'btn', text: 'Today', onclick: () => {
        fromInput.value = todayStr(); toInput.value = todayStr(); load();
      } })
    ]);

    panel.appendChild(toolbar);
    panel.appendChild(resultBox);
    await load();
  },

  async showDetail(id) {
    showLoader();
    let res;
    try { res = await Api.get('/data/returns/detail', { id: id }); }
    catch (err) { hideLoader(); toast(err.message, 'error'); return; }
    hideLoader();
    Returns.showReturn(res['return']);
  },

  async remove(row) {
    const ok = await confirmDialog({
      title: 'Delete this return?',
      message: 'Return ' + row.return_no + ' will be deleted, the refunded amount '
             + 'will go back onto invoice ' + row.invoice_no + ', and the returned '
             + 'stock will be taken back out.',
      warning: 'Only do this if the return was entered by mistake.',
      danger: true, confirmLabel: 'Yes, delete it'
    });
    if (!ok) return;
    try {
      const res = await Api.post('/data/returns/delete', { id: row.id });
      toast(res.message, 'success');
      App.reload();
    } catch (err) { toast(err.message, 'error'); }
  },

  /* ================================================== RECEIPT ========== */
  receiptHtml(ret) {
    const s = ret.settings || State.settings;
    const line = '<hr>';
    let items = '';
    (ret.items || []).forEach((it, i) => {
      items +=
        '<tr><td colspan="3">' + (i + 1) + '. ' + esc(it.product_name) + '</td></tr>' +
        '<tr><td>' + num(it.qty) + ' x ' + money(it.price, false) + '</td>' +
        '<td></td><td class="p-right">' + money(it.total, false) + '</td></tr>';
    });

    return '' +
      '<div class="print-receipt">' +
      '<div class="p-center">' +
      '<div class="p-shop">' + esc(s.shop_name) + '</div>' +
      '<div class="p-sub">' + esc(s.shop_address) + '</div>' +
      (s.shop_phone ? '<div class="p-sub">Ph: ' + esc(s.shop_phone) + '</div>' : '') +
      '<div class="p-sub" style="margin-top:4px"><b>RETURN INVOICE</b></div>' +
      '</div>' + line +
      '<table>' +
      '<tr><td>Return No</td><td class="p-right"><b>' + esc(ret.return_no) +
      '</b></td></tr>' +
      '<tr><td>Against Invoice</td><td class="p-right">' + esc(ret.invoice_no) +
      '</td></tr>' +
      '<tr><td>Date</td><td class="p-right">' + dateTimeFmt(ret.created_at || ret.date) +
      '</td></tr>' +
      '<tr><td>Type</td><td class="p-right">' +
      (ret.return_type === 'full' ? 'Full Return' : 'Partial Return') + '</td></tr>' +
      '<tr><td>Handled by</td><td class="p-right">' + esc(ret.user_name || '-') +
      '</td></tr>' +
      '<tr><td>Customer</td><td class="p-right">' + esc(ret.customer_name || '-') +
      '</td></tr>' +
      '<tr><td>Reason</td><td class="p-right">' + esc(ret.reason || '-') +
      '</td></tr>' +
      (ret.note ? '<tr><td>Note</td><td class="p-right">' + esc(ret.note) +
       '</td></tr>' : '') +
      '</table>' + line +
      '<table><thead><tr><th colspan="2">Returned Item</th>' +
      '<th class="p-right">Amount</th></tr></thead><tbody>' + items +
      '</tbody></table>' + line +
      '<table>' +
      '<tr><td>Items Value</td><td class="p-right">' + money(ret.subtotal, false) +
      '</td></tr>' +
      (ret.discount ? '<tr><td>Less: Bill Discount</td><td class="p-right">-' +
        money(ret.discount, false) + '</td></tr>' : '') +
      (ret.tax ? '<tr><td>Tax</td><td class="p-right">' + money(ret.tax, false) +
        '</td></tr>' : '') +
      '<tr class="p-total"><td>REFUND</td><td class="p-right">' +
      money(ret.total, false) + '</td></tr>' +
      '<tr><td>Refunded by</td><td class="p-right">' +
      esc(PAYMENT_LABELS[ret.refund_method] || ret.refund_method) + '</td></tr>' +
      '</table>' + line +
      '<div class="p-center p-foot">' +
      'Please keep this slip as proof of your return.<br>' +
      esc(s.shop_name) + '</div></div>';
  },

  showReturn(ret) {
    if (!ret) return;
    openModal({
      title: 'Return ' + ret.return_no,
      subtitle: 'Against invoice ' + ret.invoice_no + ' • ' + money(ret.total) +
                ' refunded',
      size: 'narrow',
      body: el('div', {}, [
        el('div', { class: 'receipt', html: Returns.receiptHtml(ret)
          .replace(/print-receipt/g, 'receipt-inner') })
      ]),
      footer: [
        { label: 'Print', class: 'btn-primary',
          onClick: () => printHtml(Returns.receiptHtml(ret)) },
        { label: 'Close' }
      ]
    });
  }
};
