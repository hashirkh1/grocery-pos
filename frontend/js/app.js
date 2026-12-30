/* ==========================================================================
   app.js - application shell: login, navigation, routing, shortcuts
   ========================================================================== */
'use strict';

const PAGES = {
  dashboard: { title: 'Dashboard', sub: 'Today at a glance and how the business is doing',
    icon: 'dashboard', perm: 'dashboard.view', render: v => Dashboard.render(v) },
  pos: { title: 'POS Sale', sub: 'Create a new sale', icon: 'pos', perm: 'pos.view',
    render: v => POS.render(v), fullHeight: true },
  returns: { title: 'Return Invoice', sub: 'Return a full invoice or just a few items',
    icon: 'returns', perm: 'returns.view', render: v => Returns.render(v) },
  sales: { title: 'Sale Invoices', sub: 'Look up and reprint past sales',
    icon: 'sales', perm: 'sales.view', render: v => POS.renderSales(v) },
  stock: { title: 'Stock', sub: 'All goods, their value and stock alerts', icon: 'stock',
    perm: 'stock.view', render: v => Stock.render(v) },
  addstock: { title: 'Add New Stock', sub: 'Purchase entry - bring new goods in',
    icon: 'add', perm: 'purchase.add', altPerm: 'purchase.view',
    render: v => AddStock.render(v) },
  widows: { title: 'Widow List', sub: 'Monthly grocery allowance register',
    icon: 'widows', perm: 'widows.view', render: v => Widows.render(v) },
  reports: { title: 'Reports', sub: 'Daily, weekly, monthly and yearly reports',
    icon: 'reports', perm: 'reports.view', render: v => Reports.render(v) },
  users: { title: 'User Access', sub: 'Create users and grant permissions',
    icon: 'users', perm: 'users.view', render: v => Users.render(v) },
  settings: { title: 'Settings', sub: 'Shop information, licence and backups',
    icon: 'settings', perm: 'settings.view', render: v => Settings.render(v) }
};

const NAV_GROUPS = [
  { title: 'Main', items: ['dashboard', 'pos', 'returns', 'sales'] },
  { title: 'Inventory', items: ['stock', 'addstock', 'widows'] },
  { title: 'Management', items: ['reports', 'users', 'settings'] }
];

const App = {
  /* ---------------------------------------------------------- Boot ---- */
  async init() {
    App.bindStatic();
    try {
      const boot = await Api.get('/data/bootstrap');
      App.boot = boot;
      $('#login-shop-name').textContent = boot.shop_name || 'Grocery POS';
      $('#login-shop-tag').textContent = boot.app_title;
      $('#login-version').textContent = 'v' + boot.version;
      $('#login-vendor').textContent = boot.vendor || '';
      $('#login-license').textContent = boot.license.licensed
        ? '🔐 Licensed to ' + boot.license.customer
        : '🔓 ' + boot.license.message;
      document.title = (boot.shop_name || 'Grocery POS') + ' — POS System';
    } catch (err) { /* server down - still show the login screen */ }

    $('#splash').classList.add('hidden');

    if (State.token) {
      try {
        const me = await Api.get('/data/me');
        App.startSession(me);
        return;
      } catch (err) { State.token = ''; localStorage.removeItem('pos_token'); }
    }
    showLogin();
  },

  bindStatic() {
    $('#login-form').addEventListener('submit', App.doLogin);
    $$('.pw-toggle').forEach(btn => btn.addEventListener('click', () => {
      const t = $('#' + btn.dataset.target);
      t.type = t.type === 'password' ? 'text' : 'password';
    }));
    $('#logout-btn').addEventListener('click', App.doLogout);
    $('#quick-pos').addEventListener('click', () => App.go('pos'));
    $('#sidebar-toggle').addEventListener('click', () => {
      $('#sidebar').classList.toggle('collapsed');
      localStorage.setItem('pos_sidebar',
        $('#sidebar').classList.contains('collapsed') ? '1' : '0');
    });
    $('#mobile-menu').addEventListener('click', () =>
      $('#sidebar').classList.toggle('open'));
    $('#user-badge').addEventListener('click', () => Settings.changePassword());

    if (localStorage.getItem('pos_sidebar') === '1') {
      $('#sidebar').classList.add('collapsed');
    }

    document.addEventListener('keydown', App.onKey);
    window.addEventListener('hashchange', () => {
      const page = location.hash.replace('#', '');
      if (page && page !== State.page) App.go(page, true);
    });
    App.startClock();
  },

  /* --------------------------------------------------------- Login ---- */
  async doLogin(e) {
    e.preventDefault();
    const btn = $('#login-btn');
    const errBox = $('#login-error');
    errBox.classList.add('hidden');
    btn.disabled = true;
    btn.textContent = 'Checking…';
    try {
      const res = await Api.post('/data/login', {
        username: $('#login-username').value,
        password: $('#login-password').value
      });
      State.token = res.token;
      localStorage.setItem('pos_token', res.token);
      $('#login-password').value = '';
      const me = await Api.get('/data/me');
      App.startSession(me);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove('hidden');
      $('#login-password').select();
    } finally {
      btn.disabled = false;
      btn.textContent = 'Sign in';
    }
  },

  async doLogout() {
    const ok = await confirmDialog({
      title: 'Sign out?', message: 'You will be signed out of the system.',
      confirmLabel: 'Yes, sign out' });
    if (!ok) return;
    try { await Api.post('/data/logout', {}); } catch (err) { /* ignore */ }
    State.token = '';
    State.user = null;
    localStorage.removeItem('pos_token');
    location.hash = '';
    showLogin();
  },

  startSession(me) {
    State.user = me.user;
    State.settings = me.settings;
    State.license = me.license;
    State.permissionCatalogue = me.permission_catalogue;

    $('#login-screen').classList.add('hidden');
    $('#app').classList.remove('hidden');

    App.applyBranding();
    App.buildNav();

    const hashPage = location.hash.replace('#', '');
    const first = App.firstAllowedPage();
    App.go(PAGES[hashPage] && App.allowed(hashPage) ? hashPage : first);

    if (!State.license.licensed) {
      setTimeout(() => toast('This copy is not licensed — enter a licence key in ' +
        'Settings to activate it.', 'warn', 6000), 1200);
    }
  },

  applyBranding() {
    const s = State.settings;
    $('#side-shop-name').textContent = s.shop_name || 'Grocery POS';
    $('#side-shop-phone').textContent = s.shop_phone || '';
    document.title = (s.shop_name || 'Grocery POS') + ' — POS System';
    const name = State.user.full_name || State.user.username;
    $('#side-user-name').textContent = name;
    $('#side-user-role').textContent = ROLE_LABELS[State.user.role] || State.user.role;
    $('#side-avatar').textContent = name.charAt(0);
    $('#top-avatar').textContent = name.charAt(0);
    $('#top-user-name').textContent = name;
  },

  allowed(page) {
    const def = PAGES[page];
    if (!def) return false;
    return can(def.perm) || (def.altPerm ? can(def.altPerm) : false);
  },

  firstAllowedPage() {
    for (const group of NAV_GROUPS) {
      for (const p of group.items) if (App.allowed(p)) return p;
    }
    return 'dashboard';
  },

  buildNav() {
    const nav = $('#main-nav');
    nav.innerHTML = '';
    NAV_GROUPS.forEach(group => {
      const visible = group.items.filter(App.allowed);
      if (!visible.length) return;
      nav.appendChild(el('div', { class: 'nav-section-title', text: group.title }));
      visible.forEach(key => {
        const def = PAGES[key];
        nav.appendChild(el('button', {
          class: 'nav-item', dataset: { page: key }, title: def.title,
          onclick: () => App.go(key)
        }, [
          el('span', { html: icon(def.icon, 18), style: 'display:flex' }),
          el('span', { class: 'nav-label', text: def.title })
        ]));
      });
    });
  },

  /* ------------------------------------------------------ Routing ----- */
  async go(page, skipHash) {
    if (!PAGES[page] || !App.allowed(page)) {
      toast('You do not have permission to open this section.', 'error');
      return;
    }
    State.page = page;
    const def = PAGES[page];

    $$('.nav-item', $('#main-nav')).forEach(b =>
      b.classList.toggle('active', b.dataset.page === page));
    $('#page-title').textContent = def.title;
    $('#page-sub').textContent = def.sub;
    $('#sidebar').classList.remove('open');
    if (!skipHash) location.hash = page;

    const view = $('#view');
    view.innerHTML = '';
    view.scrollTop = 0;
    view.classList.toggle('no-pad', !!def.fullHeight);

    try {
      await def.render(view);
    } catch (err) {
      view.innerHTML = '';
      view.appendChild(el('div', { class: 'alert alert-error',
        text: 'This section could not be loaded: ' + err.message }));
      console.error(err);
    }
  },

  reload() { App.go(State.page, true); },

  /* --------------------------------------------------- Shortcuts ------ */
  onKey(e) {
    if (!State.user) return;
    const inModal = !!$('.modal-backdrop');

    if (e.key === 'F2') { e.preventDefault(); App.go('pos'); return; }
    if (e.key === 'F3' && App.allowed('returns')) {
      e.preventDefault(); App.go('returns'); return;
    }
    if (e.key === 'F1') { e.preventDefault(); App.showHelp(); return; }

    if (State.page === 'pos' && !inModal) {
      if (e.key === 'F4') {
        e.preventDefault();
        const s = $('#pos-search');
        if (s) { s.focus(); s.select(); }
      } else if (e.key === 'F7' && can('pos.hold')) {
        e.preventDefault(); POS.holdBill();
      } else if (e.key === 'F8' && can('pos.hold')) {
        e.preventDefault(); POS.showHeld();
      } else if (e.key === 'F9') {
        e.preventDefault(); POS.openPayment();
      } else if (e.key === 'Escape') {
        POS.clearCart(true);
      }
    }
  },

  showHelp() {
    openModal({
      title: 'Keyboard Shortcuts',
      size: 'narrow',
      body: el('div', {}, [
        el('table', { class: 'data' }, el('tbody', {}, [
          ['F1', 'Open this help'],
          ['F2', 'POS Sale screen'],
          ['F3', 'Return Invoice screen'],
          ['F4', 'Jump to product search'],
          ['F7', 'Hold the current bill'],
          ['F8', 'View held bills'],
          ['F9', 'Open the payment screen'],
          ['Enter', 'Scan barcode / confirm payment'],
          ['Esc', 'Clear the cart / close the dialog']
        ].map(([k, v]) => el('tr', {}, [
          el('td', { html: '<span class="kbd" style="background:#e2e8f0;color:#0f172a;' +
            'border-color:#cbd5e1">' + k + '</span>' }),
          el('td', { text: v })
        ]))))
      ]),
      footer: [{ label: 'Got it', class: 'btn-primary' }]
    });
  },

  /* ------------------------------------------------------- Clock ------ */
  startClock() {
    const tick = () => {
      const node = $('#clock');
      if (!node) return;
      const now = new Date();
      node.innerHTML = '<strong>' +
        now.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit',
          second: '2-digit' }) + '</strong>' +
        now.toLocaleDateString('en-GB', { weekday: 'short', day: '2-digit',
          month: 'short', year: 'numeric' });
    };
    tick();
    setInterval(tick, 1000);
  }
};

function showLogin(message) {
  $('#splash').classList.add('hidden');
  $('#app').classList.add('hidden');
  $('#login-screen').classList.remove('hidden');
  $('#modal-root').innerHTML = '';
  if (message) {
    const box = $('#login-error');
    box.textContent = message;
    box.classList.remove('hidden');
  }
  setTimeout(() => {
    const u = $('#login-username');
    if (u) u.focus();
  }, 80);
}

document.addEventListener('DOMContentLoaded', App.init);
