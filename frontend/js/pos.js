/* ==========================================================================
   pos.js - POS Sale screen, invoices and receipt printing
   ========================================================================== */
'use strict';

const SALE_STATUS = {
  completed:      { label: 'Completed',      cls: 'good' },
  partial_return: { label: 'Part Returned',  cls: 'warn' },
  returned:       { label: 'Returned',       cls: 'bad' },
  cancelled:      { label: 'Cancelled',      cls: 'bad' }
};

const POS = {
  cart: [],
  products: [],
  categories: [],
  activeCategory: 0,
  paymentMethod: 'cash',
  billDiscount: 0,
  taxPercent: 0,
  paid: 0,
  searchTerm: '',
  widows: [],
  widowId: 0,

  /* ================================================== POS SCREEN ======== */
  async render(view) {
    view.classList.add('no-pad');
    POS.taxPercent = State.settings.enable_tax === '1'
      ? Number(State.settings.default_tax_rate || 0) : 0;

    const root = el('div', { class: 'pos' });

    /* ---------- LEFT: search + categories + product grid ---------- */
    const searchInput = el('input', {
      type: 'search', id: 'pos-search',
      placeholder: 'Type a product name or scan a barcode…',
      autocomplete: 'off'
    });
    searchInput.addEventListener('input', debounce(e => {
      POS.searchTerm = e.target.value.trim();
      POS.loadProducts();
    }, 230));
    searchInput.addEventListener('keydown', async e => {
      if (e.key !== 'Enter') return;
      e.preventDefault();
      const code = e.target.value.trim();
      if (!code) return;
      try {
        const res = await Api.get('/data/pos/scan', { barcode: code });
        POS.addToCart(res.product);
        e.target.value = '';
        POS.searchTerm = '';
        POS.loadProducts();
      } catch (err) {
        if (POS.products.length === 1) {
          POS.addToCart(POS.products[0]);
          e.target.value = '';
          POS.searchTerm = '';
          POS.loadProducts();
        } else {
          toast(err.message, 'error');
        }
      }
    });

    const left = el('div', { class: 'pos-left' }, [
      el('div', { class: 'pos-search-bar' }, [
        el('div', { class: 'search' }, searchInput),
        el('button', {
          class: 'btn', text: '⟳', title: 'Refresh (F5)',
          onclick: () => POS.loadProducts()
        }),
        el('button', {
          class: 'btn mobile-only', id: 'cart-toggle', html: '🛒 <b>0</b>',
          title: 'The bill',
          onclick: () => POS.toggleCart()
        })
      ]),
      el('div', { class: 'pos-cats', id: 'pos-cats' }),
      el('div', { class: 'pos-products', id: 'pos-products' })
    ]);

    /* ---------- RIGHT: cart ---------- */
    const right = el('div', { class: 'pos-right' }, [
      el('div', { class: 'cart-head' }, [
        el('button', {
          class: 'cart-close mobile-only', text: '✕',
          title: 'Back to the products',
          onclick: () => POS.toggleCart(false)
        }),
        el('h3', { text: 'Current Bill' }),
        el('div', { class: 'row' }, [
          can('pos.hold') ? el('button', {
            class: 'btn btn-xs', text: 'Hold', title: 'Hold this bill (F7)',
            onclick: () => POS.holdBill()
          }) : null,
          can('pos.hold') ? el('button', {
            class: 'btn btn-xs', text: 'Held', title: 'Held bills (F8)',
            onclick: () => POS.showHeld()
          }) : null,
          el('button', {
            class: 'btn btn-xs btn-danger', text: 'Clear',
            onclick: () => POS.clearCart(true)
          })
        ])
      ]),
      el('div', { class: 'cart-customer' }, [
        el('input', { type: 'text', id: 'cust-name', placeholder: 'Customer name',
          value: 'Walk-in Customer' }),
        el('input', { type: 'tel', id: 'cust-phone', placeholder: 'Phone (optional)' })
      ]),
      el('div', { class: 'cart-items', id: 'cart-items' }),
      can('widows.view')
        ? el('div', { class: 'cart-widow', id: 'cart-widow' })
        : null,
      el('div', { class: 'cart-totals', id: 'cart-totals' }),
      el('div', { class: 'cart-actions' }, [
        el('button', {
          class: 'btn btn-success pay-now', id: 'pay-now-btn',
          html: 'PAY &amp; PRINT  <span class="desktop-only-inline"'
                + ' style="opacity:.75;font-size:12px">(F9)</span>',
          onclick: () => POS.openPayment()
        })
      ]),
      el('div', { class: 'kbd-hints desktop-only' }, [
        el('span', { html: '<span class="kbd">F4</span> Search' }),
        el('span', { html: '<span class="kbd">F7</span> Hold' }),
        el('span', { html: '<span class="kbd">F9</span> Pay' }),
        el('span', { html: '<span class="kbd">Esc</span> Clear' })
      ])
    ]);

    root.appendChild(left);
    root.appendChild(right);
    view.appendChild(root);

    await POS.loadCategories();
    await POS.loadProducts();
    await POS.loadWidows();
    POS.renderWidowPicker();
    POS.renderCart();
    setTimeout(() => searchInput.focus(), 120);
  },

  /* ================================================== WIDOW ============ */
  async loadWidows() {
    if (!can('widows.view')) return;
    try {
      const res = await Api.get('/data/pos/widows');
      POS.widows = res.widows || [];
    } catch (err) { POS.widows = []; }
  },

  /** The widow picker inside the billing area (built once). */
  renderWidowPicker() {
    const box = $('#cart-widow');
    if (!box) return;
    box.innerHTML = '';

    const select = el('select', { id: 'cart-widow-select' }, [
      el('option', { value: '', text: '\u2014 Normal customer (no widow) \u2014' })
    ].concat(POS.widows.map(w => el('option', {
      value: w.id,
      text: w.widow_name + '  \u2022  ' + money(w.month_remaining, false) + ' left'
    }))));
    select.value = POS.widowId ? String(POS.widowId) : '';
    select.addEventListener('change', e => {
      POS.widowId = Number(e.target.value) || 0;
      const w = POS.selectedWidow();
      const nameInput = $('#cust-name');
      if (nameInput) {
        if (w) nameInput.value = w.widow_name;
        else if (nameInput.value !== 'Walk-in Customer') {
          nameInput.value = 'Walk-in Customer';
        }
      }
      POS.renderWidowInfo();
      POS.renderTotals();
    });

    box.appendChild(el('label', { class: 'field' }, [
      el('span', {}, [
        'Widow List',
        el('span', { class: 'hint', text: ' \u2014 charge this bill to a widow' })
      ]),
      select
    ]));
    box.appendChild(el('div', { id: 'cart-widow-info' }));
    POS.renderWidowInfo();
  },

  /** The allowance summary under the picker (redrawn as the cart changes). */
  renderWidowInfo() {
    const host = $('#cart-widow-info');
    if (!host) return;
    host.innerHTML = '';

    const w = POS.selectedWidow();
    if (!w) return;

    const pct = Math.min(100, w.month_percent);

    host.appendChild(el('div', { class: 'widow-chip' }, [
      el('div', { class: 'wc-row' }, [
        el('span', { text: 'Allotted for ' + w.month_label }),
        el('span', { class: 'wc-strong', text: money(w.monthly_amount) })
      ]),
      el('div', { class: 'wc-row' }, [
        el('span', { text: 'Already taken this month' }),
        el('span', { text: money(w.month_used) +
          (w.month_invoices ? '  (' + w.month_invoices + ' bill'
            + (w.month_invoices > 1 ? 's' : '') + ')' : '') })
      ]),
      el('div', { class: 'wc-bar' },
        el('i', { style: 'width:' + pct + '%;background:' +
          (pct >= 100 ? 'var(--bad)' : pct >= 80 ? 'var(--warn)' : 'var(--accent)') })),
      el('div', { class: 'wc-row wc-left' }, [
        el('span', { text: 'Remaining before this bill' }),
        el('span', { class: 'wc-strong', text: money(w.month_remaining) })
      ])
    ]));
  },

  selectedWidow() {
    if (!POS.widowId) return null;
    return POS.widows.filter(w => w.id === POS.widowId)[0] || null;
  },

  /** How much this bill takes the chosen widow past her allowance, or 0. */
  widowOverBy() {
    const w = POS.selectedWidow();
    if (!w) return 0;
    const over = POS.totals().total - Number(w.month_remaining || 0);
    return over > 0.004 ? over : 0;
  },

  async loadCategories() {
    try {
      const res = await Api.get('/data/categories');
      POS.categories = res.categories;
    } catch (err) { POS.categories = []; }

    const box = $('#pos-cats');
    if (!box) return;
    box.innerHTML = '';
    const makeChip = (id, label) => el('button', {
      class: 'cat-chip' + (POS.activeCategory === id ? ' active' : ''),
      text: label,
      onclick: () => {
        POS.activeCategory = id;
        POS.loadCategories();
        POS.loadProducts();
      }
    });
    box.appendChild(makeChip(0, 'All Items'));
    POS.categories.forEach(c => {
      if (c.product_count > 0) box.appendChild(makeChip(c.id, c.name));
    });
  },

  async loadProducts() {
    const box = $('#pos-products');
    if (!box) return;
    try {
      const res = await Api.get('/data/pos/products', {
        q: POS.searchTerm, category_id: POS.activeCategory || '', limit: 200
      });
      POS.products = res.products;
    } catch (err) {
      box.innerHTML = '<div class="table-empty">' + esc(err.message) + '</div>';
      return;
    }

    box.innerHTML = '';
    if (!POS.products.length) {
      box.appendChild(el('div', {
        class: 'empty-state', style: 'grid-column:1/-1'
      }, [
        el('div', { class: 'big', text: '🔍' }),
        el('h3', { text: 'No product found' }),
        el('p', { text: POS.searchTerm
          ? 'Nothing matched "' + POS.searchTerm + '".'
          : 'Add some products first from "Add New Stock".' }),
        can('purchase.add') ? el('button', {
          class: 'btn btn-primary', text: 'Add New Stock',
          onclick: () => App.go('addstock')
        }) : null
      ]));
      return;
    }

    POS.products.forEach(p => {
      const out = p.stock_qty <= 0;
      const low = !out && p.stock_qty <= (p.low_stock_alert || 0);
      box.appendChild(el('div', {
        class: 'prod-card' + (out ? ' out' : ''),
        title: p.barcode ? 'Barcode: ' + p.barcode : p.name,
        onclick: () => out ? toast(p.name + ' is out of stock.', 'warn')
                           : POS.addToCart(p)
      }, [
        el('div', { class: 'prod-name', text: p.name }),
        el('div', { class: 'prod-cat', text: p.category || '—' }),
        el('div', { class: 'prod-foot' }, [
          el('div', { class: 'prod-price', text: money(p.sale_price) }),
          el('div', {
            class: 'prod-stock' + (out ? ' out' : low ? ' low' : ''),
            text: out ? 'OUT' : num(p.stock_qty) + ' ' + p.unit
          })
        ])
      ]));
    });
  },

  /* ================================================== CART ============== */
  addToCart(product) {
    const existing = POS.cart.find(i => i.product_id === product.id);
    const inCart = existing ? existing.qty : 0;
    if (inCart + 1 > product.stock_qty) {
      toast(product.name + ': sirf ' + num(product.stock_qty) + ' ' +
        (product.unit || '') + ' in stock.', 'warn');
      return;
    }
    if (existing) {
      existing.qty = round2(existing.qty + 1);
    } else {
      POS.cart.push({
        product_id: product.id,
        name: product.name,
        unit: product.unit || 'pcs',
        price: Number(product.sale_price),
        cost: Number(product.cost_price || 0),
        qty: 1,
        discount: 0,
        stock: Number(product.stock_qty)
      });
    }
    POS.renderCart();
    const items = $('#cart-items');
    if (items) items.scrollTop = items.scrollHeight;
  },

  setQty(index, qty) {
    const item = POS.cart[index];
    if (!item) return;
    qty = Number(qty);
    if (isNaN(qty) || qty <= 0) { POS.removeItem(index); return; }
    if (qty > item.stock) {
      toast(item.name + ': only ' + num(item.stock) + ' ' + item.unit + ' in stock.',
        'warn');
      qty = item.stock;
    }
    item.qty = round2(qty);
    POS.renderCart();
  },

  setPrice(index, price) {
    const item = POS.cart[index];
    if (!item) return;
    price = Number(price);
    if (isNaN(price) || price < 0) return;
    item.price = price;
    POS.renderCart();
  },

  removeItem(index) {
    POS.cart.splice(index, 1);
    POS.renderCart();
  },

  clearCart(ask) {
    if (ask && POS.cart.length) {
      confirmDialog({
        title: 'Clear the cart?',
        message: 'Every item will be removed from the current bill.',
        danger: true, confirmLabel: 'Yes, clear'
      }).then(ok => { if (ok) POS.doClear(); });
      return;
    }
    POS.doClear();
  },

  /**
   * Show or hide the bill.
   *
   * On a wide screen the bill is always beside the products and this does
   * nothing visible. On a phone there is only room for one at a time, so the
   * bill slides over the products and this is how the cashier moves between
   * them. Pass `false` to close it, or nothing to swap.
   */
  toggleCart(show) {
    const panel = $('.pos-right');
    if (!panel) return;
    const open = show === undefined ? !panel.classList.contains('open') : !!show;
    panel.classList.toggle('open', open);
  },

  /** Keep the number on the cart button in step with the bill. */
  updateCartCount() {
    const btn = $('#cart-toggle b');
    if (!btn) return;
    const items = POS.cart.length;
    btn.textContent = String(items);
    btn.parentElement.classList.toggle('has-items', items > 0);
  },

  /** Put the cursor back in the barcode box, ready for the next scan. */
  focusSearch() {
    setTimeout(() => {
      const search = $('#pos-search');
      if (search) search.focus();   // only on screen while POS is open
    }, 60);
  },

  doClear() {
    POS.cart = [];
    POS.billDiscount = 0;
    POS.paid = 0;
    POS.widowId = 0;
    const n = $('#cust-name'), p = $('#cust-phone');
    if (n) n.value = 'Walk-in Customer';
    if (p) p.value = '';
    const sel = $('#cart-widow-select');
    if (sel) sel.value = '';
    POS.renderWidowInfo();
    POS.renderCart();
    POS.focusSearch();
  },

  totals() {
    const subtotal = round2(POS.cart.reduce(
      (s, i) => s + (i.price * i.qty - i.discount), 0));
    const discount = Math.min(POS.billDiscount, subtotal);
    const taxable = round2(subtotal - discount);
    const tax = round2(taxable * POS.taxPercent / 100);
    const total = round2(taxable + tax);
    const items = POS.cart.reduce((s, i) => s + i.qty, 0);
    return { subtotal, discount, tax, total, items };
  },

  renderCart() {
    POS.updateCartCount();
    const box = $('#cart-items');
    if (!box) return;
    box.innerHTML = '';

    if (!POS.cart.length) {
      box.appendChild(el('div', { class: 'cart-empty' }, [
        el('div', { class: 'big', text: '🛒' }),
        el('div', { text: 'The cart is empty' }),
        el('div', { class: 'muted', style: 'margin-top:6px',
          text: 'Click a product or scan a barcode to begin.' })
      ]));
    }

    POS.cart.forEach((item, i) => {
      const qtyInput = el('input', { type: 'number', value: num(item.qty), step: '0.01',
        min: '0' });
      qtyInput.addEventListener('change', e => POS.setQty(i, e.target.value));

      const priceInput = el('input', {
        class: 'cart-price-input', type: 'number', value: item.price.toFixed(2),
        step: '0.01', min: '0', title: 'Change the rate'
      });
      priceInput.addEventListener('change', e => POS.setPrice(i, e.target.value));
      if (!can('pos.discount')) priceInput.disabled = true;

      box.appendChild(el('div', { class: 'cart-row' }, [
        el('div', {}, [
          el('div', { class: 'cart-row-name', text: item.name }),
          el('div', { class: 'cart-row-sub',
            text: num(item.qty) + ' ' + item.unit + ' × ' + money(item.price, false) })
        ]),
        el('div', { class: 'cart-row-total',
          text: money(item.price * item.qty - item.discount) }),
        el('div', { class: 'cart-row-ctrl' }, [
          el('div', { class: 'qty-box' }, [
            el('button', { text: '−', onclick: () => POS.setQty(i, item.qty - 1) }),
            qtyInput,
            el('button', { text: '+', onclick: () => POS.setQty(i, item.qty + 1) })
          ]),
          priceInput,
          el('button', { class: 'cart-del', text: '🗑',
            title: 'Remove', onclick: () => POS.removeItem(i) })
        ])
      ]));
    });

    POS.renderTotals();
  },

  renderTotals() {
    const box = $('#cart-totals');
    if (!box) return;
    const t = POS.totals();
    box.innerHTML = '';

    box.appendChild(el('div', { class: 'total-line' }, [
      el('span', { text: 'Items (' + num(t.items) + ')' }),
      el('span', { text: money(t.subtotal) })
    ]));

    if (can('pos.discount')) {
      const discInput = el('input', { type: 'number', min: '0', step: '0.01',
        value: POS.billDiscount || '' , placeholder: '0.00' });
      discInput.addEventListener('input', e => {
        POS.billDiscount = Math.max(0, Number(e.target.value) || 0);
        POS.renderTotals();
      });
      box.appendChild(el('div', { class: 'total-line' }, [
        el('span', { text: 'Discount' }), discInput
      ]));
    }

    if (POS.taxPercent > 0) {
      box.appendChild(el('div', { class: 'total-line' }, [
        el('span', { text: 'Tax (' + POS.taxPercent + '%)' }),
        el('span', { text: money(t.tax) })
      ]));
    }

    box.appendChild(el('div', { class: 'total-line grand' }, [
      el('span', { text: 'TOTAL' }),
      el('span', { text: money(t.total) })
    ]));

    const w = POS.selectedWidow();
    if (w) {
      const left = round2(w.month_remaining - t.total);
      box.appendChild(el('div', {
        class: 'total-line widow-line' + (left < 0 ? ' over' : '')
      }, [
        el('span', { text: left < 0 ? w.widow_name + ' — over by'
                                    : w.widow_name + ' — left after this bill' }),
        el('span', { text: money(Math.abs(left)) })
      ]));
    }

    POS.renderWidowInfo();

    const payBtn = $('#pay-now-btn');
    if (payBtn) payBtn.disabled = !POS.cart.length;
  },

  /* ================================================== PAYMENT =========== */
  openPayment() {
    if (!POS.cart.length) { toast('The cart is empty.', 'warn'); return; }
    if (!can('pos.sell')) { toast('You do not have permission to complete a sale.', 'error'); return; }

    const t = POS.totals();
    POS.paymentMethod = 'cash';
    POS.paid = t.total;

    const paidInput = el('input', {
      type: 'number', step: '0.01', min: '0', value: t.total.toFixed(2),
      style: 'font-size:22px;font-weight:700;text-align:right;height:52px'
    });
    const changeLine = el('div', { class: 'total-line change' }, [
      el('span', { text: 'Change' }), el('span', { text: money(0) })
    ]);
    const quickRow = el('div', { class: 'row wrap', style: 'margin-top:9px' });

    const update = () => {
      POS.paid = Number(paidInput.value) || 0;
      const change = POS.paid - t.total;
      changeLine.lastChild.textContent = money(Math.max(0, change));
      changeLine.style.color = change < 0 ? 'var(--bad)' : 'var(--accent)';
      if (change < 0) {
        changeLine.firstChild.textContent = 'Short by';
        changeLine.lastChild.textContent = money(Math.abs(change));
      } else {
        changeLine.firstChild.textContent = 'Change';
      }
    };
    paidInput.addEventListener('input', update);

    [t.total, 500, 1000, 2000, 5000].forEach(v => {
      const label = v === t.total ? 'Exact' : money(v, false);
      quickRow.appendChild(el('button', {
        class: 'btn btn-sm', text: label,
        onclick: () => {
          paidInput.value = (v === t.total ? t.total : v).toFixed(2);
          update();
        }
      }));
    });

    const methodBox = el('div', { class: 'pay-methods' });
    Object.entries(PAYMENT_LABELS).forEach(([key, label]) => {
      methodBox.appendChild(el('button', {
        class: 'pay-btn' + (key === 'cash' ? ' active' : ''),
        text: label,
        onclick: e => {
          $$('.pay-btn', methodBox).forEach(b => b.classList.remove('active'));
          e.target.classList.add('active');
          POS.paymentMethod = key;
          if (key === 'credit') {
            paidInput.value = '0';
          } else {
            paidInput.value = t.total.toFixed(2);
          }
          update();
        }
      }));
    });

    const body = el('div', {}, [
      el('div', { class: 'card', style: 'background:var(--surface-2);margin-bottom:18px' }, [
        el('div', { class: 'card-body' }, [
          el('div', { class: 'total-line' }, [
            el('span', { text: 'Subtotal (' + num(t.items) + ' items)' }),
            el('span', { text: money(t.subtotal) })
          ]),
          t.discount ? el('div', { class: 'total-line' }, [
            el('span', { text: 'Discount' }),
            el('span', { text: '− ' + money(t.discount) })
          ]) : null,
          t.tax ? el('div', { class: 'total-line' }, [
            el('span', { text: 'Tax' }), el('span', { text: money(t.tax) })
          ]) : null,
          el('div', { class: 'total-line grand' }, [
            el('span', { text: 'PAYABLE' }), el('span', { text: money(t.total) })
          ])
        ])
      ]),
      el('div', { class: 'label', text: 'Payment Method' }),
      methodBox,
      el('label', { class: 'field', style: 'margin-top:16px' }, [
        el('span', { text: 'Received Amount' }), paidInput
      ]),
      quickRow,
      el('div', { style: 'margin-top:12px' }, changeLine),
      POS.widowOverBy() > 0
        ? el('div', { class: 'pay-warning' }, [
            el('b', { text: POS.selectedWidow().widow_name +
              ' is over her monthly allowance' }),
            el('div', { text: 'This bill is ' + money(POS.widowOverBy()) +
              ' more than she has left for ' +
              (POS.selectedWidow().month_label || 'this month') + '.' })
          ])
        : null
    ]);

    const modal = openModal({
      title: 'Payment', subtitle: 'Total payable: ' + money(t.total),
      body,
      footer: [
        { label: 'Cancel' },
        { label: 'Complete Sale (Enter)', class: 'btn-success',
          onClick: close => POS.submitSale(close) }
      ]
    });

    setTimeout(() => { paidInput.focus(); paidInput.select(); }, 80);
    modal.body.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); POS.submitSale(modal.close); }
    });
    update();
  },

  async submitSale(close) {
    if (POS.submitting) return;
    const over = POS.widowOverBy();
    if (over > 0) {
      const w = POS.selectedWidow();
      const ok = await confirmDialog({
        title: 'Over the monthly allowance',
        message: w.widow_name + ' has ' + money(w.month_remaining) +
          ' left for ' + (w.month_label || 'this month') + ', and this bill is '
          + money(POS.totals().total) + ' - ' + money(over) + ' over. ' +
          'The bill will still be recorded against her.',
        confirmLabel: 'Yes, give it anyway'
      });
      if (!ok) return;
    }
    POS.submitting = true;
    showLoader();
    try {
      const res = await Api.post('/data/pos/checkout', {
        items: POS.cart.map(i => ({
          product_id: i.product_id, qty: i.qty, price: i.price, discount: i.discount
        })),
        discount: POS.billDiscount,
        tax_percent: POS.taxPercent,
        paid: POS.paid,
        payment_method: POS.paymentMethod,
        customer_name: ($('#cust-name') || {}).value || 'Walk-in Customer',
        customer_phone: ($('#cust-phone') || {}).value || '',
        widow_id: POS.widowId || 0
      });
      if (close) close();
      const charged = res.widow || null;
      POS.doClear();
      POS.loadProducts();
      if (charged) {
        POS.widows = POS.widows.map(w => w.id === charged.id ? charged : w);
        POS.renderWidowPicker();
        toast(charged.widow_name + ' — taken this month ' + money(charged.month_used)
          + ' of ' + money(charged.monthly_amount) + ', '
          + money(charged.month_remaining) + ' left.', 'success', 6000);
      }
      toast('Sale complete! Invoice: ' + res.invoice_no, 'success');
      POS.printReceipt(res.invoice);
      const search = $('#pos-search');
      if (search) search.focus();
    } catch (err) {
      toast(err.message, 'error', 5000);
    } finally {
      POS.submitting = false;
      hideLoader();
    }
  },

  /* ================================================== HOLD ============== */
  /**
   * Put the current bill aside.
   * `silentLabel` holds it under that name without asking, which is what
   * happens when another held bill is opened while this one is still on screen.
   */
  async holdBill(silentLabel) {
    if (!POS.cart.length) {
      if (!silentLabel) toast('The cart is empty.', 'warn');
      return false;
    }
    let label = silentLabel;
    if (!label) {
      label = await promptDialog({
        title: 'Hold this bill', label: 'Give this bill a name',
        value: ($('#cust-name') || {}).value || 'Hold'
      });
      if (label === null) return false;
    }
    try {
      await Api.post('/data/pos/hold', {
        label: label || 'Hold',
        payload: {
          cart: POS.cart, discount: POS.billDiscount,
          customer_name: ($('#cust-name') || {}).value,
          customer_phone: ($('#cust-phone') || {}).value
        }
      });
      POS.doClear();
      if (!silentLabel) toast('The bill was put on hold.', 'success');
      return true;
    } catch (err) { toast(err.message, 'error'); return false; }
  },

  async showHeld() {
    let res;
    try { res = await Api.get('/data/pos/held'); }
    catch (err) { toast(err.message, 'error'); return; }

    if (!res.held.length) { toast('There are no held bills.', 'info'); return; }

    const body = el('div', { class: 'table-wrap' });
    const modal = openModal({ title: 'Held Bills', size: 'wide', body });
    body.appendChild(dataTable([
      { key: 'label', label: 'Label' },
      { key: 'created_at', label: 'Time', type: 'datetime' },
      { key: 'items', label: 'Items', type: 'int',
        render: r => String((r.payload.cart || []).length) },
      { key: 'amount', label: 'Amount', type: 'money',
        render: r => money((r.payload.cart || []).reduce(
          (s, i) => s + i.price * i.qty - (i.discount || 0), 0)) }
    ], res.held, {
      actions: row => [
        smallBtn('Resume', 'btn-primary', async () => {
          if (POS.cart.length) {
            const ok = await confirmDialog({
              title: 'There is already a bill on the counter',
              message: 'The bill you are on has ' + POS.cart.length +
                ' item(s). It will be put on hold first so that nothing is ' +
                'lost, and then "' + row.label + '" opens.',
              confirmLabel: 'Hold mine, open this'
            });
            if (!ok) return;
            const name = ($('#cust-name') || {}).value || '';
            const held = await POS.holdBill(
              name && name !== 'Walk-in Customer' ? name : 'Kept aside');
            if (!held) return;
          }
          POS.cart = row.payload.cart || [];
          POS.billDiscount = row.payload.discount || 0;
          const n = $('#cust-name'), p = $('#cust-phone');
          if (n) n.value = row.payload.customer_name || 'Walk-in Customer';
          if (p) p.value = row.payload.customer_phone || '';
          await Api.post('/data/pos/unhold', { id: row.id });
          POS.renderCart();
          modal.close();
          POS.focusSearch();
          toast('The bill was resumed.', 'success');
        }),
        smallBtn('🗑', 'btn-danger', async () => {
          const ok = await confirmDialog({
            title: 'Delete this held bill?',
            message: '"' + row.label + '" has ' +
              (row.payload.cart || []).length + ' item(s). Deleting it cannot ' +
              'be undone - the items are simply dropped, nothing is sold.',
            confirmLabel: 'Yes, delete it'
          });
          if (!ok) return;
          await Api.post('/data/pos/unhold', { id: row.id });
          modal.close();
          toast('The held bill was deleted.', 'success');
        }, 'Delete this held bill')
      ]
    }));
  },

  /* ================================================== RECEIPT ========== */
  receiptHtml(inv) {
    const s = inv.settings || State.settings;
    const line = '<hr>';
    let items = '';
    (inv.items || []).forEach((it, i) => {
      items +=
        '<tr><td colspan="3">' + (i + 1) + '. ' + esc(it.product_name) + '</td></tr>' +
        '<tr><td>' + num(it.qty) + ' x ' + money(it.price, false) + '</td>' +
        '<td class="p-right">' + (it.discount ? '-' + money(it.discount, false) : '') +
        '</td><td class="p-right">' + money(it.total, false) + '</td></tr>';
    });

    return '' +
      '<div class="print-receipt">' +
      '<div class="p-center">' +
      '<div class="p-shop">' + esc(s.shop_name) + '</div>' +
      '<div class="p-sub">' + esc(s.shop_address) + '</div>' +
      (s.shop_phone ? '<div class="p-sub">Ph: ' + esc(s.shop_phone) + '</div>' : '') +
      (s.shop_website ? '<div class="p-sub">' + esc(s.shop_website) + '</div>' : '') +
      (s.shop_ntn ? '<div class="p-sub">NTN: ' + esc(s.shop_ntn) + '</div>' : '') +
      '</div>' + line +
      '<table><tr><td>Invoice</td><td class="p-right"><b>' + esc(inv.invoice_no) +
      '</b></td></tr>' +
      '<tr><td>Date</td><td class="p-right">' + dateTimeFmt(inv.date) + '</td></tr>' +
      '<tr><td>Cashier</td><td class="p-right">' + esc(inv.cashier || '-') + '</td></tr>' +
      '<tr><td>Customer</td><td class="p-right">' + esc(inv.customer_name || '-') +
      '</td></tr>' +
      (inv.widow_name
        ? '<tr><td>Widow List</td><td class="p-right"><b>' + esc(inv.widow_name) +
          '</b></td></tr>' +
          (inv.widow_cnic ? '<tr><td>CNIC</td><td class="p-right">' +
            esc(inv.widow_cnic) + '</td></tr>' : '')
        : '') +
      '</table>' + line +
      '<table><thead><tr><th colspan="2">Item</th><th class="p-right">Amount</th></tr>' +
      '</thead><tbody>' + items + '</tbody></table>' + line +
      '<table>' +
      '<tr><td>Subtotal</td><td class="p-right">' + money(inv.subtotal, false) +
      '</td></tr>' +
      (inv.discount ? '<tr><td>Discount</td><td class="p-right">-' +
        money(inv.discount, false) + '</td></tr>' : '') +
      (inv.tax ? '<tr><td>Tax</td><td class="p-right">' + money(inv.tax, false) +
        '</td></tr>' : '') +
      '<tr class="p-total"><td>TOTAL</td><td class="p-right">' +
      money(inv.total, false) + '</td></tr>' +
      '<tr><td>Paid (' + esc(PAYMENT_LABELS[inv.payment_method] || inv.payment_method) +
      ')</td><td class="p-right">' + money(inv.paid, false) + '</td></tr>' +
      (inv.change_amount ? '<tr><td>Change</td><td class="p-right">' +
        money(inv.change_amount, false) + '</td></tr>' : '') +
      '</table>' + line +
      '<div class="p-center p-foot">' + esc(s.receipt_footer || '') + '<br>' +
      'Total Items: ' + (inv.items || []).length + ' &nbsp;|&nbsp; ' +
      'Software by ' + esc(s.shop_website || 'GroceryPOS') +
      '</div></div>';
  },

  printReceipt(inv) {
    printHtml(POS.receiptHtml(inv));
  },

  async showInvoice(id) {
    showLoader();
    let res;
    try { res = await Api.get('/data/pos/invoice', { id: id }); }
    catch (err) { hideLoader(); toast(err.message, 'error'); return; }
    hideLoader();
    const inv = res.invoice;

    const body = el('div', {}, [
      el('div', { class: 'receipt', html: POS.receiptHtml(inv)
        .replace(/print-receipt/g, 'receipt-inner') })
    ]);

    openModal({
      title: 'Invoice ' + inv.invoice_no,
      subtitle: dateTimeFmt(inv.date) + ' • ' + esc(inv.cashier),
      size: 'narrow',
      body,
      footer: [
        inv.status !== 'returned' && can('returns.create') ? {
          label: 'Return Invoice', class: 'btn-warn',
          onClick: close => {
            close();
            Returns.openInvoice(inv.invoice_no);
          }
        } : null,
        { label: 'Print', class: 'btn-primary',
          onClick: () => POS.printReceipt(inv) },
        { label: 'Close' }
      ]
    });
  },

  /* ================================================== SALES LIST ======= */
  async renderSales(view) {
    const filters = {
      from: todayStr(-30), to: todayStr(), q: '', payment_method: ''
    };

    const toolbar = el('div', { class: 'toolbar' });
    const resultBox = el('div');

    const fromInput = el('input', { type: 'date', value: filters.from });
    const toInput = el('input', { type: 'date', value: filters.to });
    const searchBox = el('input', { type: 'search',
      placeholder: 'Invoice no / customer…' });
    const methodSel = el('select', {}, [el('option', { value: '', text: 'Any payment method' })]
      .concat(Object.entries(PAYMENT_LABELS).map(([k, v]) =>
        el('option', { value: k, text: v }))));

    const load = async () => {
      filters.from = fromInput.value;
      filters.to = toInput.value;
      filters.q = searchBox.value.trim();
      filters.payment_method = methodSel.value;
      showLoader();
      try {
        const res = await Api.get('/data/sales/list', Object.assign({ limit: 500 }, filters));
        resultBox.innerHTML = '';
        resultBox.appendChild(statStrip([
          { label: 'Invoices', value: String(res.totals.count) },
          { label: 'Gross Sale', value: money(res.totals.total) },
          { label: 'Returns', value: money(res.totals.returned) },
          { label: 'Net Sale', value: money(res.totals.net) },
          { label: 'Discount', value: money(res.totals.discount) },
          { label: 'Average Bill', value: money(res.totals.count
            ? res.totals.net / res.totals.count : 0) }
        ]));
        resultBox.appendChild(el('div', { class: 'card' }, [
          el('div', { class: 'card-body tight' }, dataTable([
            { key: 'invoice_no', label: 'Invoice',
              render: r => '<strong>' + esc(r.invoice_no) + '</strong>' },
            { key: 'date', label: 'Date / Time', type: 'datetime' },
            { key: 'customer_name', label: 'Customer' },
            { key: 'widow_name', label: 'Widow List',
              render: r => r.widow_name
                ? '<span class="badge info">' + esc(r.widow_name) + '</span>'
                : '<span class="muted">-</span>' },
            { key: 'cashier', label: 'Cashier' },
            { key: 'item_count', label: 'Items', type: 'int' },
            { key: 'discount', label: 'Discount', type: 'money' },
            { key: 'total', label: 'Total', type: 'money' },
            { key: 'returned_total', label: 'Returned', type: 'money' },
            { key: 'net_total', label: 'Net', type: 'money' },
            { key: 'payment_method', label: 'Payment',
              render: r => '<span class="badge">' +
                esc(PAYMENT_LABELS[r.payment_method] || r.payment_method) + '</span>' },
            { key: 'status', label: 'Status',
              render: r => '<span class="badge ' + (SALE_STATUS[r.status] || {}).cls +
                '">' + esc((SALE_STATUS[r.status] || {}).label || r.status) +
                '</span>' }
          ], res.sales, {
            emptyText: 'No sales in this period.',
            emptyIcon: '🧾',
            onRowClick: row => POS.showInvoice(row.id),
            actions: row => [
              smallBtn('View', '', () => POS.showInvoice(row.id)),
              row.status !== 'returned' && can('returns.create')
                ? smallBtn('Return', 'btn-warn',
                    () => Returns.openInvoice(row.invoice_no), 'Return this invoice')
                : null,
              smallBtn('🖨', '', async () => {
                const r = await Api.get('/data/pos/invoice', { id: row.id });
                POS.printReceipt(r.invoice);
              }, 'Print')
            ].filter(Boolean)
          }))
        ]));
      } catch (err) {
        resultBox.innerHTML = '';
        resultBox.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      } finally { hideLoader(); }
    };

    [fromInput, toInput, methodSel].forEach(n => n.addEventListener('change', load));
    searchBox.addEventListener('input', debounce(load, 350));

    toolbar.appendChild(el('div', { class: 'search' }, searchBox));
    toolbar.appendChild(el('div', { class: 'row' }, [
      el('span', { class: 'muted', text: 'From' }), fromInput,
      el('span', { class: 'muted', text: 'To' }), toInput
    ]));
    toolbar.appendChild(methodSel);
    toolbar.appendChild(el('button', {
      class: 'btn', text: 'Today', onclick: () => {
        fromInput.value = todayStr(); toInput.value = todayStr(); load();
      }
    }));

    view.appendChild(toolbar);
    view.appendChild(resultBox);
    await load();
  }
};
