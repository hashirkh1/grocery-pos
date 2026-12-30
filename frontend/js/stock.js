/* ==========================================================================
   stock.js - Stock section (all stock, edit, adjust, categories)
   ========================================================================== */
'use strict';

const Stock = {
  filters: { q: '', category_id: '', status: 'all', sort: 'name' },
  data: { products: [], summary: {} },
  categories: [],

  async render(view) {
    const toolbar = el('div', { class: 'toolbar' });
    const strip = el('div');
    const tableBox = el('div');

    const searchBox = el('input', { type: 'search',
      placeholder: 'Search by product name or barcode…', value: Stock.filters.q });
    const catSel = el('select');
    const statusSel = el('select', {}, [
      el('option', { value: 'all', text: 'All stock' }),
      el('option', { value: 'low', text: 'Low stock' }),
      el('option', { value: 'out', text: 'Out of stock' }),
      el('option', { value: 'ok', text: 'Stock level OK' }),
      el('option', { value: 'inactive', text: 'Inactive products' })
    ]);
    const sortSel = el('select', {}, [
      el('option', { value: 'name', text: 'Name (A-Z)' }),
      el('option', { value: 'stock_asc', text: 'Stock: low to high' }),
      el('option', { value: 'stock_desc', text: 'Stock: high to low' }),
      el('option', { value: 'value', text: 'Stock value' }),
      el('option', { value: 'price_desc', text: 'Price: high to low' }),
      el('option', { value: 'newest', text: 'Newest first' })
    ]);

    const load = async () => {
      Stock.filters.q = searchBox.value.trim();
      Stock.filters.category_id = catSel.value;
      Stock.filters.status = statusSel.value;
      Stock.filters.sort = sortSel.value;
      showLoader();
      try {
        Stock.data = await Api.get('/data/stock/list', Stock.filters);
        Stock.paint(strip, tableBox);
      } catch (err) {
        tableBox.innerHTML = '';
        tableBox.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };
    Stock.reload = load;

    searchBox.addEventListener('input', debounce(load, 300));
    [catSel, statusSel, sortSel].forEach(n => n.addEventListener('change', load));

    toolbar.appendChild(el('div', { class: 'search' }, searchBox));
    toolbar.appendChild(catSel);
    toolbar.appendChild(statusSel);
    toolbar.appendChild(sortSel);
    toolbar.appendChild(el('div', { class: 'grow' }));
    if (can('stock.edit')) {
      toolbar.appendChild(el('button', { class: 'btn', text: '🏷 Categories',
        onclick: () => Stock.manageCategories() }));
      toolbar.appendChild(el('button', { class: 'btn btn-primary', text: '+ New Product',
        onclick: () => Stock.editProduct(null) }));
    }
    toolbar.appendChild(el('button', { class: 'btn', text: '⬇ CSV',
      title: 'Export to Excel / CSV', onclick: () => Stock.exportCsv() }));
    toolbar.appendChild(el('button', { class: 'btn', text: '🖨 Print',
      onclick: () => Stock.printStock() }));

    view.appendChild(toolbar);
    view.appendChild(strip);
    view.appendChild(tableBox);

    try {
      const res = await Api.get('/data/categories');
      Stock.categories = res.categories;
      catSel.innerHTML = '';
      catSel.appendChild(el('option', { value: '', text: 'All categories' }));
      Stock.categories.forEach(c => catSel.appendChild(
        el('option', { value: c.id, text: c.name + ' (' + c.product_count + ')' })));
    } catch (err) { /* ignore */ }

    await load();
  },

  paint(strip, tableBox) {
    const s = Stock.data.summary;
    strip.innerHTML = '';
    strip.appendChild(statStrip([
      { label: 'Products', value: String(s.products || 0) },
      { label: 'Total Units', value: num(s.units) },
      { label: 'Stock Value (Cost)', value: money(s.cost_value) },
      { label: 'Stock Value (Retail)', value: money(s.sale_value) },
      { label: 'Expected Profit', value: money(s.potential_profit),
        color: 'var(--good)' },
      { label: 'Low Stock', value: String(s.low_stock || 0), color: 'var(--warn)' },
      { label: 'Out of Stock', value: String(s.out_of_stock || 0), color: 'var(--bad)' }
    ]));

    tableBox.innerHTML = '';
    tableBox.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-body tight' }, dataTable([
        { key: 'name', label: 'Product',
          render: r => '<strong>' + esc(r.name) + '</strong>' +
            (r.barcode ? '<br><small class="muted mono">' + esc(r.barcode) +
              '</small>' : '') },
        { key: 'category', label: 'Category',
          render: r => r.category ? '<span class="badge">' + esc(r.category) +
            '</span>' : '<span class="muted">—</span>' },
        { key: 'stock_qty', label: 'Stock', type: 'num',
          render: r => {
            const cls = r.stock_qty <= 0 ? 'bad'
              : r.stock_qty <= r.low_stock_alert ? 'warn' : 'good';
            return '<span class="badge ' + cls + '">' + num(r.stock_qty) + ' ' +
              esc(r.unit) + '</span>';
          } },
        { key: 'cost_price', label: 'Cost', type: 'money' },
        { key: 'sale_price', label: 'Sale Price', type: 'money' },
        { key: 'margin', label: 'Margin', type: 'money',
          render: r => {
            const pctv = r.cost_price ? (r.margin / r.cost_price * 100) : 0;
            return '<span style="color:' + (r.margin >= 0 ? 'var(--good)' : 'var(--bad)') +
              ';font-weight:600">' + money(r.margin) + '</span>' +
              '<br><small class="muted">' + pctv.toFixed(1) + '%</small>';
          } },
        { key: 'stock_cost', label: 'Stock Value', type: 'money' },
        { key: 'expiry_date', label: 'Expiry',
          render: r => r.expiry_date
            ? (r.expiry_date <= todayStr()
              ? '<span class="badge bad">' + dateFmt(r.expiry_date) + '</span>'
              : dateFmt(r.expiry_date))
            : '<span class="muted">—</span>' }
      ], Stock.data.products, {
        emptyText: 'No products found. Add one with "New Product" or "Add New Stock".',
        emptyIcon: '📦',
        onRowClick: row => Stock.showDetail(row.id),
        actions: row => [
          smallBtn('👁', '', () => Stock.showDetail(row.id), 'View history'),
          can('stock.adjust')
            ? smallBtn('± Qty', '', () => Stock.adjust(row), 'Adjust stock')
            : null,
          can('stock.edit')
            ? smallBtn('✎', 'btn-primary', () => Stock.editProduct(row), 'Edit')
            : null,
          can('stock.delete') && row.active
            ? smallBtn('🗑', 'btn-danger', () => Stock.remove(row), 'Delete')
            : null,
          can('stock.edit') && !row.active
            ? smallBtn('Restore', 'btn-success', async () => {
                await Api.post('/data/stock/restore', { id: row.id });
                toast('The product is active again.', 'success');
                Stock.reload();
              })
            : null
        ]
      }))
    ]));
  },

  /* ---------------------------------------------------- Add / Edit ----- */
  editProduct(product) {
    const p = product || {};
    const f = {};
    const field = (key, label, attrs, hint) => {
      f[key] = el('input', Object.assign({ type: 'text',
        value: p[key] !== undefined && p[key] !== null ? p[key] : '' }, attrs || {}));
      return el('label', { class: 'field' }, [
        el('span', {}, [label, hint ? el('span', { class: 'hint', text: ' — ' + hint }) : null]),
        f[key]
      ]);
    };

    const catSel = el('select');
    catSel.appendChild(el('option', { value: '', text: '— Select a category —' }));
    Stock.categories.forEach(c => catSel.appendChild(
      el('option', { value: c.id, text: c.name, selected: c.id === p.category_id })));

    const unitSel = el('select');
    ['pcs', 'kg', 'gram', 'ltr', 'ml', 'dozen', 'packet', 'bag', 'box', 'bottle']
      .forEach(u => unitSel.appendChild(
        el('option', { value: u, text: u, selected: (p.unit || 'pcs') === u })));

    const activeCheck = el('input', { type: 'checkbox' });
    activeCheck.checked = p.id ? !!p.active : true;

    const body = el('div', {}, [
      field('name', 'Product Name *', { placeholder: 'e.g. Sugar 1kg' }),
      el('div', { class: 'grid-2' }, [
        field('barcode', 'Barcode', { placeholder: 'Scan or type' }),
        el('label', { class: 'field' }, [el('span', { text: 'Category' }), catSel])
      ]),
      el('div', { class: 'grid-3' }, [
        el('label', { class: 'field' }, [el('span', { text: 'Unit' }), unitSel]),
        field('cost_price', 'Cost Price *',
          { type: 'number', step: '0.01', min: '0', value: p.cost_price || '' },
          'what you pay'),
        field('sale_price', 'Sale Price *',
          { type: 'number', step: '0.01', min: '0', value: p.sale_price || '' },
          'what you charge')
      ]),
      el('div', { class: 'grid-3' }, [
        p.id ? el('label', { class: 'field' }, [
          el('span', {}, ['Current Stock',
            el('span', { class: 'hint', text: ' — change it with "± Qty"' })]),
          el('input', { type: 'text', value: num(p.stock_qty) + ' ' + (p.unit || ''),
            disabled: 'disabled' })
        ]) : field('stock_qty', 'Opening Stock',
          { type: 'number', step: '0.01', min: '0', value: '0' }),
        field('low_stock_alert', 'Low Stock Alert',
          { type: 'number', step: '1', min: '0',
            value: p.low_stock_alert !== undefined ? p.low_stock_alert
              : (State.settings.low_stock_alert || 10) }),
        field('expiry_date', 'Expiry Date', { type: 'date' })
      ]),
      el('label', { class: 'check' }, [activeCheck,
        el('span', { text: 'Product is active (shown on the POS screen)' })])
    ]);

    openModal({
      title: p.id ? 'Edit Product' : 'New Product',
      subtitle: p.id ? p.name : 'This only creates the product — stock comes in through "Add New Stock"',
      size: 'wide',
      body,
      footer: [
        { label: 'Cancel' },
        { label: p.id ? 'Save Changes' : 'Save Product', class: 'btn-primary',
          onClick: async close => {
            const payload = {
              id: p.id || 0,
              name: f.name.value.trim(),
              barcode: f.barcode.value.trim(),
              category_id: catSel.value || 0,
              unit: unitSel.value,
              cost_price: f.cost_price.value || 0,
              sale_price: f.sale_price.value || 0,
              low_stock_alert: f.low_stock_alert.value || 0,
              expiry_date: f.expiry_date.value || '',
              active: activeCheck.checked
            };
            if (!p.id) payload.stock_qty = f.stock_qty.value || 0;
            if (!payload.name) { toast('Enter the product name.', 'error'); return; }
            try {
              const res = await Api.post('/data/stock/save', payload);
              toast(res.message, 'success');
              close();
              Stock.reload();
            } catch (err) { toast(err.message, 'error'); }
          } }
      ]
    });
  },

  /* ---------------------------------------------------- Adjust --------- */
  adjust(product) {
    const modeSel = el('select', {}, [
      el('option', { value: 'add', text: 'Increase stock (+)' }),
      el('option', { value: 'subtract', text: 'Decrease stock (−)' }),
      el('option', { value: 'set', text: 'Set an exact quantity' })
    ]);
    const qtyInput = el('input', { type: 'number', step: '0.01', min: '0', value: '1' });
    const reasonSel = el('select', {}, [
      'Stock count correction', 'Damaged goods', 'Expired',
      'Theft / Missing', 'Supplier return', 'Used in the shop', 'Other reason'
    ].map(r => el('option', { value: r, text: r })));
    const preview = el('div', { class: 'alert alert-info' });

    const update = () => {
      const v = Number(qtyInput.value) || 0;
      const cur = Number(product.stock_qty);
      const next = modeSel.value === 'set' ? v
        : modeSel.value === 'add' ? cur + v : cur - v;
      preview.textContent = 'Stock: ' + num(cur) + ' → ' + num(next) + ' ' + product.unit;
      preview.className = 'alert ' + (next < 0 ? 'alert-error' : 'alert-info');
    };
    [modeSel, qtyInput].forEach(n => n.addEventListener('input', update));
    modeSel.addEventListener('change', update);

    openModal({
      title: 'Stock Adjust',
      subtitle: product.name + ' — now ' + num(product.stock_qty) + ' ' + product.unit,
      body: el('div', {}, [
        el('label', { class: 'field' }, [el('span', { text: 'What do you want to do?' }), modeSel]),
        el('label', { class: 'field' }, [el('span', { text: 'Quantity' }), qtyInput]),
        el('label', { class: 'field' }, [el('span', { text: 'Reason' }), reasonSel]),
        preview
      ]),
      footer: [
        { label: 'Cancel' },
        { label: 'Adjust Stock', class: 'btn-primary',
          onClick: async close => {
            try {
              const res = await Api.post('/data/stock/adjust', {
                id: product.id, mode: modeSel.value,
                qty: qtyInput.value, reason: reasonSel.value
              });
              toast(res.message, 'success');
              close();
              Stock.reload();
            } catch (err) { toast(err.message, 'error'); }
          } }
      ]
    });
    update();
  },

  async remove(product) {
    const ok = await confirmDialog({
      title: 'Delete this product?',
      message: '"' + product.name + '" will be removed from the stock list.',
      warning: 'If the product has sales history it will be marked inactive ' +
        'instead of deleted, so that old reports stay correct.',
      danger: true, confirmLabel: 'Yes, delete'
    });
    if (!ok) return;
    try {
      const res = await Api.post('/data/stock/delete', { id: product.id });
      toast(res.message, 'success', 5000);
      Stock.reload();
    } catch (err) { toast(err.message, 'error'); }
  },

  /* ---------------------------------------------------- Detail --------- */
  async showDetail(id) {
    showLoader();
    let res;
    try { res = await Api.get('/data/stock/detail', { id: id }); }
    catch (err) { hideLoader(); toast(err.message, 'error'); return; }
    hideLoader();
    const p = res.product;

    const body = el('div', {}, [
      statStrip([
        { label: 'Stock', value: num(p.stock_qty) + ' ' + p.unit },
        { label: 'Cost', value: money(p.cost_price) },
        { label: 'Sale Price', value: money(p.sale_price) },
        { label: 'Stock Value', value: money(p.stock_qty * p.cost_price) },
        { label: 'Sold in 30 Days', value: num(p.sales_30d.qty) + ' ' + p.unit },
        { label: 'Amount in 30 Days', value: money(p.sales_30d.amount) }
      ]),
      el('h4', { text: 'Stock History', style: 'margin:16px 0 10px' }),
      dataTable([
        { key: 'date', label: 'Date', type: 'datetime' },
        { key: 'type', label: 'Type',
          render: r => '<span class="badge ' +
            ({ sale: 'bad', purchase: 'good', adjustment: 'warn',
               opening: 'info', return: 'good' }[r.type] || '') + '">' +
            esc(r.type) + '</span>' },
        { key: 'change_qty', label: 'Change', type: 'num',
          render: r => '<span style="color:' +
            (r.change_qty >= 0 ? 'var(--good)' : 'var(--bad)') + ';font-weight:650">' +
            (r.change_qty >= 0 ? '+' : '') + num(r.change_qty) + '</span>' },
        { key: 'balance', label: 'Balance', type: 'num' },
        { key: 'ref', label: 'Reference' },
        { key: 'user_name', label: 'User' },
        { key: 'note', label: 'Note' }
      ], p.movements, { emptyText: 'No stock movement yet.' })
    ]);

    openModal({
      title: p.name,
      subtitle: (p.category || 'Uncategorised') + (p.barcode ? ' • ' + p.barcode : ''),
      size: 'xwide',
      body,
      footer: [
        can('stock.edit') ? { label: 'Edit', class: 'btn-primary',
          onClick: close => { close(); Stock.editProduct(p); } } : null,
        { label: 'Close' }
      ]
    });
  },

  /* ---------------------------------------------------- Categories ----- */
  async manageCategories() {
    const listBox = el('div');
    const nameInput = el('input', { type: 'text', placeholder: 'New category name' });

    const refresh = async () => {
      const res = await Api.get('/data/categories');
      Stock.categories = res.categories;
      listBox.innerHTML = '';
      listBox.appendChild(dataTable([
        { key: 'name', label: 'Category' },
        { key: 'product_count', label: 'Products', type: 'int' }
      ], res.categories, {
        emptyText: 'No categories yet.',
        actions: row => [
          smallBtn('✎', '', async () => {
            const nm = await promptDialog({ title: 'Category rename',
              label: 'New name', value: row.name });
            if (!nm) return;
            try {
              await Api.post('/data/categories/save', { id: row.id, name: nm });
              toast('The category was updated.', 'success');
              refresh();
            } catch (err) { toast(err.message, 'error'); }
          }),
          can('stock.delete') ? smallBtn('🗑', 'btn-danger', async () => {
            try {
              const r = await Api.post('/data/categories/delete', { id: row.id });
              toast(r.message, 'success');
              refresh();
            } catch (err) { toast(err.message, 'error'); }
          }) : null
        ]
      }));
    };

    const body = el('div', {}, [
      el('div', { class: 'row', style: 'margin-bottom:16px' }, [
        nameInput,
        el('button', { class: 'btn btn-primary', text: '+ Add', onclick: async () => {
          const nm = nameInput.value.trim();
          if (!nm) return;
          try {
            await Api.post('/data/categories/save', { name: nm });
            nameInput.value = '';
            toast('The category was added.', 'success');
            refresh();
          } catch (err) { toast(err.message, 'error'); }
        } })
      ]),
      listBox
    ]);

    openModal({ title: 'Categories', subtitle: 'Organise your products',
      size: 'wide', body,
      footer: [{ label: 'Close', onClick: close => { close(); Stock.reload(); } }] });
    await refresh();
  },

  /* ---------------------------------------------------- Export --------- */
  exportCsv() {
    const cols = [
      { key: 'barcode', label: 'Barcode' },
      { key: 'name', label: 'Product' },
      { key: 'category', label: 'Category' },
      { key: 'unit', label: 'Unit' },
      { key: 'stock_qty', label: 'Stock' },
      { key: 'cost_price', label: 'Cost Price' },
      { key: 'sale_price', label: 'Sale Price' },
      { key: 'stock_cost', label: 'Stock Value' },
      { key: 'low_stock_alert', label: 'Low Alert' },
      { key: 'expiry_date', label: 'Expiry' }
    ];
    downloadCsv('stock-' + todayStr() + '.csv', cols, Stock.data.products);
  },

  printStock() {
    const s = State.settings;
    let rows = '';
    Stock.data.products.forEach((p, i) => {
      rows += '<tr><td>' + (i + 1) + '</td><td>' + esc(p.name) + '</td><td>' +
        esc(p.category || '-') + '</td><td class="num">' + num(p.stock_qty) + ' ' +
        esc(p.unit) + '</td><td class="num">' + money(p.cost_price, false) +
        '</td><td class="num">' + money(p.sale_price, false) + '</td><td class="num">' +
        money(p.stock_cost, false) + '</td></tr>';
    });
    const sm = Stock.data.summary;
    printHtml(
      '<div class="print-report">' +
      '<div class="p-head"><h1>' + esc(s.shop_name) + '</h1>' +
      '<div>' + esc(s.shop_address) + ' | ' + esc(s.shop_phone) + '</div>' +
      '<h2 style="border:0;margin:6px 0 0">Stock Report</h2></div>' +
      '<div class="p-meta"><span>Date: ' + dateTimeFmt(new Date().toISOString()) +
      '</span><span>Products: ' + Stock.data.products.length + '</span></div>' +
      '<div class="p-cards">' +
      '<div class="p-card">Total Units<b>' + num(sm.units) + '</b></div>' +
      '<div class="p-card">Stock Value (Cost)<b>' + money(sm.cost_value, false) +
      '</b></div><div class="p-card">Stock Value (Sale)<b>' +
      money(sm.sale_value, false) + '</b></div>' +
      '<div class="p-card">Low Stock<b>' + (sm.low_stock || 0) + '</b></div>' +
      '<div class="p-card">Out of Stock<b>' + (sm.out_of_stock || 0) + '</b></div>' +
      '</div>' +
      '<table><thead><tr><th>#</th><th>Product</th><th>Category</th>' +
      '<th class="num">Stock</th><th class="num">Cost</th><th class="num">Sale</th>' +
      '<th class="num">Value</th></tr></thead><tbody>' + rows + '</tbody></table>' +
      '<div class="p-sign"><div>Prepared By</div><div>Checked By</div>' +
      '<div>Authorised Signature</div></div>' +
      '<div class="p-foot">' + esc(s.shop_name) + ' — Stock Report — ' +
      esc(s.shop_website || '') + '</div></div>'
    );
  }
};
