/* The same features, models and walk-forward test as src/model.py, running in the visitor's browser.
   Used when someone uploads a CSV. Every feature on day t uses only day t and earlier. */
(function (root) {
  const LR = 'Logistic regression', RF = 'Random forest', COMMON = 'Always most common class', SAME = 'Same direction as yesterday';
  const MODELS = [LR, RF], BASE = [COMMON, SAME], METHODS = [...MODELS, ...BASE], big = (d, m) => Math.abs(m) > (d >= 20563 ? 0.155 : 0.11), FOLDS = 12, MIN = 300;

  function roll(a, i, n, min) {            // mean and sample deviation of the last n values
    let s = 0, k = 0;
    if (i - n + 1 < 0 && min === n) return [NaN, NaN];
    for (let j = Math.max(0, i - n + 1); j <= i; j++) if (!Number.isNaN(a[j])) { s += a[j]; k++; }
    if (k < min) return [NaN, NaN];
    const m = s / k; let q = 0;
    for (let j = Math.max(0, i - n + 1); j <= i; j++) if (!Number.isNaN(a[j])) q += (a[j] - m) * (a[j] - m);
    return [m, Math.sqrt(q / (k - 1))];
  }
  function rsi(c, n = 14) {
    const out = c.map(() => NaN); let g = 0, l = 0;
    for (let i = 1; i < c.length; i++) {
      const x = c[i] - c[i - 1], up = Math.max(x, 0), dn = Math.max(-x, 0);
      if (i === 1) { g = up; l = dn; } else { g += (up - g) / n; l += (dn - l) / n; }
      if (i >= n) out[i] = g + l > 0 ? 100 * g / (g + l) : 50;
    }
    return out;
  }
  function features(p) {
    const n = p.c.length, raw = p.c.map((x, i) => i ? x / p.c[i - 1] - 1 : NaN), s = [100];
    for (let i = 1; i < n; i++) s[i] = s[i - 1] * (1 + (big(p.d[i], raw[i]) ? 0 : raw[i]));
    const r = s.map((x, i) => i ? x / s[i - 1] - 1 : NaN), v = p.v.map(x => x > 0 ? x : NaN), R = rsi(s);
    const back = (i, k) => i >= k ? s[i] / s[i - k] - 1 : NaN, X = [], y = [];
    for (let i = 0; i < n; i++) {
      X.push([r[i], i ? r[i - 1] : NaN, back(i, 5), back(i, 20), ...[5, 20, 50].map(k => s[i] / roll(s, i, k, k)[0] - 1),
        roll(r, i, 5, 5)[1], roll(r, i, 20, 20)[1], i ? Math.log(v[i] / v[i - 1]) : NaN, Math.log(v[i] / roll(v, i, 20, 15)[0]), R[i]]);
      const next = i < n - 1 ? raw[i + 1] : NaN;
      y.push(Number.isNaN(next) || big(p.d[i + 1], next) ? NaN : +(next > 0));
    }
    return { X, y, rsi: R };
  }

  function fitLogistic(X, y) {
    const n = X.length, k = X[0].length, mean = Array(k).fill(0), sd = Array(k).fill(0);
    X.forEach(x => x.forEach((a, j) => mean[j] += a / n));
    X.forEach(x => x.forEach((a, j) => sd[j] += (a - mean[j]) ** 2 / n));
    sd.forEach((a, j) => sd[j] = Math.sqrt(a) || 1);
    const scale = x => [1, ...x.map((a, j) => (a - mean[j]) / sd[j])], Z = X.map(scale), K = k + 1, w = Array(K).fill(0);
    const prob = z => 1 / (1 + Math.exp(-z.reduce((s, a, j) => s + a * w[j], 0)));
    for (let step = 0; step < 12; step++) {          // Newton's method, same penalty as Python
      const A = Array.from({ length: K }, () => Array(K + 1).fill(0));
      Z.forEach((z, i) => {
        const p = prob(z), q = p * (1 - p);
        for (let a = 0; a < K; a++) { A[a][K] += z[a] * (y[i] - p); for (let b = 0; b < K; b++) A[a][b] += q * z[a] * z[b]; }
      });
      for (let a = 1; a < K; a++) { A[a][a] += 10; A[a][K] -= 10 * w[a]; }
      for (let a = 0; a < K; a++) {
        let t = a; for (let b = a + 1; b < K; b++) if (Math.abs(A[b][a]) > Math.abs(A[t][a])) t = b;
        [A[a], A[t]] = [A[t], A[a]];
        for (let b = 0; b < K; b++) if (b !== a) { const f = A[b][a] / A[a][a]; for (let c = a; c <= K; c++) A[b][c] -= f * A[a][c]; }
      }
      let size = 0; for (let a = 0; a < K; a++) { const d = A[a][K] / A[a][a]; w[a] += d; size += Math.abs(d); }
      if (size < 1e-9) break;
    }
    return x => prob(scale(x));
  }

  function fitForest(X, y, trees = 200, depth = 5, leaf = 25, tries = 3) {
    let seed = 42; const rnd = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    const n = X.length, k = X[0].length, B = 64, cuts = [], bins = [];
    for (let j = 0; j < k; j++) {                    // cut points come from the training days only
      const s = X.map(x => x[j]).sort((a, b) => a - b), c = [];
      for (let b = 1; b < B; b++) c.push(s[Math.floor(b * n / B)]);
      cuts.push(c);
      bins.push(Uint8Array.from(X, x => { let lo = 0, hi = B - 1; while (lo < hi) { const m = lo + hi >> 1; x[j] <= c[m] ? hi = m : lo = m + 1; } return lo; }));
    }
    function grow(rows, level) {
      const m = rows.length; let up = 0; for (const i of rows) up += y[i];
      const node = { p: up / m };
      if (level >= depth || m < 2 * leaf || !up || up === m) return node;
      const pool = [...Array(k).keys()]; let best = up * up / m + (m - up) ** 2 / m + 1e-9;
      for (let t = 0; t < tries; t++) {
        const j = pool.splice(Math.floor(rnd() * pool.length), 1)[0], N = new Int32Array(B), U = new Int32Array(B), b = bins[j];
        for (const i of rows) { N[b[i]]++; U[b[i]] += y[i]; }
        for (let c = 0, nl = 0, ul = 0; c < B - 1; c++) {
          nl += N[c]; ul += U[c]; const nr = m - nl, ur = up - ul;
          if (nl < leaf || nr < leaf) continue;
          const g = (ul * ul + (nl - ul) ** 2) / nl + (ur * ur + (nr - ur) ** 2) / nr;
          if (g > best) { best = g; node.j = j; node.b = c; }
        }
      }
      if (node.j === undefined) return node;
      node.cut = cuts[node.j][node.b]; const b = bins[node.j];
      node.l = grow(rows.filter(i => b[i] <= node.b), level + 1); node.r = grow(rows.filter(i => b[i] > node.b), level + 1);
      return node;
    }
    const all = Array.from({ length: trees }, () => grow(Array.from({ length: n }, () => Math.floor(rnd() * n)), 0));
    return x => all.reduce((s, t) => { while (t.l) t = x[t.j] <= t.cut ? t.l : t.r; return s + t.p; }, 0) / trees;
  }

  function evaluate(p, progress = () => {}) {
    const { X, y, rsi: R } = features(p), ok = X.map(x => x.every(Number.isFinite)), last = X.length - 1;
    const rows = X.map((_, i) => i).filter(i => ok[i] && !Number.isNaN(y[i])), n = rows.length;
    if (n < MIN) return { error: `Only ${n} usable days. At least ${MIN} are needed to train and test fairly (50 days are used up by the 50-day average, and days with no volume are skipped).` };
    if (!ok[last]) return { error: 'The newest day has no volume, or the day before it has none, so no prediction can be made.' };
    const x = rows.map(i => X[i]), t = rows.map(i => y[i]), first = Math.trunc(n * 0.4), out = [];
    const edges = Array.from({ length: FOLDS + 1 }, (_, f) => Math.trunc(first + (n - first) * f / FOLDS));
    const probabilities = [];
    for (let f = 0; f < FOLDS; f++) {
      const a = edges[f], b = edges[f + 1], px = x.slice(0, a), py = t.slice(0, a);
      const lr = fitLogistic(px, py), rf = fitForest(px, py), common = +(py.reduce((s, v) => s + v, 0) / a > 0.5);
      for (let i = a; i < b; i++) {
        const q = [lr(x[i]), rf(x[i])]; probabilities.push(q);
        out.push({ d: p.d[rows[i]], y: t[i], g: [+(q[0] > .5), +(q[1] > .5), common, +(x[i][0] > 0)] });
      }
      progress((f + 1) / (FOLDS + 1));
    }
    const N = out.length, res = { n: N, from: out[0].d, to: out[N - 1].d, rsi: R[last], scores: {}, cm: {}, verdict: {}, roll: { d: [] }, probabilities };
    const right = METHODS.map((_, m) => out.map(o => +(o.g[m] === o.y))), acc = right.map(r => r.reduce((s, v) => s + v, 0) / N);
    METHODS.forEach((name, m) => {
      const c = [0, 0, 0, 0]; out.forEach(o => c[(o.y ? 0 : 2) + (o.g[m] ? 0 : 1)]++);
      res.cm[name] = c;
      res.scores[name] = [acc[m], c[0] + c[2] ? c[0] / (c[0] + c[2]) : null, c[0] + c[1] ? c[0] / (c[0] + c[1]) : null, (c[0] + c[2]) / N];
      res.roll[name] = [];
    });
    for (let i = 119; i < N; i += 5) { res.roll.d.push(out[i].d); METHODS.forEach((name, m) => { let s = 0; for (let j = i - 119; j <= i; j++) s += right[m][j]; res.roll[name].push(s / 120); }); }
    MODELS.forEach((name, m) => {
      const b = acc[2] >= acc[3] ? 2 : 3, d = right[m].map((v, i) => v - right[b][i]), edge = d.reduce((s, v) => s + v, 0) / N;
      const se = Math.sqrt(d.reduce((s, v) => s + (v - edge) ** 2, 0) / (N - 1) / N), low = edge - 1.96 * se;
      res.verdict[name] = { status: edge <= 0 ? 'loses' : low > 0 ? 'beats' : 'unclear', edge, low, high: edge + 1.96 * se, rival: METHODS[b] };
    });
    res.next = { [LR]: fitLogistic(x, t)(X[last]), [RF]: fitForest(x, t)(X[last]) };
    return res;
  }

  /* ---- CSV checks: the same rules and messages as src/upload.py ---- */
  const COLS = ['date', 'open', 'high', 'low', 'close', 'volume'];
  const ALIAS = { published_date: 'date', business_date: 'date', trading_date: 'date', day: 'date', ltp: 'close', current: 'close', close_price: 'close', closing_price: 'close', last: 'close', open_price: 'open', high_price: 'high', low_price: 'low', vol: 'volume', qty: 'volume', quantity: 'volume', traded_quantity: 'volume', total_traded_quantity: 'volume', shares_traded: 'volume', turnover: 'volume' };
  function table(text) {
    const rows = []; let row = [], cell = '', quoted = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quoted) { if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false; } else cell += c; }
      else if (c === '"') quoted = true;
      else if (c === ',') { row.push(cell); cell = ''; }
      else if (c === '\n') { row.push(cell); rows.push(row); row = []; cell = ''; }
      else if (c !== '\r') cell += c;
    }
    if (cell || row.length) { row.push(cell); rows.push(row); }
    return rows.filter(r => r.some(c => c.trim()));
  }
  function readCsv(text, today = Math.floor(Date.now() / 864e5)) {
    text = text.replace(/^\uFEFF/, '');
    if (!text.trim()) throw Error('The file is empty.');
    if (text.includes('\0') || text.includes('\uFFFD')) throw Error('This does not look like a CSV text file. In Excel, use File > Save As > CSV UTF-8.');
    const [head, ...body] = table(text), plain = head.map(h => h.trim().toLowerCase().replace(/[ \-./]/g, '_').replace(/^_+|_+$/g, '')), names = [];
    plain.forEach(h => { const t = ALIAS[h] || h; names.push(t !== h && (plain.includes(t) || names.includes(t)) ? h : t); });
    const twice = COLS.filter(c => names.filter(x => x === c).length > 1), missing = COLS.filter(c => !names.includes(c));
    if (twice.length) throw Error(`These columns appear more than once: ${twice.join(', ')}.`);
    if (missing.length) throw Error(`Missing column(s): ${missing.join(', ')}. The file needs: ${COLS.join(', ')}. Your file has: ${head.join(', ')}.`);
    if (!body.length) throw Error('The file has column names but no rows.');
    const at = COLS.map(c => names.indexOf(c)), days = new Map(), notes = []; let dropped = 0, repeated = 0;
    body.forEach((r, i) => {
      const line = i + 2, shown = (r[at[0]] || '').trim(), m = shown.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[ T].*)?$/);
      if (r.length !== head.length) throw Error(`Row ${line} has ${r.length} values but there are ${head.length} columns.`);
      if (!m) throw Error(`Row ${line} has the date '${shown}'. Write every date as YYYY-MM-DD, for example 2026-12-28.`);
      const stamp = Date.UTC(+m[1], m[2] - 1, +m[3]), when = new Date(stamp), d = stamp / 864e5;
      if (when.getUTCMonth() !== m[2] - 1 || when.getUTCDate() !== +m[3]) throw Error(`Row ${line} has a date that does not exist: '${shown}'.`);
      if (d > today + 1) throw Error(`Row ${line} is in the future (${shown}). If these are Nepali (B.S.) dates, convert them to A.D. first.`);
      const nums = at.slice(1).map((c, j) => {
        const s = r[c].replace(/,/g, '').trim(); if (s === '' || s === '-') return null;
        if (!/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) throw Error(`Row ${line}, column '${COLS[j + 1]}' should be a number but is '${r[c]}'.`);
        return +s;
      });
      if (nums[4] < 0) throw Error(`Row ${line} has a negative volume.`);
      if (!(nums[3] > 0)) { dropped++; return; }
      if (days.has(d)) repeated++;
      days.set(d, nums);
    });
    if (dropped) notes.push(`Removed ${dropped} row(s) with no usable closing price.`);
    if (repeated) notes.push(`Removed ${repeated} duplicate date(s), keeping the last one.`);
    if (!days.size) throw Error('No row has both a date and a closing price above zero.');
    return { days, notes };
  }
  const toPrices = days => { const e = [...days].sort((a, b) => a[0] - b[0]), p = { d: e.map(x => x[0]) }; ['o', 'h', 'l', 'c', 'v'].forEach((k, j) => p[k] = e.map(x => x[1][j])); return p; };
  function merge(saved, file, symbol) {
    const notes = [...file.notes]; if (!saved) return { prices: toPrices(file.days), notes: [...notes, `${file.days.size} day(s) loaded.`] };
    const all = new Map(saved.d.map((d, i) => [d, ['o', 'h', 'l', 'c', 'v'].map(k => saved[k][i])])), before = all.size, gaps = [];
    file.days.forEach((v, d) => { if (all.has(d)) gaps.push(Math.abs(v[3] / all.get(d)[3] - 1)); all.set(d, v); });
    if (gaps.length) {
      const mid = [...gaps].sort((a, b) => a - b)[gaps.length >> 1];
      if (gaps.length >= 3 && mid > .05) throw Error(`These prices do not match the saved ${symbol} prices on the same dates. Did you choose the right company?`);
      notes.push(`${gaps.length} day(s) were already saved; ${gaps.filter(g => g > 1e-4).length} had a different close and now use your value.`);
    }
    notes.push(`${all.size - before} new day(s) added.`);
    return { prices: toPrices(all), notes };
  }
  function quality(p) {
    const out = [], n = p.d.length;
    [['open', 'o'], ['high', 'h'], ['low', 'l'], ['volume', 'v']].forEach(([w, k]) => { const m = p[k].filter(x => !x).length; if (m) out.push(`${m} day(s) with a missing or zero ${w}`); });
    let odd = 0, jumps = 0, gap = 0; for (let i = 0; i < n; i++) { if (p.h[i] != null && p.l[i] != null && (p.h[i] < p.l[i] || p.c[i] > p.h[i] * 1.0001 || p.c[i] < p.l[i] * .9999)) odd++; if (i && big(p.d[i], p.c[i] / p.c[i - 1] - 1)) jumps++; if (i && p.d[i] - p.d[i - 1] > 10) gap++; }
    if (odd) out.push(`${odd} day(s) where the close is outside the low-high range`);
    if (jumps) out.push(`${jumps} move(s) above the daily limit, usually bonus or right shares`);
    if (gap) out.push(`${gap} gap(s) longer than 10 days`);
    return out.length ? out : ['No problems found'];
  }
  root.Engine = { evaluate, features, rsi, readCsv, merge, quality, MODELS, BASE, METHODS };
})(typeof self !== 'undefined' ? self : globalThis);
