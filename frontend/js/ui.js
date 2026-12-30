/* ==========================================================================
   ui.js - reusable UI components
   Every chart is hand-coded SVG (no Chart.js / D3).
   ========================================================================== */
'use strict';

const Icons = {
  dashboard: '<path d="M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"/>',
  pos: '<path d="M3 3h2l.4 2M7 13h10l3-8H5.4M7 13L5.4 5M7 13l-2.3 4.6A1 1 0 0 0 5.6 19H17"/><circle cx="9" cy="21" r="1"/><circle cx="18" cy="21" r="1"/>',
  stock: '<path d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4"/>',
  add: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><path d="M12 8v8M8 12h8"/>',
  reports: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 17v-4M12 17v-7M16 17v-2"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
  sales: '<path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
  money: '<rect x="2" y="5" width="20" height="14" rx="2"/><circle cx="12" cy="12" r="3"/>',
  box: '<path d="M12.89 1.45l8 4A2 2 0 0 1 22 7.24v9.53a2 2 0 0 1-1.11 1.79l-8 4a2 2 0 0 1-1.79 0l-8-4a2 2 0 0 1-1.1-1.8V7.24a2 2 0 0 1 1.11-1.79l8-4a2 2 0 0 1 1.78 0z"/><path d="M2.32 6.16L12 11l9.68-4.84M12 22.76V11"/>',
  alert: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>',
  cart: '<circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>',
  trend: '<path d="M23 6l-9.5 9.5-5-5L1 18"/><path d="M17 6h6v6"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  tag: '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><circle cx="7" cy="7" r="1"/>',
  truck: '<rect x="1" y="3" width="15" height="13"/><path d="M16 8h4l3 3v5h-7V8z"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/>',
  returns: '<path d="M3 7v6h6"/><path d="M3.51 13a9 9 0 1 0 2.13-9.36L3 7"/>',
  widows: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="8" r="4"/><path d="M12 12.5c1.6 1 2.5 2.4 2.5 3.9"/>',
  heart: '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>',
  receipt: '<path d="M4 2v20l2-1.5L8 22l2-1.5L12 22l2-1.5L16 22l2-1.5L20 22V2l-2 1.5L16 2l-2 1.5L12 2l-2 1.5L8 2 6 3.5 4 2z"/><path d="M8 7h8M8 11h8M8 15h5"/>'
};

function icon(name, size) {
  const s = size || 18;
  return '<svg viewBox="0 0 24 24" width="' + s + '" height="' + s +
    '" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" ' +
    'stroke-linejoin="round">' + (Icons[name] || Icons.box) + '</svg>';
}

/* ------------------------------------------------------------- KPI card -- */
function kpiCard(opts) {
  return el('div', { class: 'kpi ' + (opts.accent || '') }, [
    el('div', { class: 'kpi-top' }, [
      el('div', { class: 'kpi-label', text: opts.label }),
      el('div', { class: 'kpi-icon', html: icon(opts.icon || 'box', 17) })
    ]),
    el('div', { class: 'kpi-value', text: opts.value }),
    opts.sub ? el('div', { class: 'kpi-sub', html: opts.sub }) : null
  ]);
}

/* ----------------------------------------------------------- Data table -- */
/**
 * columns: [{key,label,type,width,render(row)}]
 * type: text | num | money | int | percent | status | date | datetime
 */
function dataTable(columns, rows, options) {
  const opts = options || {};
  const wrap = el('div', { class: 'table-wrap' });

  if (!rows || !rows.length) {
    wrap.appendChild(el('div', { class: 'table-empty' }, [
      el('div', { class: 'big', text: opts.emptyIcon || '📭' }),
      el('div', { text: opts.emptyText || 'No records found.' })
    ]));
    return wrap;
  }

  const table = el('table', { class: 'data' });
  const thead = el('thead');
  const trh = el('tr');
  columns.forEach(c => {
    trh.appendChild(el('th', {
      class: isNumeric(c.type) ? 'num' : '',
      text: c.label,
      style: c.width ? 'width:' + c.width : null
    }));
  });
  if (opts.actions) trh.appendChild(el('th', { class: 'num', text: '' , style:'width:1%'}));
  thead.appendChild(trh);
  table.appendChild(thead);

  const tbody = el('tbody');
  rows.forEach((row, index) => {
    const tr = el('tr', opts.onRowClick ? {
      class: 'clickable',
      onclick: e => {
        if (e.target.closest('button') || e.target.closest('input')) return;
        opts.onRowClick(row, index);
      }
    } : {});
    columns.forEach(c => {
      const td = el('td', { class: isNumeric(c.type) ? 'num' : '' });
      if (c.render) {
        const out = c.render(row, index);
        if (typeof out === 'string') td.innerHTML = out;
        else if (out) td.appendChild(out);
      } else {
        td.textContent = formatCell(row[c.key], c.type);
      }
      tr.appendChild(td);
    });
    if (opts.actions) {
      const td = el('td', { class: 'num' });
      const box = el('div', { class: 'row-actions' });
      opts.actions(row, index).forEach(b => b && box.appendChild(b));
      td.appendChild(box);
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);

  if (opts.totals) {
    const tfoot = el('tfoot');
    const tr = el('tr');
    columns.forEach((c, i) => {
      const td = el('td', { class: isNumeric(c.type) ? 'num' : '' });
      if (i === 0) td.textContent = opts.totalsLabel || 'TOTAL';
      else if (opts.totals[c.key] !== undefined && isNumeric(c.type)) {
        td.textContent = formatCell(opts.totals[c.key], c.type);
      }
      tr.appendChild(td);
    });
    if (opts.actions) tr.appendChild(el('td'));
    tfoot.appendChild(tr);
    table.appendChild(tfoot);
  }

  wrap.appendChild(table);
  return wrap;
}

function isNumeric(type) {
  return ['num', 'money', 'int', 'percent'].indexOf(type) !== -1;
}

function formatCell(value, type) {
  switch (type) {
    case 'money': return money(value);
    case 'num': return num(value);
    case 'int': return Number(value || 0).toLocaleString('en-US');
    case 'percent': return pct(value);
    case 'date': return dateFmt(value);
    case 'datetime': return dateTimeFmt(value);
    default: return value === null || value === undefined ? '-' : String(value);
  }
}

function smallBtn(label, cls, onClick, title) {
  return el('button', {
    class: 'btn btn-xs ' + (cls || ''), text: label, title: title || label,
    onclick: e => { e.stopPropagation(); onClick(); }
  });
}

/* ------------------------------------------------------- Chart: area -- */
function areaChart(points, options) {
  const opts = options || {};
  const W = 760, H = opts.height || 230;
  const padL = 56, padR = 16, padT = 18, padB = 32;
  const innerW = W - padL - padR, innerH = H - padT - padB;

  if (!points.length) return emptyChart('No data yet');

  const values = points.map(p => Number(p.value) || 0);
  const maxRaw = Math.max.apply(null, values);
  const max = niceMax(maxRaw);
  const stepX = points.length > 1 ? innerW / (points.length - 1) : 0;
  const y = v => padT + innerH - (max ? (v / max) * innerH : 0);
  const x = i => padL + (points.length > 1 ? i * stepX : innerW / 2);

  let gridSvg = '', ticks = 4;
  for (let i = 0; i <= ticks; i++) {
    const val = max / ticks * i;
    const yy = y(val);
    gridSvg += '<line class="grid-line" x1="' + padL + '" y1="' + yy +
      '" x2="' + (W - padR) + '" y2="' + yy + '"/>' +
      '<text class="axis-text" x="' + (padL - 8) + '" y="' + (yy + 3.5) +
      '" text-anchor="end">' + shortNum(val) + '</text>';
  }

  const linePath = points.map((p, i) =>
    (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(values[i]).toFixed(1)).join(' ');
  const areaPath = linePath + ' L' + x(points.length - 1).toFixed(1) + ' ' +
    (padT + innerH) + ' L' + x(0).toFixed(1) + ' ' + (padT + innerH) + ' Z';

  let dots = '', labels = '';
  points.forEach((p, i) => {
    dots += '<circle class="dot" cx="' + x(i).toFixed(1) + '" cy="' +
      y(values[i]).toFixed(1) + '" r="3.8"><title>' + esc(p.label) + ': ' +
      money(values[i]) + '</title></circle>';
    const show = points.length <= 14 || i % Math.ceil(points.length / 12) === 0;
    if (show) {
      labels += '<text class="axis-text" x="' + x(i).toFixed(1) + '" y="' +
        (H - 10) + '" text-anchor="middle">' + esc(p.label) + '</text>';
    }
  });

  const svg =
    '<svg class="chart" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" ' +
    'style="height:' + H + 'px">' +
    '<defs><linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">' +
    '<stop offset="0%" stop-color="#1d4ed8" stop-opacity=".22"/>' +
    '<stop offset="100%" stop-color="#1d4ed8" stop-opacity="0"/>' +
    '</linearGradient></defs>' +
    gridSvg +
    '<path class="area" d="' + areaPath + '"/>' +
    '<path class="line" d="' + linePath + '"/>' +
    dots + labels +
    '</svg>';
  return el('div', { html: svg });
}

/* -------------------------------------------------------- Chart: bars -- */
function barChart(points, options) {
  const opts = options || {};
  const H = opts.height || 230;
  const W = 760;
  const padL = 56, padR = 16, padT = 18, padB = 34;
  const innerW = W - padL - padR, innerH = H - padT - padB;

  if (!points.length) return emptyChart('No data yet');

  const values = points.map(p => Number(p.value) || 0);
  const max = niceMax(Math.max.apply(null, values));
  const slot = innerW / points.length;
  const bw = Math.min(slot * 0.62, 54);

  let gridSvg = '';
  for (let i = 0; i <= 4; i++) {
    const val = max / 4 * i;
    const yy = padT + innerH - (max ? (val / max) * innerH : 0);
    gridSvg += '<line class="grid-line" x1="' + padL + '" y1="' + yy + '" x2="' +
      (W - padR) + '" y2="' + yy + '"/>' +
      '<text class="axis-text" x="' + (padL - 8) + '" y="' + (yy + 3.5) +
      '" text-anchor="end">' + shortNum(val) + '</text>';
  }

  let bars = '';
  points.forEach((p, i) => {
    const v = values[i];
    const h = max ? (v / max) * innerH : 0;
    const bx = padL + slot * i + (slot - bw) / 2;
    const by = padT + innerH - h;
    bars += '<rect class="bar' + (opts.alt ? ' alt' : '') + '" x="' + bx.toFixed(1) +
      '" y="' + by.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' +
      Math.max(h, 1).toFixed(1) + '" rx="4"><title>' + esc(p.label) + ': ' +
      money(v) + '</title></rect>';
    if (points.length <= 12 && v > 0) {
      bars += '<text class="value-text" x="' + (bx + bw / 2).toFixed(1) + '" y="' +
        (by - 6).toFixed(1) + '" text-anchor="middle">' + shortNum(v) + '</text>';
    }
    const show = points.length <= 16 || i % Math.ceil(points.length / 14) === 0;
    if (show) {
      bars += '<text class="axis-text" x="' + (padL + slot * i + slot / 2).toFixed(1) +
        '" y="' + (H - 11) + '" text-anchor="middle">' +
        esc(truncate(p.label, 11)) + '</text>';
    }
  });

  return el('div', {
    html: '<svg class="chart" viewBox="0 0 ' + W + ' ' + H +
      '" preserveAspectRatio="none" style="height:' + H + 'px">' +
      gridSvg + bars + '</svg>'
  });
}

/* ------------------------------------------------ Chart: horizontal bars -- */
function hBarList(points, options) {
  const opts = options || {};
  if (!points.length) return emptyChart(opts.emptyText || 'No data yet');
  const max = Math.max.apply(null, points.map(p => Number(p.value) || 0)) || 1;
  const wrap = el('div', { class: 'hbar-list' });
  points.forEach(p => {
    const v = Number(p.value) || 0;
    wrap.appendChild(el('div', { class: 'hbar' }, [
      el('div', { class: 'hbar-name', text: p.label, title: p.label }),
      el('div', { class: 'hbar-val',
        text: opts.format === 'num' ? num(v) : money(v) }),
      el('div', { class: 'hbar-track' }, [
        el('div', { class: 'hbar-fill', style: 'width:' + (v / max * 100).toFixed(1) + '%' })
      ])
    ]));
  });
  return wrap;
}

/* ------------------------------------------------------- Chart: donut -- */
const DONUT_COLORS = ['#1d4ed8', '#059669', '#d97706', '#7c3aed', '#dc2626',
  '#0891b2', '#db2777', '#65a30d', '#ea580c', '#475569'];

function donutChart(points, options) {
  const opts = options || {};
  const data = points.filter(p => Number(p.value) > 0);
  if (!data.length) return emptyChart(opts.emptyText || 'No data yet');

  const total = data.reduce((s, p) => s + Number(p.value), 0);
  const size = 168, r = 68, cx = size / 2, cy = size / 2, sw = 26;
  const circ = 2 * Math.PI * r;
  let offset = 0, segs = '';

  data.forEach((p, i) => {
    const frac = Number(p.value) / total;
    const len = circ * frac;
    segs += '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" ' +
      'stroke="' + DONUT_COLORS[i % DONUT_COLORS.length] + '" stroke-width="' + sw +
      '" stroke-dasharray="' + len.toFixed(2) + ' ' + (circ - len).toFixed(2) + '" ' +
      'stroke-dashoffset="' + (-offset).toFixed(2) + '" ' +
      'transform="rotate(-90 ' + cx + ' ' + cy + ')"><title>' + esc(p.label) + ': ' +
      money(p.value) + ' (' + (frac * 100).toFixed(1) + '%)</title></circle>';
    offset += len;
  });

  const svg = '<svg viewBox="0 0 ' + size + ' ' + size + '" width="' + size +
    '" height="' + size + '">' + segs +
    '<text x="' + cx + '" y="' + (cy - 3) + '" text-anchor="middle" ' +
    'style="font-size:13px;font-weight:700;fill:#0f172a">' + shortNum(total) + '</text>' +
    '<text x="' + cx + '" y="' + (cy + 14) + '" text-anchor="middle" ' +
    'style="font-size:9.5px;fill:#64748b">' + esc(opts.centerLabel || 'TOTAL') +
    '</text></svg>';

  const legend = el('div', { class: 'donut-legend' });
  data.forEach((p, i) => {
    legend.appendChild(el('div', { class: 'legend-item' }, [
      el('span', { class: 'legend-dot',
        style: 'background:' + DONUT_COLORS[i % DONUT_COLORS.length] }),
      el('span', { text: truncate(p.label, 18), title: p.label }),
      el('span', { class: 'legend-val',
        text: ((Number(p.value) / total) * 100).toFixed(1) + '%' })
    ]));
  });

  return el('div', { class: 'donut-wrap' }, [el('div', { html: svg }), legend]);
}

function emptyChart(text) {
  return el('div', { class: 'table-empty' }, [
    el('div', { class: 'big', text: '📊' }),
    el('div', { text: text })
  ]);
}

function niceMax(v) {
  if (!v || v <= 0) return 10;
  const mag = Math.pow(10, Math.floor(Math.log10(v)));
  const n = v / mag;
  const step = n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10;
  return step * mag;
}

function shortNum(v) {
  const n = Number(v) || 0;
  const abs = Math.abs(n);
  if (abs >= 1e7) return (n / 1e7).toFixed(1).replace(/\.0$/, '') + 'Cr';
  if (abs >= 1e5) return (n / 1e5).toFixed(1).replace(/\.0$/, '') + 'L';
  if (abs >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, '') + 'K';
  return String(Math.round(n));
}

function truncate(s, n) {
  s = String(s === null || s === undefined ? '' : s);
  return s.length > n ? s.slice(0, n - 1) + '…' : s;
}

/* ------------------------------------------------------------- Sections -- */
function section(title, subtitle, bodyNode, headRight) {
  const head = el('div', { class: 'card-head' }, [
    el('div', {}, [
      el('h3', { text: title }),
      subtitle ? el('p', { class: 'muted', text: subtitle }) : null
    ])
  ]);
  if (headRight) head.appendChild(headRight);
  return el('div', { class: 'card' }, [
    head,
    el('div', { class: 'card-body' + (bodyNode && bodyNode.dataset &&
      bodyNode.dataset.tight ? ' tight' : '') }, bodyNode)
  ]);
}

function tableCard(title, subtitle, columns, rows, options) {
  const body = el('div', { class: 'card-body tight' }, dataTable(columns, rows, options));
  const head = el('div', { class: 'card-head' }, [
    el('div', {}, [
      el('h3', { text: title }),
      subtitle ? el('p', { class: 'muted', text: subtitle }) : null
    ])
  ]);
  if (options && options.headRight) head.appendChild(options.headRight);
  return el('div', { class: 'card' }, [head, body]);
}

function statStrip(items) {
  const strip = el('div', { class: 'stat-strip' });
  items.forEach(it => {
    strip.appendChild(el('div', {}, [
      el('div', { class: 's-label', text: it.label }),
      el('div', { class: 's-value', text: it.value,
        style: it.color ? 'color:' + it.color : null })
    ]));
  });
  return strip;
}
