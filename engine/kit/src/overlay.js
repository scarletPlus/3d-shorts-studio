// 2D overlay: captions (2–3 words, key words yellow), label pills with a pointer, icon discs. Everything the viewer must read is listed by texts() for readcheck.
import { clamp, lerp, seg, back } from '/core/lib.js';

const norm = s => s.toLowerCase().replace(/[^a-z0-9']/g, '');

// captions: groups of up to 3 words (or ~13 characters), broken at punctuation. o: { keys: [...words], y: 1300, size: 104, fix: [[a, b, joined]] }
export function makeCaptions(TL, o = {}) {
  const KEY = new Set((o.keys || []).map(norm)), G = [];
  for (const l of TL.lines) {
    let cur = []; const push = () => { if (cur.length) G.push({ words: cur, a: cur[0][1] - .04 }); cur = []; };
    for (const w of l.words) { cur.push(w); const txt = cur.map(x => x[0]).join(' '); if (/[,.:!?]$/.test(w[0]) || cur.length >= 3 || txt.length > 13) push(); }
    push();
  }
  G.forEach((g, i) => { const lw = g.words[g.words.length - 1]; g.b = Math.min(i < G.length - 1 ? G[i + 1].a : TL.dur, lw[2] + .5); });
  return function draw(cx, t, W, H) {
    const U = H / 1920, g = G.find(g => t >= g.a && t < g.b); if (!g) return;
    const pop = back(seg(t, g.a, g.a + .12), 2.2), sc = .82 + .18 * pop;
    let fs = (o.size || 104) * U; cx.font = `${fs}px "Lilita One"`;
    const toks = g.words.map(w => w[0].replace(/[^A-Za-z0-9'!?.,:%$-]/g, '').toUpperCase()), keys = g.words.map(w => KEY.has(norm(w[0])));
    const space = fs * .26, width = () => toks.reduce((s, x) => s + cx.measureText(x).width, 0) + space * (toks.length - 1);
    let ws = width(); if (ws > 900 * U) { fs *= 900 * U / ws; cx.font = `${fs}px "Lilita One"`; ws = width(); }
    cx.save(); cx.translate(W / 2, (o.y || 1300) * U); cx.scale(sc, sc); cx.textBaseline = 'middle'; cx.lineJoin = 'round';
    let x = -ws / 2;
    toks.forEach((tk, i) => { cx.lineWidth = fs * .2; cx.strokeStyle = '#11161d'; cx.strokeText(tk, x, 0); cx.fillStyle = keys[i] ? '#ffd23a' : '#ffffff'; cx.fillText(tk, x, 0); x += cx.measureText(tk).width + space; });
    cx.restore();
  };
}

// label pills: [{ id, text, a: () => t0, b: () => t1, at: t => Vector3, to: t => Vector3 }] ; project(v) -> [x, y]
export function makeLabels(list, project) {
  const boxes = [];
  function draw(cx, t, W, H) {
    const U = H / 1920; boxes.length = 0;
    for (const L of list) {
      const a = L.a(), b = L.b(); if (t < a || t >= b) continue;
      const k = back(seg(t, a, a + .25), 2), f = 1 - seg(t, b - .2, b);
      let [x, y] = project(L.at(t)); const [x2, y2] = project(L.to(t));
      const fs = (L.size || 62) * U; cx.font = `${fs}px "Lilita One"`; const pw = cx.measureText(L.text).width + 48 * U, ph = fs * 1.35;
      x = clamp(x, pw / 2 + 70 * U, W - pw / 2 - 70 * U); y = clamp(y, 260 * U, H - 380 * U);
      if (y > 1140 * U && y < 1460 * U) y = y < 1300 * U ? 1140 * U : 1460 * U;   // keep clear of the caption band
      cx.save(); cx.globalAlpha = f;
      cx.strokeStyle = '#ffd23a'; cx.lineWidth = 6 * U; cx.beginPath(); cx.moveTo(x, y); cx.lineTo(lerp(x, x2, k), lerp(y, y2, k)); cx.stroke();
      cx.beginPath(); cx.arc(lerp(x, x2, k), lerp(y, y2, k), 9 * U, 0, 7); cx.fillStyle = '#ffd23a'; cx.fill();
      cx.translate(x, y); cx.scale(k, k);
      cx.fillStyle = L.color || '#ffd23a'; cx.strokeStyle = '#11161d'; cx.lineWidth = 6 * U; cx.beginPath(); cx.roundRect(-pw / 2, -ph / 2, pw, ph, ph / 2); cx.fill(); cx.stroke();
      cx.fillStyle = '#11161d'; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillText(L.text, 0, fs * .04);
      cx.restore();
      boxes.push({ id: L.id, text: L.text, x0: x - pw / 2, y0: y - ph / 2, x1: x + pw / 2, y1: y + ph / 2 });
    }
  }
  return { draw, boxes, texts: (cx, t, W, H) => { draw(cx, t, W, H); return boxes.map(b => ({ ...b })); } };
}

// icon disc: white disc, a glyph, optional red "no" slash (0..1 drawn in). glyph: 'bolt' | 'check' | 'cross' | 'warn' | 'clock' | any short text
export function drawIcon(cx, x, y, r, glyph, { slash = 0, alpha = 1, U = 1, fill = '#ffd23a' } = {}) {
  cx.save(); cx.globalAlpha = alpha; cx.translate(x, y); cx.lineJoin = 'round';
  cx.beginPath(); cx.arc(0, 0, r, 0, 7); cx.fillStyle = '#ffffff'; cx.fill(); cx.lineWidth = 10 * U; cx.strokeStyle = '#11161d'; cx.stroke();
  const b = r / 96, path = pts => { cx.beginPath(); pts.forEach(([px, py], i) => i ? cx.lineTo(px * b, py * b) : cx.moveTo(px * b, py * b)); };
  if (glyph === 'bolt') { path([[10, -62], [-30, 8], [-2, 8], [-14, 62], [32, -12], [4, -12], [10, -62]]); cx.fillStyle = fill; cx.fill(); cx.lineWidth = 6 * U; cx.stroke(); }
  else if (glyph === 'check') { path([[-44, 2], [-12, 36], [46, -34]]); cx.lineWidth = 22 * U; cx.strokeStyle = '#2bb24c'; cx.lineCap = 'round'; cx.stroke(); }
  else if (glyph === 'cross') { cx.lineWidth = 22 * U; cx.strokeStyle = '#e5392b'; cx.lineCap = 'round'; path([[-38, -38], [38, 38]]); cx.stroke(); path([[38, -38], [-38, 38]]); cx.stroke(); }
  else if (glyph === 'warn') { path([[0, -58], [56, 44], [-56, 44], [0, -58]]); cx.fillStyle = fill; cx.fill(); cx.lineWidth = 6 * U; cx.stroke(); cx.fillStyle = '#11161d'; cx.fillRect(-6 * b, -26 * b, 12 * b, 40 * b); cx.beginPath(); cx.arc(0, 28 * b, 7 * b, 0, 7); cx.fill(); }
  else if (glyph === 'clock') { cx.beginPath(); cx.arc(0, 0, 56 * b, 0, 7); cx.lineWidth = 12 * U; cx.stroke(); path([[0, -36], [0, 0], [26, 14]]); cx.stroke(); }
  else { cx.font = `${r * .9}px "Lilita One"`; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillStyle = '#11161d'; cx.fillText(glyph, 0, r * .05); }
  if (slash > 0) { const q = r * .7 * slash; cx.beginPath(); cx.moveTo(-r * .7, -r * .7); cx.lineTo(-r * .7 + 2 * q, -r * .7 + 2 * q); cx.lineWidth = 16 * U; cx.strokeStyle = '#e5392b'; cx.lineCap = 'round'; cx.stroke();
    cx.beginPath(); cx.arc(0, 0, r - 4 * U, 0, 7); cx.lineWidth = 14 * U; cx.stroke(); }
  cx.restore();
}

// rewind effect (VHS lines + ◀◀) for a "rewind the mistake" beat; k = 0..1 strength
export function drawRewind(cx, t, k, W, H) {
  if (k <= 0) return; const U = H / 1920;
  cx.save(); cx.globalAlpha = .25 * k; cx.fillStyle = '#fff';
  for (let i = 0; i < 14; i++) cx.fillRect(0, (i * 137 + t * 2600) % H, W, 6 * U);
  cx.globalAlpha = k; cx.font = `${120 * U}px "Lilita One"`; cx.lineWidth = 14 * U; cx.strokeStyle = '#11161d'; cx.fillStyle = '#ffffff'; cx.textBaseline = 'top';
  cx.strokeText('◀◀', 90 * U, 300 * U); cx.fillText('◀◀', 90 * U, 300 * U); cx.restore();
}

// readable labels: stretch a short label to its reading time (1.5 s + 1 s per 15 letters, plus pop and fade), forward and then back,
// only while its anchor stays on screen and doesn't jump (a jump = a camera cut), and never over another label near the same spot.
// shots = anchors.json .shots ([[id, t0, t1], ...]): a label never leaves the shot (camera) it starts and ends in.
export function readableLabels(list, fps = 30, W = 1080, H = 1920, shots = []) {
  const U = H / 1920, dt = 1 / fps, need = L => 1.5 + L.text.length / 15 + .45;
  const shotOf = t => shots.find(s => t >= s[1] && t < s[2]);
  const off = q => !q || q[0] < 0 || q[0] > W || q[1] < 0 || q[1] > H;
  const jump = (L, t1, t2) => { const p = L.to(t1), q = L.to(t2); return off(p) || off(q) || Math.hypot(q[0] - p[0], q[1] - p[1]) > 140 * U; };
  const orig = list.map(L => ({ a: L.a(), b: L.b() }));
  const out = list.map((L, i) => {
    let a = orig[i].a, b = orig[i].b; const n = need(L);
    if (b - a >= n) return orig[i];
    const sb = shotOf(b - .001), sa = shotOf(a + .001), bMax = sb ? sb[2] - .02 : 1e9, aMin = sa ? sa[1] + .02 : 0;
    let t = b; while (t - a < n && t + dt < bMax && !jump(L, t, t + dt)) t += dt; b = t;
    let s = a; while (b - s < n && s - dt > Math.max(aMin, a - .3) && !jump(L, s - dt, s)) s -= dt; a = s;   // at most .3 s early: never name a thing long before it's said or seen
    for (let j = 0; j < list.length; j++) {
      if (j === i) continue; const o = orig[j];
      if (o.a < b && o.b > a) {
        const tm = Math.min(Math.max(a, o.a) + .01, Math.min(b, o.b) - .01), p = L.at(tm), q = list[j].at(tm);
        if (Math.abs(p[1] - q[1]) < 110 * U && Math.abs(p[0] - q[0]) < 500 * U) { if (o.a >= orig[i].a) b = Math.min(b, o.a - .05); else a = Math.max(a, o.b + .05); }
      }
    }
    return { a: Math.min(a, orig[i].a), b: Math.max(b, orig[i].b) };
  });
  list.forEach((L, i) => { const r = out[i]; L.a = () => r.a; L.b = () => r.b; });
}
