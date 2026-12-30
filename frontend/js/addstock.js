/* ==========================================================================
   addstock.js - "Add New Stock" section (Purchase entry)
   ========================================================================== */
'use strict';

const AddStock = {
  rows: [],
  suppliers: [],
  categories: [],
  products: [],
  tab: 'new',

  async render(view) {
    const tabs = el('div', { class: 'tabs' });
    const body = el('div');

    const mkTab = (key, label) => el('button', {
      class: 'tab' + (AddStock.tab === key ? ' active' : ''),
      text: label,
      onclick: () => { AddStock.tab = key; view.innerHTML = ''; AddStock.render(view); }
    });

    tabs.appendChild(mkTab('new', '➕ Add New Stock'));
    if (can('purchase.view')) tabs.appendChild(mkTab('history', '📋 Purchase History'));
    if (can('purchase.view')) tabs.appendChild(mkTab('suppliers', '🚚 Suppliers'));

    view.appendChild(tabs);
    view.appendChild(body);

    await AddStock.loadRefs();
    if (AddStock.tab === 'new') AddStock.renderEntry(body);
    else if (AddStock.tab === 'history') AddStock.renderHistory(body);
    else AddStock.renderSuppliers(body);
  },

  async loadRefs() {
    try {
      const [sup, cat, prod] = await Promise.all([
        can('purchase.view') ? Api.get('/data/suppliers') : Promise.resolve({ suppliers: [] }),
        Api.get('/data/categories'),
        Api.get('/data/pos/products', { limit: 500 })
      ]);
      AddStock.suppliers = sup.suppliers;
      AddStock.categories = cat.categories;
      AddStock.products = prod.products;
    } catch (err) { /* keep going even without permission */ }
  },

  /* ============================================== ENTRY FORM =========== */
  renderEntry(host) {
    if (!can('purchase.add')) {
      host.appendChild(el('div', { class: 'alert alert-warn',
        text: 'You do not have permission to add new stock.' }));
      return;
    }

    AddStock.rows = [];

    const supplierInput = el('input', { type: 'text', list: 'supplier-list',
      placeholder: 'Supplier name' });
    const dataList = el('datalist', { id: 'supplier-list' },
      AddStock.suppliers.map(s => el('option', { value: s.name })));
    const invoiceInput = el('input', { type: 'text',
      placeholder: 'Leave empty to generate it automatically' });
    const dateInput = el('input', { type: 'date', value: todayStr() });
    const noteInput = el('input', { type: 'text', placeholder: 'Note (optional)' });

    const tbody = el('tbody');
    const discountInput = el('input', { type: 'number', step: '0.01', min: '0',
      value: '0', style: 'width:120px;text-align:right' });
    const paidInput = el('input', { type: 'number', step: '0.01', min: '0',
      value: '0', style: 'width:120px;text-align:right' });
    const totalsBox = el('div', { class: 'card-body',
      style: 'background:var(--surface-2);border-radius:0 0 var(--r-lg) var(--r-lg)' });

    const recalc = () => {
      let subtotal = 0;
      AddStock.rows.forEach(r => { r.total = round2(r.qty * r.cost_price); subtotal += r.total; });
      subtotal = round2(subtotal);
      const discount = Math.min(Number(discountInput.value) || 0, subtotal);
      const total = round2(subtotal - discount);
      const paid = Number(paidInput.value) || 0;

      totalsBox.innerHTML = '';
      totalsBox.appendChild(el('div', { class: 'row-between' }, [
        el('div', { class: 'muted',
          text: AddStock.rows.length + ' items • ' +
            num(AddStock.rows.reduce((s, r) => s + Number(r.qty || 0), 0)) + ' units' }),
        el('div', { style: 'min-width:280px' }, [
          el('div', { class: 'total-line' }, [
            el('span', { text: 'Subtotal' }), el('span', { text: money(subtotal) })]),
          el('div', { class: 'total-line' }, [
            el('span', { text: 'Discount' }), discountInput]),
          el('div', { class: 'total-line grand' }, [
            el('span', { text: 'NET TOTAL' }), el('span', { text: money(total) })]),
          el('div', { class: 'total-line' }, [
            el('span', { text: 'Paid' }), paidInput]),
          el('div', { class: 'total-line',
            style: 'color:var(--warn);font-weight:650' }, [
            el('span', { text: 'Balance Payable' }),
            el('span', { text: money(Math.max(0, total - paid)) })])
        ])
      ]));
    };
    discountInput.addEventListener('input', recalc);
    paidInput.addEventListener('input', recalc);

    const paintRows = () => {
      tbody.innerHTML = '';
      if (!AddStock.rows.length) {
        tbody.appendChild(el('tr', {}, el('td', {
          colspan: '9', class: 'center muted',
          style: 'padding:28px', text: 'No items yet. Use "+ Add Item" below.'
        })));
      }
      AddStock.rows.forEach((row, i) => {
        const nameWrap = el('td', { class: 'rel' });
        const nameInput = el('input', { type: 'text', value: row.name,
          placeholder: 'Product name or barcode' });
        const sugg = el('div', { class: 'suggest hidden' });

        // Keep the dropdown right under the input (it is position:fixed)
        const placeSuggest = () => {
          const r = nameInput.getBoundingClientRect();
          sugg.style.left = r.left + 'px';
          sugg.style.top = (r.bottom + 3) + 'px';
          sugg.style.width = Math.max(r.width, 260) + 'px';
        };

        nameInput.addEventListener('input', () => {
          row.name = nameInput.value;
          row.product_id = 0;
          const term = nameInput.value.trim().toLowerCase();
          if (term.length < 2) { sugg.classList.add('hidden'); return; }
          const matches = AddStock.products.filter(p =>
            p.name.toLowerCase().indexOf(term) !== -1 ||
            (p.barcode || '').indexOf(term) !== -1).slice(0, 8);
          sugg.innerHTML = '';
          if (!matches.length) { sugg.classList.add('hidden'); return; }
          matches.forEach(p => sugg.appendChild(el('div', {
            onmousedown: e => {
              e.preventDefault();
              row.product_id = p.id;
              row.name = p.name;
              row.barcode = p.barcode;
              row.unit = p.unit;
              row.cost_price = p.cost_price;
              row.sale_price = p.sale_price;
              sugg.classList.add('hidden');
              paintRows();
              recalc();
            }
          }, [
            el('span', { text: p.name }),
            el('span', { class: 'muted',
              text: num(p.stock_qty) + ' ' + p.unit + ' • ' + money(p.sale_price) })
          ])));
          placeSuggest();
          sugg.classList.remove('hidden');
        });
        window.addEventListener('scroll', () => {
          if (!sugg.classList.contains('hidden')) placeSuggest();
        }, true);
        nameInput.addEventListener('blur', () =>
          setTimeout(() => sugg.classList.add('hidden'), 160));
        nameWrap.appendChild(nameInput);
        nameWrap.appendChild(sugg);

        const mkNum = (key, width) => {
          const inp = el('input', { type: 'number', step: '0.01', min: '0',
            value: row[key] || '', style: 'width:' + (width || 90) + 'px;text-align:right' });
          inp.addEventListener('input', () => {
            row[key] = Number(inp.value) || 0;
            recalc();
            totalCell.textContent = money(round2(row.qty * row.cost_price));
            if (key === 'cost_price' && row.margin_auto !== false) { /* keep */ }
          });
          return inp;
        };

        const unitSel = el('select', { style: 'width:92px' },
          ['pcs', 'kg', 'gram', 'ltr', 'ml', 'dozen', 'packet', 'bag', 'box', 'bottle']
            .map(u => el('option', { value: u, text: u, selected: row.unit === u })));
        unitSel.addEventListener('change', () => { row.unit = unitSel.value; });

        const catSel = el('select', { style: 'width:130px' },
          [el('option', { value: '', text: '—' })].concat(
            AddStock.categories.map(c => el('option', {
              value: c.id, text: c.name, selected: String(row.category_id) === String(c.id)
            }))));
        catSel.addEventListener('change', () => { row.category_id = catSel.value; });

        const expiry = el('input', { type: 'date', value: row.expiry_date || '',
          style: 'width:140px' });
        expiry.addEventListener('change', () => { row.expiry_date = expiry.value; });

        const totalCell = el('td', { class: 'num',
          style: 'font-weight:650;white-space:nowrap',
          text: money(round2(row.qty * row.cost_price)) });

        tbody.appendChild(el('tr', {}, [
          el('td', { class: 'muted', text: String(i + 1), style: 'width:28px' }),
          nameWrap,
          el('td', {}, catSel),
          el('td', {}, unitSel),
          el('td', {}, mkNum('qty', 80)),
          el('td', {}, mkNum('cost_price', 100)),
          el('td', {}, mkNum('sale_price', 100)),
          el('td', {}, expiry),
          totalCell,
          el('td', {}, el('button', {
            class: 'del', text: '✕', title: 'Remove',
            onclick: () => { AddStock.rows.splice(i, 1); paintRows(); recalc(); }
          }))
        ]));
      });
      recalc();
    };

    const addRow = () => {
      AddStock.rows.push({
        product_id: 0, name: '', barcode: '', category_id: '', unit: 'pcs',
        qty: 1, cost_price: 0, sale_price: 0, expiry_date: '', batch_no: '',
        update_price: true
      });
      paintRows();
      setTimeout(() => {
        const inputs = $$('tbody tr td input[type=text]', host);
        if (inputs.length) inputs[inputs.length - 1].focus();
      }, 40);
    };

    const save = async () => {
      const valid = AddStock.rows.filter(r => (r.name || '').trim() && r.qty > 0);
      if (!valid.length) {
        toast('Add at least one item with a name and a quantity.', 'warn');
        return;
      }
      showLoader();
      try {
        const res = await Api.post('/data/purchase/create', {
          supplier_name: supplierInput.value.trim(),
          invoice_no: invoiceInput.value.trim(),
          date: dateInput.value,
          note: noteInput.value.trim(),
          discount: discountInput.value || 0,
          paid: paidInput.value || 0,
          items: valid
        });
        toast(res.message, 'success', 5000);
        AddStock.rows = [];
        invoiceInput.value = '';
        discountInput.value = '0';
        paidInput.value = '0';
        noteInput.value = '';
        await AddStock.loadRefs();
        addRow();
        AddStock.viewPurchase(res.purchase_id);
      } catch (err) {
        toast(err.message, 'error', 6000);
      } finally { hideLoader(); }
    };

    host.appendChild(el('div', { class: 'card', style: 'margin-bottom:16px' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Purchase / New Stock' }),
          el('p', { class: 'muted',
            text: 'Anything entered here goes straight into your inventory.' })
        ])
      ]),
      el('div', { class: 'card-body' }, [
        dataList,
        el('div', { class: 'grid-4' }, [
          el('label', { class: 'field' }, [
            el('span', { text: 'Supplier' }), supplierInput]),
          el('label', { class: 'field' }, [
            el('span', { text: 'Purchase Invoice No.' }), invoiceInput]),
          el('label', { class: 'field' }, [
            el('span', { text: 'Date' }), dateInput]),
          el('label', { class: 'field' }, [
            el('span', { text: 'Note' }), noteInput])
        ])
      ])
    ]));

    const table = el('table', { class: 'item-rows' }, [
      el('thead', {}, el('tr', {}, [
        el('th', { text: '#' }),
        el('th', { text: 'Product (new or existing)' }),
        el('th', { text: 'Category' }),
        el('th', { text: 'Unit' }),
        el('th', { text: 'Qty' }),
        el('th', { text: 'Cost Price' }),
        el('th', { text: 'Sale Price' }),
        el('th', { text: 'Expiry' }),
        el('th', { class: 'right', text: 'Total' }),
        el('th', { text: '' })
      ])),
      tbody
    ]);

    host.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Items' }),
          el('p', { class: 'muted',
            text: 'Typing an existing product shows suggestions; a new name creates a new product.' })
        ]),
        el('button', { class: 'btn btn-primary btn-sm', text: '+ Add Item',
          onclick: addRow })
      ]),
      el('div', { class: 'card-body tight table-wrap' }, table),
      totalsBox,
      el('div', { class: 'card-foot row-between' }, [
        el('button', { class: 'btn', text: 'Clear All', onclick: () => {
          AddStock.rows = []; paintRows();
        } }),
        el('button', { class: 'btn btn-success btn-lg',
          text: '✓ Save Stock', onclick: save })
      ])
    ]));

    addRow();
  },

  /* ============================================== HISTORY ============== */
  async renderHistory(host) {
    const fromInput = el('input', { type: 'date', value: todayStr(-30) });
    const toInput = el('input', { type: 'date', value: todayStr() });
    const searchBox = el('input', { type: 'search',
      placeholder: 'Search by invoice or supplier…' });
    const box = el('div');

    const load = async () => {
      showLoader();
      try {
        const res = await Api.get('/data/purchase/list', {
          from: fromInput.value, to: toInput.value, q: searchBox.value.trim()
        });
        box.innerHTML = '';
        box.appendChild(statStrip([
          { label: 'Purchases', value: String(res.totals.count) },
          { label: 'Total Amount', value: money(res.totals.total) },
          { label: 'Paid', value: money(res.totals.paid) },
          { label: 'Balance', value: money(res.totals.balance), color: 'var(--warn)' }
        ]));
        box.appendChild(el('div', { class: 'card' }, [
          el('div', { class: 'card-body tight' }, dataTable([
            { key: 'invoice_no', label: 'Invoice',
              render: r => '<strong>' + esc(r.invoice_no) + '</strong>' },
            { key: 'date', label: 'Date', type: 'date' },
            { key: 'supplier', label: 'Supplier' },
            { key: 'item_count', label: 'Items', type: 'int' },
            { key: 'total', label: 'Amount', type: 'money' },
            { key: 'paid', label: 'Paid', type: 'money' },
            { key: 'balance', label: 'Balance', type: 'money',
              render: r => {
                const b = round2(r.total - r.paid);
                return '<span style="color:' + (b > 0 ? 'var(--warn)' : 'var(--good)') +
                  ';font-weight:600">' + money(b) + '</span>';
              } },
            { key: 'user_name', label: 'Added By' }
          ], res.purchases, {
            emptyText: 'No purchases in this period.',
            emptyIcon: '🚚',
            onRowClick: row => AddStock.viewPurchase(row.id),
            actions: row => [
              smallBtn('View', '', () => AddStock.viewPurchase(row.id)),
              can('purchase.delete') ? smallBtn('🗑', 'btn-danger', async () => {
                const ok = await confirmDialog({
                  title: 'Delete this purchase?',
                  message: 'Purchase invoice ' + row.invoice_no + ' will be deleted.',
                  warning: 'The stock this purchase brought in will be taken back ' +
                    'out. If the goods have already been sold it cannot be deleted.',
                  danger: true
                });
                if (!ok) return;
                try {
                  const r = await Api.post('/data/purchase/delete', { id: row.id });
                  toast(r.message, 'success', 5000);
                  load();
                } catch (err) { toast(err.message, 'error', 6000); }
              }) : null
            ]
          }))
        ]));
      } catch (err) {
        box.innerHTML = '';
        box.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };

    [fromInput, toInput].forEach(n => n.addEventListener('change', load));
    searchBox.addEventListener('input', debounce(load, 320));

    host.appendChild(el('div', { class: 'toolbar' }, [
      el('div', { class: 'search' }, searchBox),
      el('div', { class: 'row' }, [
        el('span', { class: 'muted', text: 'From' }), fromInput,
        el('span', { class: 'muted', text: 'To' }), toInput
      ])
    ]));
    host.appendChild(box);
    await load();
  },

  async viewPurchase(id) {
    showLoader();
    let res;
    try { res = await Api.get('/data/purchase/detail', { id: id }); }
    catch (err) { hideLoader(); toast(err.message, 'error'); return; }
    hideLoader();
    const p = res.purchase;

    const body = el('div', {}, [
      statStrip([
        { label: 'Supplier', value: p.supplier },
        { label: 'Date', value: dateFmt(p.date) },
        { label: 'Total', value: money(p.total) },
        { label: 'Paid', value: money(p.paid) },
        { label: 'Balance', value: money(p.total - p.paid), color: 'var(--warn)' }
      ]),
      el('div', { style: 'margin-top:14px' }, dataTable([
        { key: 'product_name', label: 'Product' },
        { key: 'qty', label: 'Qty', type: 'num' },
        { key: 'cost_price', label: 'Cost', type: 'money' },
        { key: 'sale_price', label: 'Sale Price', type: 'money' },
        { key: 'expiry_date', label: 'Expiry', type: 'date' },
        { key: 'total', label: 'Total', type: 'money' }
      ], p.items, { totals: { total: p.subtotal } })),
      p.note ? el('p', { class: 'muted', style: 'margin-top:12px',
        text: 'Note: ' + p.note }) : null
    ]);

    openModal({
      title: 'Purchase ' + p.invoice_no,
      subtitle: p.supplier + ' • ' + dateFmt(p.date) + ' • ' + p.user_name,
      size: 'wide',
      body,
      footer: [
        { label: '🖨 Print', class: 'btn-primary',
          onClick: () => AddStock.printPurchase(p) },
        { label: 'Close' }
      ]
    });
  },

  printPurchase(p) {
    const s = p.settings || State.settings;
    let rows = '';
    p.items.forEach((it, i) => {
      rows += '<tr><td>' + (i + 1) + '</td><td>' + esc(it.product_name) +
        '</td><td class="num">' + num(it.qty) + '</td><td class="num">' +
        money(it.cost_price, false) + '</td><td class="num">' +
        money(it.sale_price, false) + '</td><td>' +
        (it.expiry_date ? dateFmt(it.expiry_date) : '-') + '</td><td class="num">' +
        money(it.total, false) + '</td></tr>';
    });
    printHtml(
      '<div class="print-report">' +
      '<div class="p-head"><h1>' + esc(s.shop_name) + '</h1>' +
      '<div>' + esc(s.shop_address) + ' | ' + esc(s.shop_phone) + '</div>' +
      '<h2 style="border:0;margin:6px 0 0">Purchase Invoice</h2></div>' +
      '<div class="p-meta"><span><b>Invoice:</b> ' + esc(p.invoice_no) +
      '</span><span><b>Supplier:</b> ' + esc(p.supplier) + '</span>' +
      '<span><b>Date:</b> ' + dateFmt(p.date) + '</span></div>' +
      '<table><thead><tr><th>#</th><th>Product</th><th class="num">Qty</th>' +
      '<th class="num">Cost</th><th class="num">Sale Price</th><th>Expiry</th>' +
      '<th class="num">Total</th></tr></thead><tbody>' + rows + '</tbody>' +
      '<tfoot><tr><td colspan="6" class="num">Subtotal</td><td class="num">' +
      money(p.subtotal, false) + '</td></tr>' +
      '<tr><td colspan="6" class="num">Discount</td><td class="num">' +
      money(p.discount, false) + '</td></tr>' +
      '<tr><td colspan="6" class="num">NET TOTAL</td><td class="num">' +
      money(p.total, false) + '</td></tr>' +
      '<tr><td colspan="6" class="num">Paid</td><td class="num">' +
      money(p.paid, false) + '</td></tr>' +
      '<tr><td colspan="6" class="num">Balance</td><td class="num">' +
      money(p.total - p.paid, false) + '</td></tr></tfoot></table>' +
      '<div class="p-sign"><div>Received By</div><div>Store Keeper</div>' +
      '<div>Authorised Signature</div></div>' +
      '<div class="p-foot">' + esc(s.shop_name) + ' — Purchase Invoice</div></div>'
    );
  },

  /* ============================================== SUPPLIERS ============ */
  async renderSuppliers(host) {
    const box = el('div');
    const load = async () => {
      showLoader();
      try {
        const res = await Api.get('/data/suppliers');
        AddStock.suppliers = res.suppliers;
        box.innerHTML = '';
        box.appendChild(el('div', { class: 'card' }, [
          el('div', { class: 'card-body tight' }, dataTable([
            { key: 'name', label: 'Supplier',
              render: r => '<strong>' + esc(r.name) + '</strong>' },
            { key: 'phone', label: 'Phone' },
            { key: 'address', label: 'Address' },
            { key: 'purchases', label: 'Purchases', type: 'int' },
            { key: 'total_amount', label: 'Total Amount', type: 'money' },
            { key: 'balance', label: 'Balance Payable', type: 'money' }
          ], res.suppliers, {
            emptyText: 'No suppliers yet.',
            emptyIcon: '🚚',
            actions: row => [
              can('purchase.add') ? smallBtn('✎', 'btn-primary',
                () => AddStock.editSupplier(row, load)) : null,
              can('purchase.delete') ? smallBtn('🗑', 'btn-danger', async () => {
                try {
                  const r = await Api.post('/data/suppliers/delete', { id: row.id });
                  toast(r.message, 'success'); load();
                } catch (err) { toast(err.message, 'error'); }
              }) : null
            ]
          }))
        ]));
      } catch (err) {
        box.innerHTML = '';
        box.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };

    host.appendChild(el('div', { class: 'toolbar' }, [
      el('div', { class: 'grow' }),
      can('purchase.add') ? el('button', { class: 'btn btn-primary',
        text: '+ New Supplier',
        onclick: () => AddStock.editSupplier(null, load) }) : null
    ]));
    host.appendChild(box);
    await load();
  },

  editSupplier(supplier, done) {
    const s = supplier || {};
    const name = el('input', { type: 'text', value: s.name || '' });
    const phone = el('input', { type: 'tel', value: s.phone || '' });
    const address = el('textarea', { text: s.address || '' });

    openModal({
      title: s.id ? 'Edit Supplier' : 'New Supplier',
      body: el('div', {}, [
        el('label', { class: 'field' }, [el('span', { text: 'Name *' }), name]),
        el('label', { class: 'field' }, [el('span', { text: 'Phone' }), phone]),
        el('label', { class: 'field' }, [el('span', { text: 'Address' }), address])
      ]),
      footer: [
        { label: 'Cancel' },
        { label: 'Save', class: 'btn-primary', onClick: async close => {
          if (!name.value.trim()) { toast('Enter the supplier name.', 'error'); return; }
          try {
            const r = await Api.post('/data/suppliers/save', {
              id: s.id || 0, name: name.value.trim(),
              phone: phone.value.trim(), address: address.value.trim()
            });
            toast(r.message, 'success');
            close();
            if (done) done();
          } catch (err) { toast(err.message, 'error'); }
        } }
      ]
    });
  }
};
