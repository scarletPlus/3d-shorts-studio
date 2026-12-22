// Overlay pieces for the three formats. Pair with overlay.js (pop captions, labels, icons).
//   A. build chain ("you are the animal / the machine"): word captions, term card "THIS IS A …", step pills, the end card
//   B. survival ("If you…"): myth ✗ pill, numbered steps, warning stamp
//   C. true story: phrase captions, the HUD pill (altitude / speed / temperature counting live), polaroids, a map route
// Every function draws at time t and returns the boxes of the text it drew (for readcheck), or nothing.
import { clamp, lerp, seg, back } from '/core/lib.js';
const norm = s => s.toLowerCase().replace(/[^a-z0-9']/g, '');
const ink = '#11161d', gold = '#ffd23a', red = '#e5392b', green = '#2bb24c';

// one word at a time, small and calm (the single-take look). o: { y: 1330, size: 84, keys: [...], font: 'Fredoka' }
export function makeWordCaptions(TL, o = {}) {
  const KEY = new Set((o.keys || []).map(norm)), Wd = [];
  for (const l of TL.lines) for (const w of l.words) Wd.push({ w: w[0], a: w[1] - .03, e: w[2] });
  Wd.forEach((x, i) => { x.b = i + 1 < Wd.length ? Math.min(Wd[i + 1].a, x.e + .45) : x.e + .45; if (i + 1 < Wd.length && Wd[i + 1].a - x.e < .45) x.b = Wd[i + 1].a; });
  return function draw(cx, t, W, H) {
    const U = H / 1920, x = Wd.find(x => t >= x.a && t < x.b); if (!x) return;
    const k = back(seg(t, x.a, x.a + .1), 1.6), fs = (o.size || 84) * U;
    cx.save(); cx.translate(W / 2, (o.y || 1330) * U); cx.scale(.9 + .1 * k, .9 + .1 * k);
    cx.font = `600 ${fs}px "${o.font || 'Fredoka'}"`; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.lineJoin = 'round';
    const tx = x.w.replace(/[^A-Za-z0-9'%$°,.-]/g, '').replace(/^[,.]+|[,.]+$/g, '');
    cx.shadowColor = 'rgba(0,0,0,.55)'; cx.shadowBlur = 18 * U; cx.lineWidth = fs * .16; cx.strokeStyle = 'rgba(17,22,29,.85)'; cx.strokeText(tx, 0, 0);
    cx.shadowBlur = 0; cx.fillStyle = KEY.has(norm(x.w)) ? gold : '#ffffff'; cx.fillText(tx, 0, 0); cx.restore();
  };
}

// plain white phrases of up to n words (the documentary look). o: { y: 1290, size: 78, n: 3 }
export function makePhraseCaptions(TL, o = {}) {
  const G = [], n = o.n || 3;
  for (const l of TL.lines) {
    let cur = []; const push = () => { if (cur.length) G.push({ words: cur, a: cur[0][1] - .04 }); cur = []; };
    for (const w of l.words) { cur.push(w); if (/[,.:!?]$/.test(w[0]) || cur.length >= n) push(); }
    push();
  }
  G.forEach((g, i) => { g.b = Math.min(i < G.length - 1 ? G[i + 1].a : 1e9, g.words[g.words.length - 1][2] + .5); });
  return function draw(cx, t, W, H) {
    const U = H / 1920, g = G.find(g => t >= g.a && t < g.b); if (!g) return;
    let fs = (o.size || 78) * U; cx.font = `600 ${fs}px "Fredoka"`;
    const tx = g.words.map(w => w[0]).join(' ').replace(/[,;:]$/, '');
    const ww = cx.measureText(tx).width; if (ww > 940 * U) { fs *= 940 * U / ww; cx.font = `600 ${fs}px "Fredoka"`; }
    cx.save(); cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.lineJoin = 'round'; cx.globalAlpha = seg(t, g.a, g.a + .08);
    cx.shadowColor = 'rgba(0,0,0,.6)'; cx.shadowBlur = 20 * U; cx.lineWidth = fs * .14; cx.strokeStyle = 'rgba(0,0,0,.75)';
    cx.strokeText(tx, W / 2, (o.y || 1290) * U); cx.shadowBlur = 0; cx.fillStyle = '#fff'; cx.fillText(tx, W / 2, (o.y || 1290) * U); cx.restore();
  };
}

// a live number pill (HUD): label + value counting + unit, optional second unit in grey. o: { x: 540, y: 1430, label: 'ALTITUDE', unit: 'ft', unit2: v => `${Math.round(v * .3048)} m`, color }
export function hudPill(cx, t, a, b, value, o, W, H) {
  if (t < a || t >= b) return [];
  const U = H / 1920, k = back(seg(t, a, a + .3), 1.8) * (1 - seg(t, b - .2, b)), fs = (o.size || 72) * U;
  const v = typeof value === 'function' ? value(t) : value, main = `${o.fmt ? o.fmt(v) : Math.round(v).toLocaleString('en-US')} ${o.unit || ''}`.trim();
  const second = o.unit2 ? o.unit2(v) : '';
  cx.save(); cx.font = `600 ${fs * .55}px "Fredoka"`; const lw = o.label ? cx.measureText(o.label).width + 26 * U : 0;
  cx.font = `${fs}px "Lilita One"`; const mw = cx.measureText(main).width; cx.font = `600 ${fs * .62}px "Fredoka"`; const sw = second ? cx.measureText(second).width + 22 * U : 0;
  const w = lw + mw + sw + 70 * U, h = fs * 1.45, x = (o.x || 540) * U - w / 2, y = (o.y || 1430) * U - h / 2;
  cx.translate(x + w / 2, y + h / 2); cx.scale(k, k); cx.translate(-w / 2, -h / 2);
  cx.fillStyle = 'rgba(14,18,24,.82)'; cx.beginPath(); cx.roundRect(0, 0, w, h, h / 2); cx.fill();
  cx.strokeStyle = o.color || gold; cx.lineWidth = 4 * U; cx.stroke();
  let px = 35 * U; cx.textBaseline = 'middle';
  if (o.label) { cx.font = `600 ${fs * .55}px "Fredoka"`; cx.fillStyle = '#9aa6b5'; cx.fillText(o.label, px, h / 2 + 2 * U); px += lw; }
  cx.font = `${fs}px "Lilita One"`; cx.fillStyle = o.color || gold; cx.fillText(main, px, h / 2 + 3 * U); px += mw + 22 * U;
  if (second) { cx.font = `600 ${fs * .62}px "Fredoka"`; cx.fillStyle = '#cfd6df'; cx.fillText(second, px, h / 2 + 2 * U); }
  cx.restore();
  return k > .95 ? [{ id: 'hud' + (o.label || ''), text: `${o.label || ''} ${main} ${second}`.trim(), x0: x, y0: y, x1: x + w, y1: y + h }] : [];
}

// "THIS IS A / SNOW CAVE": the moment a thing gets its real name. o: { y: 470, small: 'THIS IS A', color }
export function termCard(cx, t, a, b, name, o, W, H) {
  if (t < a || t >= b) return [];
  const U = H / 1920, k = back(seg(t, a, a + .28), 2.2), f = 1 - seg(t, b - .2, b), y = (o.y || 470) * U;
  const fs = (o.size || 112) * U; cx.save(); cx.globalAlpha = f; cx.font = `${fs}px "Lilita One"`;
  let w = cx.measureText(name).width; const fit = Math.min(1, 900 * U / w), sfs = fs * .42;
  cx.translate(W / 2, y); cx.rotate(o.rot ?? -.03); cx.scale(k * fit, k * fit);
  const bw = w + 80 * U, bh = fs * 1.25;
  cx.fillStyle = o.color || gold; cx.strokeStyle = ink; cx.lineWidth = 8 * U; cx.beginPath(); cx.roundRect(-bw / 2, -bh / 2, bw, bh, 26 * U); cx.fill(); cx.stroke();
  cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillStyle = ink; cx.fillText(name, 0, fs * .05);
  if (o.small !== '') {
    cx.font = `${sfs}px "Lilita One"`; const sw = cx.measureText(o.small || 'THIS IS A').width + 40 * U, sh = sfs * 1.5;
    cx.fillStyle = '#fff'; cx.beginPath(); cx.roundRect(-sw / 2, -bh / 2 - sh * .8, sw, sh, sh / 2); cx.fill(); cx.stroke();
    cx.fillStyle = ink; cx.fillText(o.small || 'THIS IS A', 0, -bh / 2 - sh * .8 + sh / 2 + 2 * U);
  }
  cx.restore();
  return k > .95 && f > .95 ? [{ id: 'term', text: `${o.small || 'THIS IS A'} ${name}`, x0: W / 2 - bw * fit / 2, y0: y - bh, x1: W / 2 + bw * fit / 2, y1: y + bh / 2 }] : [];
}

// a numbered step: "1  DROP WEIGHT ✓". o: { y, done: t => bool }
export function stepPill(cx, t, a, b, n, text, o, W, H) {
  if (t < a || t >= b) return [];
  const U = H / 1920, k = back(seg(t, a, a + .25), 2), f = 1 - seg(t, b - .2, b), fs = (o.size || 60) * U, y = o.y * U;
  cx.save(); cx.globalAlpha = f; cx.font = `${fs}px "Lilita One"`;
  const tw = cx.measureText(text).width, h = fs * 1.5, w = tw + h + 70 * U + (o.done ? h * .8 : 0), x = W / 2 - w / 2;
  cx.translate(W / 2, y); cx.scale(k, k); cx.translate(-W / 2, -y);
  cx.fillStyle = '#fff'; cx.strokeStyle = ink; cx.lineWidth = 6 * U; cx.beginPath(); cx.roundRect(x, y - h / 2, w, h, h / 2); cx.fill(); cx.stroke();
  cx.fillStyle = gold; cx.beginPath(); cx.arc(x + h / 2, y, h / 2 - 8 * U, 0, 7); cx.fill(); cx.stroke();
  cx.fillStyle = ink; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillText(String(n), x + h / 2, y + 2 * U);
  cx.textAlign = 'left'; cx.fillText(text, x + h + 20 * U, y + 2 * U);
  if (o.done) { const cxp = x + w - h * .62; cx.strokeStyle = green; cx.lineWidth = 12 * U; cx.lineCap = 'round'; cx.beginPath(); cx.moveTo(cxp - 20 * U, y); cx.lineTo(cxp - 4 * U, y + 16 * U); cx.lineTo(cxp + 24 * U, y - 18 * U); cx.stroke(); }
  cx.restore();
  return k > .95 && f > .95 ? [{ id: 'step' + n, text: `${n} ${text}`, x0: x, y0: y - h / 2, x1: x + w, y1: y + h / 2 }] : [];
}

// a rubber stamp: "CRUNCH!", "MYTH", "ENGINES OUT". o: { x: 540, y: 600, color: red, rot: -.08, size: 96 }
// readable stamps: each stamp stays up at least its reading time (1.5 s + 1 s per 15 letters, plus the pop and fade),
// unless another stamp starts near the same spot first. Never shortens a stamp. (overnight 2026-12-18: readcheck)
const _ST = []; let _SHOTS = [];
// pass anchors.json .shots once: a stamp is never stretched into the next shot (it would cover that shot's labels)
export const stampShots = shots => { _SHOTS = shots || []; };
function stampEnd(text, a, b, o) {
  let r = _ST.find(s => s.text === text && Math.abs(s.a - a) < 1e-6);
  if (!r) { r = { text, a, x: o.x || 540, y: o.y || 600 }; _ST.push(r); }
  let cand = a + 1.5 + text.length / 15 + .42;
  for (const s of _ST) if (s !== r && s.a > a + .01 && s.a < cand && Math.abs(s.y - r.y) < 220 && Math.abs(s.x - r.x) < 520) cand = Math.min(cand, s.a - .06);
  const sh = _SHOTS.find(s => b - .001 >= s[1] && b - .001 < s[2]); if (sh) cand = Math.min(cand, sh[2] - .02);
  return Math.max(b, cand);
}
export function stamp(cx, t, a, b, text, o, W, H) {
  b = stampEnd(text, a, b, o);
  if (t < a || t >= b) return [];
  const U = H / 1920, u = seg(t, a, a + .16), k = 1 + 1.4 * (1 - u) ** 2, f = 1 - seg(t, b - .2, b), fs = (o.size || 96) * U;
  cx.save(); cx.globalAlpha = f * Math.min(1, u * 3); cx.font = `${fs}px "Lilita One"`;
  const w = cx.measureText(text).width + 60 * U, h = fs * 1.3, x = (o.x || 540) * U, y = (o.y || 600) * U;
  cx.translate(x, y); cx.rotate(o.rot ?? -.08); cx.scale(k, k);
  cx.fillStyle = 'rgba(255,255,255,.9)'; cx.strokeStyle = o.color || red; cx.lineWidth = 10 * U; cx.beginPath(); cx.roundRect(-w / 2, -h / 2, w, h, 16 * U); cx.fill(); cx.stroke();
  cx.fillStyle = o.color || red; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillText(text, 0, fs * .05); cx.restore();
  return u > .95 && f > .95 ? [{ id: 'stamp' + text, text, x0: x - w / 2, y0: y - h / 2, x1: x + w / 2, y1: y + h / 2 }] : [];
}

// the payoff card: "CONGRATULATIONS!" + "YOU BUILT A PENGUIN". o: { y: 820, line1, color }
export function endCard(cx, t, a, b, line2, o, W, H) {
  if (t < a || t >= b) return [];
  const U = H / 1920, k = back(seg(t, a, a + .35), 1.8), f = 1 - seg(t, b - .2, b), y = (o.y || 820) * U;
  const l1 = o.line1 || 'CONGRATULATIONS!', f1 = 104 * U, f2 = 76 * U;
  cx.save(); cx.globalAlpha = f; cx.translate(W / 2, y); cx.scale(k, k); cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.lineJoin = 'round';
  cx.font = `${f1}px "Lilita One"`; let w1 = cx.measureText(l1).width; cx.font = `${f2}px "Lilita One"`; const w2 = cx.measureText(line2).width;
  const w = Math.min(980 * U, Math.max(w1, w2) + 90 * U), s = Math.min(1, (980 * U - 90 * U) / Math.max(w1, w2)), h = (f1 + f2) * 1.45 * s;
  cx.fillStyle = '#fff'; cx.strokeStyle = ink; cx.lineWidth = 10 * U; cx.beginPath(); cx.roundRect(-w / 2, -h / 2, w, h, 36 * U); cx.fill(); cx.stroke();
  cx.scale(s, s);
  cx.font = `${f1}px "Lilita One"`; cx.fillStyle = o.color || green; cx.fillText(l1, 0, -f2 * .62);
  cx.font = `${f2}px "Lilita One"`; cx.fillStyle = ink; cx.fillText(line2, 0, f1 * .55);
  // confetti
  for (let i = 0; i < 26; i++) {
    const ang = i * 2.399, r = (w / s) * .3 + ((i * 53) % 140) * U, u = seg(t, a, a + 1.2);
    cx.fillStyle = [gold, red, green, '#3b8cff'][i % 4]; cx.globalAlpha = f * (1 - u * .6);
    cx.fillRect(Math.cos(ang) * r * (.4 + .9 * u), Math.sin(ang) * r * .7 * (.4 + .9 * u) + 140 * U * u * u, 16 * U, 9 * U);
  }
  cx.restore();
  return k > .95 && f > .95 ? [{ id: 'end', text: `${l1} ${line2}`, x0: W / 2 - w / 2, y0: y - h / 2, x1: W / 2 + w / 2, y1: y + h / 2 }] : [];
}

// a photo in a white frame with a handwritten-style caption, dropped in at an angle. img: a decoded Image
export function polaroid(cx, t, a, b, img, caption, o, W, H) {
  if (t < a || t >= b || !img) return [];
  const U = H / 1920, k = back(seg(t, a, a + .3), 1.6), f = 1 - seg(t, b - .2, b), pw = (o.w || 620) * U, ph = pw * img.height / img.width;
  const x = (o.x || 540) * U, y = (o.y || 760) * U, pad = 26 * U, cap = caption ? 90 * U : pad;
  cx.save(); cx.globalAlpha = f; cx.translate(x, y + (1 - k) * 200 * U); cx.rotate(o.rot ?? .04); cx.scale(.85 + .15 * k, .85 + .15 * k);
  cx.shadowColor = 'rgba(0,0,0,.45)'; cx.shadowBlur = 30 * U; cx.shadowOffsetY = 12 * U;
  cx.fillStyle = '#fbfaf6'; cx.fillRect(-pw / 2 - pad, -ph / 2 - pad, pw + 2 * pad, ph + pad + cap); cx.shadowColor = 'transparent';
  cx.drawImage(img, -pw / 2, -ph / 2, pw, ph);
  if (caption) { cx.font = `600 ${48 * U}px "Fredoka"`; cx.fillStyle = '#2a2a2a'; cx.textAlign = 'center'; cx.textBaseline = 'middle'; cx.fillText(caption, 0, ph / 2 + cap / 2); }
  cx.restore();
  return caption && k > .95 && f > .95 ? [{ id: 'pol' + caption, text: caption, x0: x - pw / 2, y0: y + ph / 2, x1: x + pw / 2, y1: y + ph / 2 + cap }] : [];
}

// extra icon glyphs for drawIcon-style discs, drawn into a 192-unit box centred on (0,0)
export function glyph(cx, name, b, U) {
  const P = pts => { cx.beginPath(); pts.forEach(([px, py], i) => i ? cx.lineTo(px * b, py * b) : cx.moveTo(px * b, py * b)); };
  cx.lineJoin = 'round'; cx.lineCap = 'round'; cx.strokeStyle = ink;
  if (name === 'thermo') { cx.lineWidth = 10 * U; cx.beginPath(); cx.roundRect(-14 * b, -62 * b, 28 * b, 86 * b, 14 * b); cx.stroke(); cx.beginPath(); cx.arc(0, 40 * b, 24 * b, 0, 7); cx.fillStyle = '#3b8cff'; cx.fill(); cx.stroke(); cx.fillRect(-6 * b, -20 * b, 12 * b, 50 * b); }
  else if (name === 'snow') { cx.lineWidth = 10 * U; cx.strokeStyle = '#3b8cff'; for (let i = 0; i < 3; i++) { const a = i * Math.PI / 3; P([[Math.cos(a) * -56, Math.sin(a) * -56], [Math.cos(a) * 56, Math.sin(a) * 56]]); cx.stroke(); } }
  else if (name === 'drop') { P([[0, -60], [38, 6], [0, 56], [-38, 6], [0, -60]]); cx.fillStyle = '#3b8cff'; cx.fill(); cx.lineWidth = 6 * U; cx.stroke(); }
  else if (name === 'fire') { P([[0, -62], [36, 0], [26, 48], [-26, 48], [-36, 0], [0, -62]]); cx.fillStyle = '#ff7a2f'; cx.fill(); cx.lineWidth = 6 * U; cx.stroke(); }
  else if (name === 'up' || name === 'down') { const s = name === 'up' ? -1 : 1; cx.lineWidth = 16 * U; cx.strokeStyle = name === 'up' ? green : red; P([[0, 50 * -s], [0, -50 * -s]]); cx.stroke(); P([[-30, -20 * -s], [0, -54 * -s], [30, -20 * -s]]); cx.stroke(); }
}
