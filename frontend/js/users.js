/* ==========================================================================
   users.js - User Access section (users, roles, permissions, activity log)
   ========================================================================== */
'use strict';

const ROLE_LABELS = {
  admin: 'Administrator',
  manager: 'Manager',
  cashier: 'Cashier',
  stock_keeper: 'Stock Keeper'
};

const Users = {
  data: null,
  tab: 'users',

  async render(view) {
    const tabs = el('div', { class: 'tabs' });
    const body = el('div');
    const mkTab = (key, label) => el('button', {
      class: 'tab' + (Users.tab === key ? ' active' : ''),
      text: label,
      onclick: () => { Users.tab = key; view.innerHTML = ''; Users.render(view); }
    });
    tabs.appendChild(mkTab('users', '👥 Users & Access'));
    tabs.appendChild(mkTab('activity', '📜 Activity Log'));
    view.appendChild(tabs);
    view.appendChild(body);

    if (Users.tab === 'users') await Users.renderUsers(body);
    else await Users.renderActivity(body);
  },

  async renderUsers(host) {
    showLoader();
    try {
      Users.data = await Api.get('/data/users/list');
    } catch (err) {
      hideLoader();
      host.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      return;
    }
    hideLoader();

    const users = Users.data.users;
    host.appendChild(statStrip([
      { label: 'Total Users', value: String(users.length) },
      { label: 'Active', value: String(users.filter(u => u.active).length),
        color: 'var(--good)' },
      { label: 'Disabled', value: String(users.filter(u => !u.active).length),
        color: 'var(--bad)' },
      { label: 'Admins', value: String(users.filter(u => u.role === 'admin').length) }
    ]));

    host.appendChild(el('div', { class: 'toolbar' }, [
      el('div', { class: 'alert alert-info', style: 'margin:0;flex:1' , html:
        '<b>User Access:</b> an administrator can create users and grant each one a ' +
        'different set of permissions. Any section whose permission is switched off ' +
        'is hidden from that user completely.' }),
      can('users.manage') ? el('button', { class: 'btn btn-primary',
        text: '+ New User',
        onclick: () => Users.editUser(null) }) : null
    ]));

    host.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-body tight' }, dataTable([
        { key: 'username', label: 'User',
          render: r => '<div class="row"><span class="avatar sm">' +
            esc((r.full_name || r.username).charAt(0)) + '</span><span>' +
            '<strong>' + esc(r.full_name || r.username) + '</strong><br>' +
            '<small class="muted mono">@' + esc(r.username) + '</small></span></div>' },
        { key: 'role', label: 'Role',
          render: r => '<span class="badge ' +
            (r.role === 'admin' ? 'brand' : 'info') + '">' +
            esc(ROLE_LABELS[r.role] || r.role) + '</span>' },
        { key: 'phone', label: 'Phone',
          render: r => r.phone || '<span class="muted">—</span>' },
        { key: 'perm_count', label: 'Permissions', type: 'int',
          render: r => r.role === 'admin'
            ? '<span class="badge brand">Full access</span>'
            : '<span class="badge">' + r.perm_count + ' / ' +
              Users.data.permission_catalogue.length + '</span>' },
        { key: 'sales_count', label: 'Sales', type: 'int' },
        { key: 'sales_total', label: 'Sale Amount', type: 'money' },
        { key: 'last_login', label: 'Last Login', type: 'datetime' },
        { key: 'active', label: 'Status',
          render: r => '<span class="badge ' + (r.active ? 'good' : 'bad') + '">' +
            (r.active ? 'Active' : 'Disabled') + '</span>' }
      ], users, {
        emptyText: 'No users yet.',
        onRowClick: can('users.manage') ? row => Users.editUser(row) : null,
        actions: row => can('users.manage') ? [
          smallBtn('✎ Edit', 'btn-primary', () => Users.editUser(row)),
          smallBtn('🔑', '', () => Users.resetPassword(row), 'Password reset'),
          row.id !== State.user.id ? smallBtn(
            row.active ? 'Disable' : 'Enable',
            row.active ? 'btn-warn' : 'btn-success',
            () => Users.toggle(row)) : null,
          row.id !== State.user.id
            ? smallBtn('🗑', 'btn-danger', () => Users.remove(row)) : null
        ] : []
      }))
    ]));

    /* ---- Shop info quick card ---- */
    if (can('settings.view')) {
      const s = State.settings;
      host.appendChild(el('div', { class: 'card', style: 'margin-top:16px' }, [
        el('div', { class: 'card-head' }, [
          el('div', {}, [
            el('h3', { text: 'Shop Information' }),
            el('p', { class: 'muted',
              text: 'This information is printed on every invoice and report.' })
          ]),
          can('settings.manage') ? el('button', { class: 'btn btn-sm',
            text: 'Edit in Settings',
            onclick: () => App.go('settings') }) : null
        ]),
        el('div', { class: 'card-body' }, statStrip([
          { label: 'Shop Name', value: s.shop_name },
          { label: 'Address', value: s.shop_address || '—' },
          { label: 'Contact', value: s.shop_phone || '—' },
          { label: 'Website', value: s.shop_website || '—' }
        ]))
      ]));
    }
  },

  /* ------------------------------------------------- Add / Edit user -- */
  editUser(user) {
    const u = user || {};
    const catalogue = Users.data.permission_catalogue;
    const roleDefaults = Users.data.role_defaults;

    const username = el('input', { type: 'text', value: u.username || '',
      autocomplete: 'off' });
    const fullName = el('input', { type: 'text', value: u.full_name || '' });
    const phone = el('input', { type: 'tel', value: u.phone || '' });
    const password = el('input', { type: 'password', autocomplete: 'new-password',
      placeholder: u.id ? 'Leave this empty to keep the present password' : 'Password' });
    const roleSel = el('select');
    Object.entries(ROLE_LABELS).forEach(([k, v]) => roleSel.appendChild(
      el('option', { value: k, text: v, selected: (u.role || 'cashier') === k })));
    const activeCheck = el('input', { type: 'checkbox' });
    activeCheck.checked = u.id ? !!u.active : true;

    /* permission matrix */
    const permBox = el('div', { class: 'perm-grid' });
    const checks = {};
    const sections = {};
    catalogue.forEach(p => {
      (sections[p.section] = sections[p.section] || []).push(p);
    });
    Object.entries(sections).forEach(([section, perms]) => {
      const group = el('div', { class: 'perm-group' });
      const allCheck = el('input', { type: 'checkbox' });
      allCheck.addEventListener('change', () => {
        perms.forEach(p => { checks[p.key].checked = allCheck.checked; });
      });
      group.appendChild(el('h4', { class: 'row' }, [
        el('label', { class: 'check', style: 'margin:0' }, [
          allCheck, el('span', { text: section })
        ])
      ]));
      perms.forEach(p => {
        const c = el('input', { type: 'checkbox' });
        c.checked = (u.permissions || []).indexOf(p.key) !== -1;
        checks[p.key] = c;
        group.appendChild(el('label', { class: 'check', title: p.key }, [
          c, el('span', { text: p.label })
        ]));
      });
      permBox.appendChild(group);
    });

    const applyRole = () => {
      const def = roleDefaults[roleSel.value] || [];
      Object.entries(checks).forEach(([k, c]) => { c.checked = def.indexOf(k) !== -1; });
    };
    const permWrap = el('div', {}, [
      el('div', { class: 'row-between', style: 'margin-bottom:12px' }, [
        el('div', { class: 'label', style: 'margin:0',
          text: 'Choose exactly what this user may access.' }),
        el('div', { class: 'row' }, [
          el('button', { class: 'btn btn-xs', text: 'Apply role defaults',
            onclick: applyRole }),
          el('button', { class: 'btn btn-xs', text: 'Select all',
            onclick: () => Object.values(checks).forEach(c => { c.checked = true; }) }),
          el('button', { class: 'btn btn-xs', text: 'Clear all',
            onclick: () => Object.values(checks).forEach(c => { c.checked = false; }) })
        ])
      ]),
      permBox
    ]);

    const adminNote = el('div', { class: 'alert alert-info hidden',
      text: 'The administrator role automatically receives every permission.' });
    const syncRole = () => {
      const isAdmin = roleSel.value === 'admin';
      adminNote.classList.toggle('hidden', !isAdmin);
      permWrap.style.opacity = isAdmin ? '.45' : '1';
      permWrap.style.pointerEvents = isAdmin ? 'none' : 'auto';
    };
    roleSel.addEventListener('change', () => { syncRole(); if (!u.id) applyRole(); });

    const body = el('div', {}, [
      el('div', { class: 'grid-2' }, [
        el('label', { class: 'field' }, [
          el('span', {}, ['Username *',
            el('span', { class: 'hint', text: ' — used to sign in' })]), username]),
        el('label', { class: 'field' }, [
          el('span', { text: 'Full Name' }), fullName])
      ]),
      el('div', { class: 'grid-3' }, [
        el('label', { class: 'field' }, [el('span', { text: 'Phone' }), phone]),
        el('label', { class: 'field' }, [
          el('span', {}, [u.id ? 'New Password' : 'Password *',
            el('span', { class: 'hint', text: ' — at least 6 characters' })]),
          password]),
        el('label', { class: 'field' }, [el('span', { text: 'Role' }), roleSel])
      ]),
      el('label', { class: 'check', style: 'margin-bottom:16px' }, [
        activeCheck, el('span', { text: 'Account is active (this user can sign in)' })]),
      adminNote,
      permWrap
    ]);

    openModal({
      title: u.id ? 'Edit User' : 'New User',
      subtitle: u.id ? '@' + u.username : 'Set the login ID and the permissions',
      size: 'xwide',
      body,
      footer: [
        { label: 'Cancel' },
        { label: u.id ? 'Save Changes' : 'Create User', class: 'btn-primary',
          onClick: async close => {
            const perms = Object.entries(checks)
              .filter(([, c]) => c.checked).map(([k]) => k);
            try {
              const res = await Api.post('/data/users/save', {
                id: u.id || 0,
                username: username.value.trim(),
                full_name: fullName.value.trim(),
                phone: phone.value.trim(),
                password: password.value,
                role: roleSel.value,
                active: activeCheck.checked,
                permissions: perms
              });
              toast(res.message, 'success');
              close();
              App.reload();
            } catch (err) { toast(err.message, 'error', 5000); }
          } }
      ]
    });
    syncRole();
    if (!u.id) applyRole();
  },

  async resetPassword(user) {
    const pw = await promptDialog({
      title: 'Password Reset',
      label: 'New password for "' + (user.full_name || user.username) + '"',
      type: 'text', placeholder: 'At least 6 characters'
    });
    if (!pw) return;
    try {
      const res = await Api.post('/data/users/reset-password',
        { id: user.id, password: pw });
      toast(res.message + ' New password: ' + pw, 'success', 7000);
    } catch (err) { toast(err.message, 'error'); }
  },

  async toggle(user) {
    try {
      const res = await Api.post('/data/users/toggle', { id: user.id });
      toast(res.message, 'success');
      App.reload();
    } catch (err) { toast(err.message, 'error'); }
  },

  async remove(user) {
    const ok = await confirmDialog({
      title: 'Delete this user?',
      message: '"' + (user.full_name || user.username) + '" will be removed.',
      warning: 'If this user has sales history the account will be disabled ' +
        'instead of deleted, so that the reports stay correct.',
      danger: true
    });
    if (!ok) return;
    try {
      const res = await Api.post('/data/users/delete', { id: user.id });
      toast(res.message, 'success', 5000);
      App.reload();
    } catch (err) { toast(err.message, 'error'); }
  },

  /* ------------------------------------------------- Activity log ----- */
  async renderActivity(host) {
    showLoader();
    let res;
    try { res = await Api.get('/data/activity', { limit: 400 }); }
    catch (err) {
      hideLoader();
      host.appendChild(el('div', { class: 'alert alert-error', text: err.message }));
      return;
    }
    hideLoader();

    host.appendChild(el('div', { class: 'card' }, [
      el('div', { class: 'card-head' }, [
        el('div', {}, [
          el('h3', { text: 'Activity Log' }),
          el('p', { class: 'muted',
            text: 'Who did what in the software — the last 400 actions.' })
        ])
      ]),
      el('div', { class: 'card-body tight' }, dataTable([
        { key: 'date', label: 'Date / Time', type: 'datetime' },
        { key: 'user_name', label: 'User' },
        { key: 'action', label: 'Action',
          render: r => '<span class="badge">' + esc(r.action) + '</span>' },
        { key: 'detail', label: 'Detail' }
      ], res.activity, { emptyText: 'No activity recorded yet.' }))
    ]));
  }
};
