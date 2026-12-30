/* ==========================================================================
   settings.js - Shop settings, licence and backups
   ========================================================================== */
'use strict';

const Settings = {
  data: null,

  async render(view) {
    showLoader();
    try { Settings.data = await Api.get('/data/settings'); }
    catch (err) {
      hideLoader();
      view.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      return;
    }
    hideLoader();

    const s = Settings.data.settings;
    const editable = can('settings.manage');
    const f = {};

    const input = (key, attrs) => {
      f[key] = el('input', Object.assign({ type: 'text', value: s[key] || '' },
        attrs || {}));
      if (!editable) f[key].disabled = true;
      return f[key];
    };
    const field = (key, label, hint, attrs) => el('label', { class: 'field' }, [
      el('span', {}, [label, hint ? el('span', { class: 'hint', text: ' — ' + hint }) : null]),
      input(key, attrs)
    ]);

    /* ---------------- Shop info ---------------- */
    const shopCard = el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: '🏪 Shop Information' }),
          el('p', { class: 'muted',
            text: 'These details are printed at the top of every receipt and report.' })
        ])
      ]),
      el('div', { class: 'card-body' }, [
        field('shop_name', 'Shop Name *', 'the name of your shop'),
        el('div', { class: 'grid-2' }, [
          field('shop_phone', 'Contact Number', 'mobile or landline', { type: 'tel' }),
          field('shop_email', 'Email', 'optional', { type: 'email' })
        ]),
        field('shop_address', 'Shop Address', 'full address'),
        el('div', { class: 'grid-2' }, [
          field('shop_website', 'Website', 'e.g. www.myshop.com'),
          field('shop_ntn', 'NTN / Tax Number', 'optional')
        ])
      ])
    ]);

    /* ---------------- Billing ---------------- */
    const taxCheck = el('input', { type: 'checkbox' });
    taxCheck.checked = s.enable_tax === '1';
    if (!editable) taxCheck.disabled = true;
    const negCheck = el('input', { type: 'checkbox' });
    negCheck.checked = s.allow_negative_stock === '1';
    if (!editable) negCheck.disabled = true;

    const billingCard = el('div', { class: 'card' }, [
      el('div', { class: 'card-head' },
        el('div', {}, [
          el('h3', { text: '🧾 Billing & Inventory' }),
          el('p', { class: 'muted', text: 'Invoice numbering, tax and stock rules.' })
        ])),
      el('div', { class: 'card-body' }, [
        el('div', { class: 'grid-4' }, [
          el('label', { class: 'field' }, [
            el('span', {}, ['Currency',
              el('span', { class: 'hint', text: ' — fixed by the system' })]),
            el('input', { type: 'text', value: 'PKR (Pakistani Rupee)',
                          disabled: 'disabled' })
          ]),
          field('invoice_prefix', 'Sale Invoice Prefix', 'e.g. INV'),
          field('purchase_prefix', 'Purchase Prefix', 'e.g. PUR'),
          field('return_prefix', 'Return Invoice Prefix', 'e.g. RET')
        ]),
        el('div', { class: 'grid-2' }, [
          field('default_tax_rate', 'Default Tax Rate (%)', 'number only',
            { type: 'number', step: '0.01', min: '0' }),
          field('low_stock_alert', 'Low Stock Alert (default)', 'used for new products',
            { type: 'number', step: '1', min: '0' })
        ]),
        field('receipt_footer', 'Receipt Footer', 'message printed at the bottom'),
        el('label', { class: 'check' }, [taxCheck,
          el('span', { text: 'Apply tax on the POS screen (at the default rate)' })]),
        el('label', { class: 'check' }, [negCheck,
          el('span', { text: 'Allow a sale even when stock has run out ' +
            '(negative stock) — normally keep this OFF' })])
      ])
    ]);

    /* ---------------- License ---------------- */
    const lic = Settings.data.license;
    const licKeyInput = el('input', { type: 'text',
      placeholder: 'GPOS-XXXXXXXXXXXX-XXXXXXXXXXXX-…' });
    const licenseCard = el('div', { class: 'card' }, [
      el('div', { class: 'card-head' },
        el('div', {}, [
          el('h3', { text: '🔐 Software License' }),
          el('p', { class: 'muted',
            text: 'Your software supplier gives you this licence key.' })
        ])),
      el('div', { class: 'card-body' }, [
        el('div', {
          class: 'alert ' + (lic.licensed ? 'alert-success' : 'alert-warn'),
          html: '<b>' + (lic.licensed ? '✓ Licensed' : '⚠ ' + esc(lic.state)) +
            '</b> — ' + esc(lic.message) +
            (lic.customer ? '<br>Customer: <b>' + esc(lic.customer) + '</b>' : '') +
            (lic.expiry ? '<br>Expiry: <b>' + esc(lic.expiry) + '</b>'
              : lic.licensed ? '<br>Expiry: <b>Lifetime</b>' : '') +
            (lic.edition ? '<br>Edition: <b>' + esc(lic.edition) + '</b>' : '')
        }),
        editable ? el('label', { class: 'field' }, [
          el('span', { text: 'License Key' }), licKeyInput]) : null,
        editable ? el('div', { class: 'row' }, [
          el('button', { class: 'btn btn-primary', text: 'Activate',
            onclick: async () => {
              try {
                const r = await Api.post('/data/license/activate',
                  { key: licKeyInput.value });
                toast(r.message, 'success');
                App.reload();
              } catch (err) { toast(err.message, 'error'); }
            } }),
          lic.licensed ? el('button', { class: 'btn btn-danger',
            text: 'Remove Licence', onclick: async () => {
              const ok = await confirmDialog({
                title: 'Remove the licence?',
                message: 'This copy will become unlicensed.', danger: true });
              if (!ok) return;
              await Api.post('/data/license/remove', {});
              toast('The licence was removed.', 'success');
              App.reload();
            } }) : null
        ]) : null
      ])
    ]);

    /* ---------------- System / backup ---------------- */
    const app = Settings.data.app;
    const st = Settings.data.stats;
    const backupList = el('div');

    const loadBackups = async () => {
      if (!can('backup.manage')) return;
      try {
        const res = await Api.get('/data/backup/list');
        backupList.innerHTML = '';
        backupList.appendChild(el('p', { class: 'muted',
          style: 'margin-bottom:8px', text: 'Backup folder: ' + res.folder }));
        backupList.appendChild(dataTable([
          { key: 'name', label: 'File' },
          { key: 'created', label: 'Created' },
          { key: 'size', label: 'Size' }
        ], res.backups.slice(0, 10), { emptyText: 'No backups yet.' }));
      } catch (err) { /* ignore */ }
    };

    const systemCard = el('div', { class: 'card' }, [
      el('div', { class: 'card-head' },
        el('div', {}, [
          el('h3', { text: '💾 System & Backup' }),
          el('p', { class: 'muted', text: 'Keep your database safe, and software information.' })
        ])),
      el('div', { class: 'card-body' }, [
        statStrip([
          { label: 'Software', value: app.name + ' v' + app.version },
          { label: 'Products', value: String(st.products) },
          { label: 'Sales', value: String(st.sales) },
          { label: 'Purchases', value: String(st.purchases) },
          { label: 'Returns', value: String(st.returns) },
          { label: 'Widows', value: String(st.widows) },
          { label: 'Users', value: String(st.users) },
          { label: 'Database Size', value: app.db_size }
        ]),
        el('p', { class: 'muted', style: 'margin:12px 0',
          html: 'Database file: <span class="mono">' + esc(app.db_path) + '</span>' }),
        el('div', { class: 'row wrap' }, [
          can('backup.manage') ? el('button', { class: 'btn btn-primary',
            text: '💾 Create Backup Now', onclick: async () => {
              try {
                const r = await Api.post('/data/backup/create', {});
                toast(r.message, 'success', 5000);
                loadBackups();
              } catch (err) { toast(err.message, 'error'); }
            } }) : null,
          editable ? el('button', { class: 'btn', text: '📦 Add demo data',
            title: 'Fills the software with a sample shop, for demonstrations',
            onclick: async () => {
              const ok = await confirmDialog({
                title: 'Add demo data?',
                confirmLabel: 'Yes, fill it',
                message: 'The software will be filled with a sample shop: 35 ' +
                  'products with stock, 5 suppliers, 8 customers, 4 staff ' +
                  'logins, 7 widows, and about two months of daily sales, ' +
                  'purchases, returns and widow grocery bills — so the ' +
                  'dashboard and every report have something to show.\n\n' +
                  'This is only for demonstrations. To get a clean shop again, ' +
                  'close the software and delete data/grocerypos.db.' });
              if (!ok) return;
              showLoader();
              try {
                const r = await Api.post('/data/demo-data', { force: true });
                toast(r.message, 'success', 9000);
                setTimeout(() => location.reload(), 1200);
              } catch (err) { toast(err.message, 'error', 6000); }
              finally { hideLoader(); }
            } }) : null,
          el('button', { class: 'btn', text: '🔑 Change my password',
            onclick: () => Settings.changePassword() })
        ]),
        el('div', { style: 'margin-top:16px' }, backupList)
      ])
    ]);

    /* ---------------- Layout ---------------- */
    const wrap = el('div', { class: 'stack' });
    if (editable) {
      wrap.appendChild(el('div', { class: 'toolbar' }, [
        el('div', { class: 'grow' }),
        el('button', {
          class: 'btn btn-success btn-lg', text: '✓ Save Settings',
          onclick: async () => {
            const payload = {};
            Object.entries(f).forEach(([k, node]) => { payload[k] = node.value; });
            payload.enable_tax = taxCheck.checked ? '1' : '0';
            payload.allow_negative_stock = negCheck.checked ? '1' : '0';
            try {
              const r = await Api.post('/data/settings/save', { settings: payload });
              State.settings = r.settings;
              toast(r.message, 'success');
              App.applyBranding();
            } catch (err) { toast(err.message, 'error'); }
          }
        })
      ]));
    } else {
      wrap.appendChild(el('div', { class: 'alert alert-info',
        text: 'You can view the settings but you do not have permission to change them.' }));
    }

    wrap.appendChild(el('div', { class: 'split' }, [shopCard, billingCard]));
    wrap.appendChild(el('div', { class: 'split' }, [licenseCard, systemCard]));
    view.appendChild(wrap);
    loadBackups();
  },

  changePassword() {
    const oldPw = el('input', { type: 'password', autocomplete: 'current-password' });
    const newPw = el('input', { type: 'password', autocomplete: 'new-password' });
    const newPw2 = el('input', { type: 'password', autocomplete: 'new-password' });

    openModal({
      title: 'Change Password',
      subtitle: 'Set a new password for your account',
      size: 'narrow',
      body: el('div', {}, [
        el('label', { class: 'field' }, [
          el('span', { text: 'Current Password' }), oldPw]),
        el('label', { class: 'field' }, [
          el('span', { text: 'New Password' }), newPw]),
        el('label', { class: 'field' }, [
          el('span', { text: 'New Password (again)' }), newPw2])
      ]),
      footer: [
        { label: 'Cancel' },
        { label: 'Change Password', class: 'btn-primary', onClick: async close => {
          if (newPw.value !== newPw2.value) {
            toast('The two new passwords do not match.', 'error'); return;
          }
          try {
            const r = await Api.post('/data/change-password', {
              old_password: oldPw.value, new_password: newPw.value
            });
            toast(r.message, 'success');
            close();
          } catch (err) { toast(err.message, 'error'); }
        } }
      ]
    });
  }
};
