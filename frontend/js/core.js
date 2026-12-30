/* ==========================================================================
   core.js - API client, application state and helper functions
   Pure vanilla JavaScript. No library (jQuery / React / axios) is used.
   ========================================================================== */
'use strict';

/* ---------------------------------------------------------------- State -- */
const State = {
  token: localStorage.getItem('pos_token') || '',
  user: null,
  settings: {},
  license: null,
  permissionCatalogue: [],
  page: 'dashboard',
  cache: {}
};

/* ------------------------------------------------------------------ API -- */
const Api = {
  async request(method, path, data) {
    const opts = { method, headers: {} };
    if (State.token) opts.headers['Authorization'] = 'Bearer ' + State.token;
    if (method === 'POST') {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(data || {});
    }
    let res, payload;
    try {
      res = await fetch(path, opts);
    } catch (err) {
      throw new Error('Cannot reach the server. Has it been stopped?');
    }
    try {
      payload = await res.json();
    } catch (err) {
      throw new Error('The server sent a response that could not be read.');
    }
    if (!res.ok) {
      if (res.status === 401) {
        State.token = '';
        localStorage.removeItem('pos_token');
        if (typeof showLogin === 'function') showLogin(payload.error);
      }
      const e = new Error(payload.error || 'Something went wrong.');
      e.status = res.status;
      throw e;
    }
    return payload;
  },
  get(path, params) {
    const qs = params ? '?' + new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== '' && v !== null && v !== undefined)
    ).toString() : '';
    return Api.request('GET', path + qs);
  },
  post(path, data) { return Api.request('POST', path, data); }
};

/* -------------------------------------------------------------- Helpers -- */
function $(sel, root) { return (root || document).querySelector(sel); }
function $$(sel, root) { return Array.from((root || document).querySelectorAll(sel)); }

function el(tag, attrs, children) {
  const node = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') node.className = v;
      else if (k === 'html') node.innerHTML = v;
      else if (k === 'text') node.textContent = v;
      else if (k.startsWith('on') && typeof v === 'function') {
        node.addEventListener(k.slice(2).toLowerCase(), v);
      } else if (k === 'dataset') {
        for (const [dk, dv] of Object.entries(v)) node.dataset[dk] = dv;
      } else node.setAttribute(k, v);
    }
  }
  (Array.isArray(children) ? children : children ? [children] : []).forEach(c => {
    if (c === null || c === undefined || c === false) return;
    node.appendChild(typeof c === 'string' || typeof c === 'number'
      ? document.createTextNode(String(c)) : c);
  });
  return node;
}

function esc(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

/* The system is fixed to Pakistani Rupee. */
function currency() { return State.settings.currency || 'PKR'; }

function money(value, withSymbol) {
  const n = Number(value || 0);
  const formatted = n.toLocaleString('en-US', {
    minimumFractionDigits: 2, maximumFractionDigits: 2
  });
  return withSymbol === false ? formatted : currency() + ' ' + formatted;
}

function num(value, digits) {
  const n = Number(value || 0);
  const d = digits === undefined ? 2 : digits;
  const s = n.toFixed(d);
  return s.replace(/\.?0+$/, '') || '0';
}

function pct(value) { return Number(value || 0).toFixed(1) + '%'; }

function dateFmt(value) {
  if (!value) return '-';
  const d = new Date(String(value).replace(' ', 'T'));
  if (isNaN(d)) return String(value);
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
}

function dateTimeFmt(value) {
  if (!value) return '-';
  const d = new Date(String(value).replace(' ', 'T'));
  if (isNaN(d)) return String(value);
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: '2-digit' })
    + ' ' + d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
}

/** Local date as YYYY-MM-DD (toISOString returns UTC, so this is manual). */
function todayStr(offsetDays) {
  const d = new Date();
  if (offsetDays) d.setDate(d.getDate() + offsetDays);
  const pad = n => (n < 10 ? '0' : '') + n;
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
}

function can(perm) {
  if (!State.user) return false;
  if (State.user.role === 'admin') return true;
  return (State.user.permissions || []).indexOf(perm) !== -1;
}

function debounce(fn, wait) {
  let t;
  return function () {
    const args = arguments, self = this;
    clearTimeout(t);
    t = setTimeout(() => fn.apply(self, args), wait || 280);
  };
}

function round2(n) { return Math.round((Number(n) + Number.EPSILON) * 100) / 100; }

/* ---------------------------------------------------------------- Toast -- */
function toast(message, type, ms) {
  const icons = { success: '✓', error: '✕', warn: '!', info: 'i' };
  const node = el('div', { class: 'toast ' + (type || 'info') }, [
    el('span', { class: 'toast-icon', text: icons[type] || 'i' }),
    el('span', { class: 'toast-msg', text: message })
  ]);
  $('#toast-root').appendChild(node);
  setTimeout(() => {
    node.style.transition = 'opacity .2s, transform .2s';
    node.style.opacity = '0';
    node.style.transform = 'translateX(100%)';
    setTimeout(() => node.remove(), 220);
  }, ms || 3400);
}

/* --------------------------------------------------------------- Loader -- */
let loaderCount = 0;
function showLoader() { loaderCount++; $('#loader').classList.remove('hidden'); }
function hideLoader() {
  loaderCount = Math.max(0, loaderCount - 1);
  if (!loaderCount) $('#loader').classList.add('hidden');
}

/* ---------------------------------------------------------------- Modal -- */
function openModal(options) {
  const opts = options || {};
  const backdrop = el('div', { class: 'modal-backdrop' });
  const body = el('div', { class: 'modal-body' });
  if (typeof opts.body === 'string') body.innerHTML = opts.body;
  else if (opts.body) body.appendChild(opts.body);

  const modal = el('div', { class: 'modal ' + (opts.size || '') }, [
    el('div', { class: 'modal-head' }, [
      el('div', {}, [
        el('h3', { text: opts.title || '' }),
        opts.subtitle ? el('p', { class: 'muted', text: opts.subtitle }) : null
      ]),
      el('button', { class: 'modal-close', text: '✕', onclick: close })
    ]),
    body
  ]);

  if (opts.footer) {
    const foot = el('div', { class: 'modal-foot' });
    (opts.footer || []).forEach(btn => {
      if (!btn) return;
      foot.appendChild(el('button', {
        class: 'btn ' + (btn.class || ''),
        text: btn.label,
        onclick: () => btn.onClick ? btn.onClick(close, body) : close()
      }));
    });
    modal.appendChild(foot);
  }

  backdrop.appendChild(modal);
  backdrop.addEventListener('mousedown', e => {
    if (e.target === backdrop && opts.dismissible !== false) close();
  });
  $('#modal-root').appendChild(backdrop);

  function onKey(e) { if (e.key === 'Escape') close(); }
  document.addEventListener('keydown', onKey);

  function close() {
    document.removeEventListener('keydown', onKey);
    backdrop.remove();
    if (opts.onClose) opts.onClose();
  }

  setTimeout(() => {
    const first = body.querySelector('input:not([type=hidden]),select,textarea');
    if (first && opts.autofocus !== false) first.focus();
  }, 60);

  return { close, body, modal };
}

function confirmDialog(options) {
  return new Promise(resolve => {
    /* The answer is recorded first and reported once the dialog has closed,
       so that closing it never overrides the button that was pressed. */
    let answer = false;
    openModal({
      title: options.title || 'Confirm',
      size: 'narrow',
      body: el('div', {}, [
        el('p', { text: options.message || 'Are you sure you want to do this?',
                  style: 'font-size:14px;line-height:1.65' }),
        options.warning
          ? el('div', { class: 'alert alert-warn', text: options.warning,
                        style: 'margin-top:14px;margin-bottom:0' })
          : null
      ]),
      footer: [
        { label: options.cancelLabel || 'Cancel',
          onClick: close => { answer = false; close(); } },
        { label: options.confirmLabel || 'Yes, Confirm',
          class: options.danger ? 'btn-danger' : 'btn-primary',
          onClick: close => { answer = true; close(); } }
      ],
      onClose: () => resolve(answer)
    });
  });
}

function promptDialog(options) {
  return new Promise(resolve => {
    const input = el('input', {
      type: options.type || 'text',
      value: options.value || '',
      placeholder: options.placeholder || ''
    });
    let answer = null;
    const m = openModal({
      title: options.title || 'Input',
      size: 'narrow',
      body: el('label', { class: 'field' }, [
        el('span', { text: options.label || '' }), input
      ]),
      footer: [
        { label: 'Cancel', onClick: close => { answer = null; close(); } },
        { label: options.confirmLabel || 'OK', class: 'btn-primary',
          onClick: close => { answer = input.value; close(); } }
      ],
      onClose: () => resolve(answer)
    });
    input.addEventListener('keydown', e => {
      if (e.key === 'Enter') { answer = input.value; m.close(); }
    });
  });
}

/* ---------------------------------------------------------------- Print -- */
function printHtml(html) {
  const root = $('#print-root');
  root.innerHTML = html;

  // On a computer the print window holds everything still, so the slip can be
  // cleared away a moment later. A phone does not wait: it opens its own print
  // screen and only draws the paper once a printer is picked, which can be a
  // minute later. Clearing on a timer there would print an empty page, so the
  // phone is asked to say when it has finished, and the slip stays until then.
  // A phone prints the slip from a page of its own, so the software's layout
  // can never reach the paper and nothing has to be timed.
  if (window.AndroidPOS && window.AndroidPOS.printDocument) {
    window.AndroidPOS.printDocument(html);
    root.innerHTML = '';
    return;
  }

  if (window.AndroidPOS && window.AndroidPOS.printPage) {
    let cleared = false;
    const clear = () => {
      if (cleared) return;
      cleared = true;
      root.innerHTML = '';
      window.__posPrintDone = null;
    };
    window.__posPrintDone = clear;
    setTimeout(clear, 180000);   // in case the phone never says anything
    window.print();
    return;
  }

  window.print();
  setTimeout(() => { root.innerHTML = ''; }, 800);
}

/* ------------------------------------------------------------------ CSV -- */
function downloadCsv(filename, columns, rows) {
  const head = columns.map(c => '"' + String(c.label).replace(/"/g, '""') + '"').join(',');
  const lines = rows.map(r => columns.map(c => {
    const v = r[c.key];
    return '"' + String(v === null || v === undefined ? '' : v).replace(/"/g, '""') + '"';
  }).join(','));
  const csv = '\ufeff' + [head].concat(lines).join('\r\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = el('a', { href: url, download: filename });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
  toast('File downloaded: ' + filename, 'success');
}
