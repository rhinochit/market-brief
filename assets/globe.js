// Draws the network globe and fills the side panel. `data` comes from the page; DOTS and EDGES from dots.js.
const canvas = document.getElementById('globe'), ctx = canvas.getContext('2d'), panel = document.getElementById('panel');
const proj = d3.geoOrthographic().clipAngle(90), path = d3.geoPath(proj, ctx);
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, MAX = 8;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const market = name => data.markets.find(m => m.name === name);
const sign = m => `${m.change >= 0 ? '+' : ''}${m.change.toFixed(2)}%`;
let zoom = 1, spin = !calm, selected = null, anim = 0, hits = [], opener = null;

// Events in the same city would sit on top of each other, so nudge later ones onto a ring.
const taken = data.markets.map(m => m.at);
data.events.forEach((e, i) => {
  e.kind = 'event'; e.rank = i + 1; e.at = [e.lon, e.lat];
  for (let k = 0; k < 24 && taken.some(t => d3.geoDistance(t, e.at) < .06); k++) {
    const angle = k * Math.PI / 4, far = 4 + 4 * Math.floor(k / 8);
    const lat = Math.max(-85, Math.min(85, e.lat + far * Math.sin(angle)));
    e.at = [e.lon + far * Math.cos(angle) / Math.cos(lat * Math.PI / 180), lat];
  }
  taken.push(e.at);
});
data.markets.forEach(m => m.kind = 'market');
proj.rotate([data.events.length ? -data.events[0].at[0] : -80, -20]);

const seen = p => { const r = proj.rotate(); return d3.geoDistance(p, [-r[0], -r[1]]) < 1.5; };
function line(a, b, style, width, dash = []) {
  ctx.strokeStyle = style; ctx.lineWidth = width; ctx.setLineDash(dash);
  ctx.beginPath(); path({type: 'LineString', coordinates: [a, b]}); ctx.stroke(); ctx.setLineDash([]);
}

function draw() {
  const size = canvas.clientWidth, dpr = devicePixelRatio || 1, px = Math.round(size * dpr);
  if (canvas.width !== px) canvas.width = canvas.height = px;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, size, size);
  proj.translate([size / 2, size / 2]).scale((size / 2 - 6) * zoom);
  const c = {fg: css('--fg'), bg: css('--card'), mut: css('--mut'), net: css('--mesh'), up: css('--up'),
             down: css('--down'), amber: css('--amber')};
  const cautionColor = e => e.severity === 'major' ? c.down : c.amber;

  const points = DOTS.map(p => seen(p) ? proj(p) : null);
  ctx.strokeStyle = ctx.fillStyle = c.net; ctx.lineWidth = .7; ctx.globalAlpha = .6; ctx.beginPath();
  for (const [a, b] of EDGES) if (points[a] && points[b]) { ctx.moveTo(...points[a]); ctx.lineTo(...points[b]); }
  ctx.stroke(); ctx.globalAlpha = 1; ctx.beginPath();
  const dot = Math.min(2.6, 1.1 * Math.sqrt(zoom));
  for (const p of points) if (p) { ctx.moveTo(p[0] + dot, p[1]); ctx.arc(p[0], p[1], dot, 0, 7); }
  ctx.fill();

  for (const l of data.links) line(market(l.from).at, market(l.to).at, c.mut, l.r * 3);
  data.events.forEach(e => {
    for (const l of e.links) line(e.at, data.events[l.to].at, c.fg, 1.4);
    if (e.severity !== 'none' || e === selected)
      for (const m of e.affected) if (market(m)) line(e.at, market(m).at, e.severity === 'none' ? c.fg : cautionColor(e), 1.6, [6, 5]);
  });

  hits = [];
  for (const n of [...data.events].reverse().concat(data.markets)) {
    if (!seen(n.at)) continue;
    const [x, y] = proj(n.at);
    if (x < 0 || y < 0 || x > size || y > size) continue;
    const caution = n.kind === 'event' && n.severity !== 'none';
    const r = n.kind === 'market' ? 8 : caution ? (n.severity === 'major' ? 13 : 10) : 5;
    const fill = n.kind === 'market' ? (n.change >= 0 ? c.up : c.down) : caution ? cautionColor(n) : c.fg;
    ctx.fillStyle = fill; ctx.strokeStyle = c.bg; ctx.lineWidth = 4; ctx.beginPath();
    if (caution) { ctx.moveTo(x, y - r); ctx.lineTo(x + r, y + r * .8); ctx.lineTo(x - r, y + r * .8); ctx.closePath(); }
    else ctx.arc(x, y, r, 0, 7);
    ctx.stroke(); ctx.fill();
    if (caution) { ctx.fillStyle = c.bg; ctx.font = `700 ${r * 1.2}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.fillText('!', x, y + r * .62); }
    if (n === selected) { ctx.strokeStyle = c.fg; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, r + 6, 0, 7); ctx.stroke(); }
    hits.push({n, x, y, r});
  }

  // Labels: most important first, skipping any that would overlap.
  const weight = n => n === selected ? 0 : n.kind === 'market' ? 2 : n.severity === 'major' ? 1 : 2 + n.rank;
  const boxes = hits.map(h => [h.x - h.r, h.y - h.r, h.x + h.r, h.y + h.r]);
  ctx.font = '600 14px -apple-system, "Segoe UI", Roboto, sans-serif'; ctx.textAlign = 'left';
  for (const {n, x, y, r} of [...hits].sort((a, b) => weight(a.n) - weight(b.n))) {
    if (n.kind === 'event' && n.severity !== 'major' && n !== selected && zoom < (n.severity === 'watch' ? 1.5 : 2)) continue;
    const full = n.kind === 'market' ? `${n.name} ${sign(n)}` : `${n.rank}. ${n.headline}`;
    const text = full.length > 36 ? full.slice(0, 35) + '…' : full, w = ctx.measureText(text).width;
    for (const [tx, ty] of [[x + r + 6, y + 5], [x - r - 6 - w, y + 5], [x - w / 2, y - r - 8], [x - w / 2, y + r + 18]]) {
      const box = [tx, ty - 13, tx + w, ty + 4];
      if (box[0] < 0 || box[2] > size || box[1] < 0 || box[3] > size) continue;
      if (boxes.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) continue;
      boxes.push(box);
      ctx.lineWidth = 4; ctx.strokeStyle = c.bg; ctx.strokeText(text, tx, ty); ctx.fillStyle = c.fg; ctx.fillText(text, tx, ty);
      break;
    }
  }
}

function stop() { spin = false; anim++; }
function setZoom(z) { zoom = Math.max(1, Math.min(MAX, z)); draw(); }
function turn(dx, dy) { const r = proj.rotate(); proj.rotate([r[0] + dx, Math.max(-85, Math.min(85, r[1] - dy))]); draw(); }
function fly(at, target) {
  stop();
  const id = anim, r = proj.rotate(), from = [-r[0], -r[1]], way = d3.geoInterpolate(from, at), z0 = zoom, t0 = performance.now();
  (function step(now) {
    if (id !== anim) return;
    const t = calm ? 1 : Math.max(0, Math.min(1, (now - t0) / 700)), k = t * t * (3 - 2 * t), p = t === 1 ? at : way(k);
    proj.rotate([-p[0], -p[1]]); zoom = z0 + (target - z0) * k; draw();
    if (t < 1) requestAnimationFrame(step);
  })(t0);
}

// ---------- side panel: textContent only, because headlines are untrusted ----------
function add(tag, text, parent = panel) { const el = document.createElement(tag); el.textContent = text; parent.append(el); return el; }
function pick(node, text, parent) { const b = add('button', text, parent); b.className = 'link'; b.onclick = () => open(node); }
function list(title, items, fill) {
  if (!items.length) return;
  add('h4', title); const ul = add('ul', '');
  for (const i of items) fill(i, add('li', '', ul));
}
function open(node, from) {
  if (from) opener = from;
  selected = node; panel.textContent = '';
  const close = add('button', '✕ Close'); close.className = 'close'; close.onclick = shut;
  if (node.kind === 'market') {
    add('h3', `${node.name}: ${node.index}`).tabIndex = -1;
    add('p', `${Math.round(node.level).toLocaleString('en-US')} (${sign(node)}) on ${node.day}, ${node.open ? 'open now' : 'closed'}. A normal day is about ±${node.normal}%.`);
    list('Compared with other markets on the same day', node.partners, (p, li) => {
      pick(market(p.name), p.name, li); li.append(`: they ${p.words}`);
    });
    list('Headlines affecting it', data.events.filter(e => e.affected.includes(node.name)), (e, li) => pick(e, `${e.rank}. ${e.headline}`, li));
  } else {
    add('h3', `${node.rank}. ${node.headline}`).tabIndex = -1;
    add('p', `${node.severity === 'none' ? '' : `⚠ ${node.severity === 'major' ? 'Major' : 'Watch'} · `}${node.region} · Impact ${node.impact} out of 5`).className = 'mut';
    add('p', node.summary);
    add('h4', 'What it could mean for India'); add('p', node.india_effect);
    add('h4', 'Why it matters'); add('p', node.why_it_matters);
    add('h4', 'How it spreads'); add('p', node.how_it_spreads);
    list('Markets it may affect', node.affected, (m, li) => market(m) ? pick(market(m), m, li) : li.append(m));
    const back = data.events.flatMap(e => e.links.filter(l => data.events[l.to] === node).map(l => ({e, reason: l.reason})));
    const links = node.links.map(l => ({e: data.events[l.to], reason: l.reason}));
    list('Linked headlines', links.concat(back.filter(b => !links.some(l => l.e === b.e))), (l, li) => {
      pick(l.e, `${l.e.rank}. ${l.e.headline}`, li); li.append(` ${l.reason}`);
    });
    list('Sources', node.sources, (s, li) => { const a = add('a', `${s.source}: ${s.title}`, li); a.href = s.link; a.rel = 'noreferrer'; a.target = '_blank'; });
  }
  fly(node.at, Math.max(zoom, 2.5));
  panel.scrollTop = 0; panel.querySelector('h3').focus({preventScroll: true});
  if (from) document.getElementById('world').scrollIntoView({behavior: calm ? 'auto' : 'smooth'});
}
const hint = panel.textContent;
function shut() {
  if (!selected) return;
  const at = selected.at; selected = null; panel.textContent = ''; add('p', hint).className = 'mut';
  fly(at, 1); (opener || canvas).focus({preventScroll: !opener}); opener = null;
}

// ---------- controls ----------
const fingers = new Map();
let moved = 0, gap = 0;
const spread = () => { const [a, b] = [...fingers.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
canvas.onpointerdown = e => {
  stop(); canvas.setPointerCapture(e.pointerId); fingers.set(e.pointerId, [e.clientX, e.clientY]);
  if (fingers.size === 1) moved = 0; else { moved = 99; if (fingers.size === 2) gap = spread(); }
};
canvas.onpointermove = e => {
  const last = fingers.get(e.pointerId);
  if (!last) return;
  fingers.set(e.pointerId, [e.clientX, e.clientY]);
  if (fingers.size === 2) { const g = spread(); if (gap) setZoom(zoom * g / gap); gap = g; return; }
  const dx = e.clientX - last[0], dy = e.clientY - last[1];
  moved += Math.abs(dx) + Math.abs(dy); turn(dx / 4 / zoom, dy / 4 / zoom);
};
canvas.onpointerup = e => {
  const tap = fingers.delete(e.pointerId) && moved < 6;
  if (!tap) return;
  const box = canvas.getBoundingClientRect(), away = h => Math.hypot(h.x - e.clientX + box.left, h.y - e.clientY + box.top);
  const hit = hits.filter(h => away(h) < Math.max(h.r + 4, 16)).sort((a, b) => away(a) - away(b))[0];
  if (hit) { opener = null; open(hit.n); }
};
canvas.onpointercancel = e => fingers.delete(e.pointerId);
// Only after the globe has been clicked, so it never blocks page scrolling.
canvas.addEventListener('wheel', e => {
  if (document.activeElement !== canvas) return;
  e.preventDefault(); stop(); setZoom(zoom * Math.exp(-e.deltaY / 500));
}, {passive: false});
canvas.onkeydown = e => {
  const d = {ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, -10], ArrowDown: [0, 10]}[e.key];
  if (d) { stop(); turn(d[0] / zoom, d[1] / zoom); }
  else if (!e.ctrlKey && !e.metaKey && '+='.includes(e.key)) { stop(); setZoom(zoom * 1.5); }
  else if (!e.ctrlKey && !e.metaKey && e.key === '-') { stop(); setZoom(zoom / 1.5); }
  else return;
  e.preventDefault();
};
document.getElementById('in').onclick = () => { stop(); setZoom(zoom * 1.5); };
document.getElementById('out').onclick = () => { stop(); setZoom(zoom / 1.5); };
document.getElementById('reset').onclick = () => { const r = proj.rotate(); fly([-r[0], 20], 1); };
document.querySelectorAll('[data-event]').forEach(b => b.onclick = () => open(data.events[b.dataset.event], b));
document.querySelectorAll('[data-market]').forEach(b => b.onclick = () => open(market(b.dataset.market), b));
addEventListener('keydown', e => { if (e.key === 'Escape') shut(); });
addEventListener('resize', draw);
draw();
(function tick() { if (spin) { turn(.05, 0); requestAnimationFrame(tick); } })();
