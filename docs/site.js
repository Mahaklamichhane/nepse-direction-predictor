{
const $ = id => document.getElementById(id), DATA = window.NEPSE_DATA, E = window.Engine, [LR, RF] = E.MODELS;
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const pct = (v, n = 1) => v == null ? 'none' : (v * 100).toFixed(n) + '%', num = (v, n = 2) => v == null ? 'none' : v.toLocaleString('en-US', { minimumFractionDigits: n, maximumFractionDigits: n });
const day = d => new Date(d * 864e5).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }), iso = d => new Date(d * 864e5).toISOString().slice(0, 10);
const pts = v => (v > 0 ? '+' : '') + (v * 100).toFixed(1);
const C = { blue: '#3987e5', amber: '#c98500', violet: '#9085e9', grey: '#5c7087', up: '#1fae74', down: '#e5575c' };
const KEY = 'nepse-uploads'; let mine = {};
try { mine = JSON.parse(localStorage.getItem(KEY)) || {}; } catch { mine = {}; }
const all = () => ({ ...DATA, ...mine }), list = () => Object.keys(all());
let sym = 'NEPSE', span = 245;

function plot(id, traces, extra = {}) {
  if (!window.Plotly) { $(id).textContent = 'Charts need an internet connection to load.'; return; }
  const ax = { gridcolor: '#222c38', zerolinecolor: '#3a4756', automargin: true, fixedrange: true };
  Plotly.react(id, traces, { margin: { l: 8, r: 12, t: 12, b: 8 }, paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font: { color: '#9fadbd', family: 'IBM Plex Sans, sans-serif', size: 13 }, hovermode: 'x unified', hoverlabel: { bgcolor: '#1a222d', bordercolor: '#34414f', font: { color: '#e6edf3' } }, showlegend: false, legend: { orientation: 'h', y: 1.12, x: 0 }, dragmode: false, ...extra, xaxis: { ...ax, showgrid: false, ...extra.xaxis }, yaxis: { ...ax, ...extra.yaxis } }, { displayModeBar: false });
  Plotly.Plots.resize(id);
}
const line = (x, y, name, color, width = 2, f = ',.2f') => ({ type: 'scatter', mode: 'lines', x, y, name, line: { color, width }, hovertemplate: `%{y:${f}}` });
const mean = (a, n) => { let s = 0; return a.map((v, i) => { s += v; if (i >= n) s -= a[i - n]; return i >= n - 1 ? s / n : null; }); };
const chosen = r => r.scores[LR][0] > r.scores[RF][0] ? LR : RF;

function chips() {
  const q = $('find').value.trim().toLowerCase(), a = all(), hit = list().filter(s => (s + ' ' + a[s].name).toLowerCase().includes(q));
  $('chips').innerHTML = hit.map(s => `<button type="button" data-s="${esc(s)}" aria-pressed="${s === sym}">${esc(s)} <span class="dim">${esc(a[s].name)}</span></button>`).join('') || '<span class="dim">No match. You can add a company on the Upload data page.</span>';
  return hit;
}
function home(p, r) {
  const n = p.c.length, move = n > 1 ? p.c[n - 1] / p.c[n - 2] - 1 : 0, cls = move > 0 ? 'up' : 'down', arrow = move > 0 ? '▲' : move < 0 ? '▼' : '●';
  const ten = p.c.slice(-10).map((c, i, a) => c > (i ? a[i - 1] : p.c[n - 11])), ups = ten.filter(Boolean).length;
  let first, say = '';
  if (r.error) first = `<div class="card"><div class="k">Prediction</div><p>${esc(r.error)}</p></div>`;
  else {
    const m = chosen(r), q = r.next[m], up = q > .5, v = r.verdict[m], other = m === LR ? RF : LR;
    first = `<div class="card"><div class="k">Prediction for the trading day after ${day(p.d[n - 1])}</div><div class="big ${up ? 'up' : 'down'}">${up ? '▲ UP' : '▼ NOT UP'}</div><div class="bar"><i style="width:${q * 100}%"></i></div><b>UP ${pct(q, 0)}</b> <span class="dim">· NOT UP ${pct(1 - q, 0)}</span><p class="dim">From ${m.toLowerCase()}, the more accurate model on past data. ${other} says ${pct(r.next[other], 0)} for UP.</p></div>`;
    say = `<div class="say ${v.status}"><b>${{ loses: 'This model does not beat the simple baselines.', unclear: 'Slightly ahead of the baselines, but the gap could be luck.', beats: 'Ahead of both baselines on past data.' }[v.status]}</b> On ${r.n.toLocaleString()} past days it had not seen, it was right ${pct(r.scores[m][0])} of the time. The rule "${v.rival.toLowerCase()}" was right ${pct(r.scores[v.rival][0])}.</div>`;
  }
  $('p-home').innerHTML = `<h2>${esc(p.name)}</h2>${sym in mine ? '<p class="dim">Using the data you uploaded.</p>' : ''}<div class="grid lead">${first}<div class="card"><h3>Closing price, last 12 months</h3><div class="plot" id="g-home" style="height:250px"></div></div></div>${say}
  <div class="grid"><div class="card"><div class="k">Latest close</div><div class="v">${num(p.c[n - 1])}</div><span class="${cls}">${arrow} ${pts(move)}%</span> <span class="dim">from the day before</span></div>
  <div class="card"><div class="k">Last data date</div><div class="v">${day(p.d[n - 1])}</div><span class="dim">${n.toLocaleString()} days, since ${day(p.d[0])}</span></div>
  <div class="card"><div class="k">Last ${ten.length} trading days</div><div class="v">${ups} up, ${ten.length - ups} not up</div><div class="strip">${ten.map(u => `<i class="${u ? '' : 'n'}">${u ? '▲' : '▼'}</i>`).join('')}</div></div></div>`;
  const y = p.c.slice(-245);
  plot('g-home', [{ ...line(p.d.slice(-245).map(iso), y, 'Close', C.blue) }]);
}
function charts(p) {
  document.querySelector('.who').textContent = p.name;
  $('spans').innerHTML = [['3 months', 62], ['6 months', 125], ['1 year', 245], ['5 years', 1225], ['All', 1e6]].map(([t, n]) => `<button type="button" data-n="${n}" ${n === span ? 'style="background:#1d3c63;border-color:#3987e5"' : ''} aria-pressed="${n === span}">${t}</button>`).join('');
  const cut = a => a.slice(-span), x = cut(p.d).map(iso);
  plot('g-price', [line(x, cut(p.c), 'Close', C.blue), line(x, cut(mean(p.c, 20)), '20-day average', C.amber, 1.5), line(x, cut(mean(p.c, 50)), '50-day average', C.violet, 1.5)], { showlegend: true });
  $('vname').textContent = sym === 'NEPSE' ? 'Turnover, in rupees' : 'Volume, in shares';
  plot('g-vol', [{ type: 'bar', x, y: cut(p.v), marker: { color: C.grey }, hovertemplate: '%{y:,.0f}<extra></extra>' }]);
  plot('g-rsi', [line(x, cut(E.rsi(p.c)).map(v => Number.isFinite(v) ? v : null), 'RSI', C.blue, 1.6, '.0f')], { yaxis: { range: [0, 100], tickvals: [0, 30, 50, 70, 100] }, shapes: [30, 70].map(v => ({ type: 'line', xref: 'paper', x0: 0, x1: 1, y0: v, y1: v, line: { color: '#6b7a8b', width: 1, dash: 'dot' } })) });
  const ends = new Map(); p.d.forEach((d, i) => ends.set(iso(d).slice(0, 7), p.c[i]));
  const m = [...ends].slice(-25), r = m.slice(1).map(([k, c], i) => [k + '-01', c / m[i][1] - 1]);
  plot('g-month', [{ type: 'bar', x: r.map(a => a[0]), y: r.map(a => a[1]), marker: { color: r.map(a => a[1] > 0 ? C.up : C.down) }, hovertemplate: '%{y:+.1%}<extra></extra>' }], { yaxis: { tickformat: '+.0%' }, xaxis: { hoverformat: '%b %Y' } });
  const moves = cut(p.c.map((c, i) => i ? c / p.c[i - 1] - 1 : NaN)).filter(v => Math.abs(v) <= .155), bins = Array(33).fill(0); moves.forEach(v => bins[Math.round(v * 100) + 16]++);
  const reach = Math.max(4, ...moves.map(v => Math.round(Math.abs(v) * 100))) + .6;
  plot('g-hist', [{ type: 'bar', x: bins.map((_, i) => i - 16), y: bins.map(v => v / moves.length), marker: { color: bins.map((_, i) => i > 16 ? C.up : i < 16 ? C.down : C.grey) }, hovertemplate: '%{y:.1%} of days<extra></extra>' }], { yaxis: { tickformat: '.0%' }, xaxis: { ticksuffix: '%', dtick: 2, tick0: 0, range: [-reach, reach] } });
  $('quality').innerHTML = p.quality.map(q => `<li>${esc(q)}</li>`).join('');
  $('recent').innerHTML = '<tr><th>Date</th><th>Open</th><th>High</th><th>Low</th><th>Close</th><th>Volume</th></tr>' + p.d.map((_, i) => i).slice(-20).reverse().map(i => `<tr><td>${iso(p.d[i])}</td>${['o', 'h', 'l', 'c'].map(k => `<td>${num(p[k][i])}</td>`).join('')}<td>${num(p.v[i], 0)}</td></tr>`).join('');
}
function accuracy(p, r) {
  const box = $('p-accuracy');
  if (r.error) { box.innerHTML = `<h2>${esc(p.name)}</h2><div class="say">${esc(r.error)}</div>`; return; }
  const says = E.MODELS.map(m => { const v = r.verdict[m]; return `<div class="say ${v.status}"><b>${m} ${{ loses: 'does not beat the baselines.', unclear: 'is slightly ahead, but it could be luck.', beats: 'beats both baselines on past data.' }[v.status]}</b> ${pts(v.edge)} points against "${v.rival.toLowerCase()}" (likely range ${pts(v.low)} to ${pts(v.high)}).</div>`; }).join('');
  box.innerHTML = `<h2>${esc(p.name)}: how accurate is it?</h2><p class="dim">Tested on ${r.n.toLocaleString()} days, ${day(r.from)} to ${day(r.to)}. The models only ever learned from earlier days.</p>${says}
  <div class="grid two"><div class="card"><h3>Days predicted correctly</h3>${E.METHODS.map((m, i) => `<div class="h ${i < 2 ? 'm' : ''}">${m}<span><i style="width:${r.scores[m][0] * 100}%"></i></span><b>${pct(r.scores[m][0])}</b></div>`).join('')}<small>Models in blue, simple baselines in grey.</small></div>
  <div class="card"><h3>Accuracy over time</h3><div class="plot" id="g-roll" style="height:270px"></div><small>Each point covers the previous 120 tested days.</small></div></div>
  <div class="card scroll"><table><tr><th>Method</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>Said UP</th></tr>${E.METHODS.map(m => `<tr><td>${m}</td>${r.scores[m].map(v => `<td>${pct(v)}</td>`).join('')}</tr>`).join('')}</table></div>
  <h2 style="margin-top:36px">Confusion matrices</h2><p class="dim">Blue cells are correct answers.</p><div class="grid two">${E.METHODS.map(m => { const c = r.cm[m]; return `<div class="card"><h3>${m}</h3><table class="cm"><tr><th></th><th>Said UP</th><th>Said NOT UP</th></tr><tr><th>Was UP</th><td class="ok">${c[0]}</td><td>${c[1]}</td></tr><tr><th>Was NOT UP</th><td>${c[2]}</td><td class="ok">${c[3]}</td></tr></table></div>`; }).join('')}</div>`;
  const x = r.roll.d.map(iso), rival = r.verdict[RF].rival;
  plot('g-roll', [line(x, r.roll[rival], 'Best baseline', '#8c9bab', 1.6, '.1%'), line(x, r.roll[LR], LR, C.amber, 1.8, '.1%'), line(x, r.roll[RF], RF, C.blue, 2, '.1%')], { showlegend: true, legend: { orientation: 'h', y: 1.2, x: 0 }, yaxis: { tickformat: '.0%' } });
}
function compare() {
  const a = all(), ok = list().filter(s => !a[s].res.error), tests = ok.flatMap(s => E.MODELS.map(m => a[s].res.verdict[m].status)), wins = tests.filter(t => t === 'beats').length;
  $('cmpsay').textContent = `${wins} of ${tests.length} tests clearly beat the better baseline. ${tests.filter(t => t === 'loses').length} did no better than it, and ${tests.filter(t => t === 'unclear').length} were ahead by an amount that could be luck.`;
  const y = [...ok].reverse(); $('g-edge').style.height = 110 + 62 * y.length + 'px';
  plot('g-edge', [[LR, C.amber], [RF, C.blue]].map(([m, color]) => { const v = y.map(s => a[s].res.verdict[m]); return { type: 'bar', orientation: 'h', name: m, y, x: v.map(k => k.edge * 100), marker: { color }, error_x: { type: 'data', array: v.map(k => (k.high - k.edge) * 100), color: '#b9c4cf', thickness: 1.2, width: 3 }, hovertemplate: '%{x:+.1f} points' }; }), { showlegend: true, legend: { orientation: 'h', y: 1.02, yanchor: 'bottom', x: 0 }, hovermode: 'closest', bargap: .35, xaxis: { showgrid: true }, yaxis: { type: 'category' } });
  $('cmp').innerHTML = '<tr><th>Company</th><th>Next day</th><th>Chance of UP</th><th>Logistic</th><th>Forest</th><th>Best baseline</th></tr>' + ok.map(s => { const r = a[s].res, m = chosen(r), q = r.next[m]; return `<tr><td><b>${esc(s)}</b></td><td class="nw ${q > .5 ? 'up' : 'down'}">${q > .5 ? '▲ UP' : '▼ NOT UP'}</td><td>${pct(q, 0)}</td><td>${pct(r.scores[LR][0])}</td><td>${pct(r.scores[RF][0])}</td><td>${pct(r.scores[r.verdict[m].rival][0])}</td></tr>`; }).join('');
}
function intro() {
  const p = DATA.NEPSE, r = p.res, step = 12, v = p.c.filter((_, i) => i % step === 0), top = Math.max(...v), W = 1200, H = 400;
  const xy = v.map((c, i) => `${(i / (v.length - 1) * W).toFixed(1)},${(H - 6 - c / top * (H - 60)).toFixed(1)}`).join(' ');
  $('art').innerHTML = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="NEPSE index from ${day(p.d[0])} to ${day(p.d.at(-1))}"><defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#1f6b52"/><stop offset="1" stop-color="#0f2a26"/></linearGradient></defs><polygon points="0,${H} ${xy} ${W},${H}" fill="url(#fade)"/><polyline points="${xy}" fill="none" stroke="#2fbf82" stroke-width="2.5" vector-effect="non-scaling-stroke"/></svg>`;
  const peak = p.c.indexOf(Math.max(...p.c)), ups = p.c.filter((c, i) => i && c > p.c[i - 1]).length / (p.c.length - 1);
  $('record').textContent = `${num(p.c[peak])} on ${day(p.d[peak])}`; $('upshare').textContent = pct(ups, 0);
  const total = Object.values(DATA).reduce((s, x) => s + x.d.length, 0), m = chosen(r);
  $('facts').innerHTML = [['NEPSE index, ' + day(p.d.at(-1)), num(p.c.at(-1)), 'Chart above: the index since ' + day(p.d[0])], ['Real price records', total.toLocaleString(), `${Object.keys(DATA).length - 1} ${Object.keys(DATA).length === 2 ? 'company' : 'companies'} and the index`], ['Best model on the index', pct(r.scores[m][0]), `The best simple guess gets ${pct(r.scores[r.verdict[m].rival][0])}`]].map(f => `<div class="card"><div class="k">${f[0]}</div><div class="v">${f[1]}</div><span class="dim">${f[2]}</span></div>`).join('');
  $('asof').textContent = `Prices saved up to ${day(p.d.at(-1))}.`;
}
const pages = ['intro', 'home', 'charts', 'accuracy', 'compare', 'upload', 'about'];
let page = '';
function draw() {
  const p = all()[sym]; chips();
  ({ home: () => home(p, p.res), charts: () => charts(p), accuracy: () => accuracy(p, p.res), compare })[page]?.();
}
function show() {
  const next = location.hash.slice(1), old = page; page = pages.includes(next) ? next : 'intro';
  pages.forEach(x => $('p-' + x).hidden = x !== page); $('picker').hidden = !['home', 'charts', 'accuracy'].includes(page);
  document.querySelectorAll('#nav a').forEach(a => a.hash === '#' + page ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  draw(); if (old) scrollTo(0, 0);
}
function options() { $('which').innerHTML = list().map(s => `<option value="${esc(s)}">${esc(s)} · ${esc(all()[s].name)}</option>`).join('') + '<option value="">A new company</option>'; }
function keep() { try { localStorage.setItem(KEY, JSON.stringify(mine)); return true; } catch { return false; } }

$('chips').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { sym = b.dataset.s; $('find').value = ''; draw(); } });
$('find').addEventListener('input', chips);
$('find').addEventListener('keydown', e => { if (e.key === 'Enter') { const h = chips(); if (h.length) { sym = h[0]; $('find').value = ''; draw(); } } });
$('spans').addEventListener('click', e => { if (e.target.dataset.n) { span = +e.target.dataset.n; charts(all()[sym]); } });
$('which').addEventListener('change', () => $('freshbox').hidden = $('which').value !== '');
$('form').addEventListener('submit', async e => {
  e.preventDefault(); const out = $('result'), file = $('file').files[0], s = $('which').value || $('fresh').value.trim().toUpperCase();
  const fail = t => out.innerHTML = `<div class="say bad"><b>This file was not used.</b> ${esc(t)}</div>`;
  if (!file) return fail('Choose a CSV file first.');
  if (!/^[A-Z0-9]{2,12}$/.test(s)) return fail('Type the company symbol using 2 to 12 letters or numbers, for example HRL.');
  if (file.size > 1e7) return fail('The file is larger than 10 MB.');
  $('go').disabled = true;
  try {
    const base = all()[s], { prices, notes } = E.merge(base, E.readCsv(await file.text()), s);
    out.innerHTML = '<div class="say">Training both models on the new data. This takes a few seconds.</div>';
    await new Promise(r => setTimeout(r, 60));
    const res = E.evaluate(prices); delete res.probabilities;
    mine[s] = { name: base ? base.name : 'Uploaded data', ...prices, quality: E.quality(prices), res }; sym = s;
    const saved = keep(); options(); $('which').value = s; $('freshbox').hidden = true;
    out.innerHTML = `<div class="say good"><b>${esc(s)} is updated and retrained.</b></div><div class="card"><ul>${[...notes, ...mine[s].quality, ...(saved ? [] : ['This browser could not store the upload, so it will be gone when you close the page.'])].map(n => `<li>${esc(n)}</li>`).join('')}</ul><div class="row"><a class="btn main" href="#home">See the prediction</a><a class="btn" href="#accuracy">See the accuracy</a><button type="button" id="undo">Remove my upload</button></div></div>`;
    $('undo').onclick = () => { delete mine[s]; keep(); if (!all()[sym]) sym = 'NEPSE'; options(); out.innerHTML = '<div class="say">Your upload was removed.</div>'; };
  } catch (err) { fail(err.message); } finally { $('go').disabled = false; }
});
$('learn').addEventListener('click', e => { e.preventDefault(); $('basics').scrollIntoView(); });
let wide = innerWidth; addEventListener('resize', () => { if (innerWidth !== wide) { wide = innerWidth; draw(); } });
addEventListener('hashchange', show); intro(); options(); show();
}
