// Small building blocks every part of the page uses. `el` builds elements from text only, so nothing from outside can become part of the page.
export const $ = s => document.querySelector(s), esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])), link = u => /^https?:\/\//i.test(u || '') ? esc(u) : '#';
export function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) if (v === undefined || v === null || v === false) continue; else if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k in e && k !== 'list') e[k] = v; else e.setAttribute(k, v === true ? '' : v);
  e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false && k !== '')); return e;
}
export const once = (node, key, make) => { const k = JSON.stringify(key) ?? ''; if (node.dataset.k === k) return false; node.dataset.k = k; node.replaceChildren(...[make()].flat().filter(x => x !== null && x !== undefined && x !== false && x !== '')); return true; };   // draws again only when what it shows has changed

// ---------- buttons to the server ----------
let token = $('meta[name="studio"]').content, tt;
export const toast = m => { const t = $('#toast'); t.textContent = m; t.className = 'on'; clearTimeout(tt); tt = setTimeout(() => t.className = '', 4600); };
const CLOSED = 'The studio is closed. Start it again.';
export async function post(name, b) {
  const raw = b instanceof Blob || typeof b === 'string', go = () => fetch('/api/' + name, { method: 'POST', headers: { 'Content-Type': b instanceof Blob ? b.type : 'application/json', 'X-Studio': token }, body: raw ? b : JSON.stringify(b || {}) });
  let r = await go(); if (r.status === 403) { token = /name="studio" content="([^"]+)"/.exec(await (await fetch('/')).text())?.[1] || ''; r = await go(); } return r;      // the studio was started again in the meantime: get its new word once
}
export async function ask(name, b) { let r; try { r = await post(name, b); } catch { throw new Error(CLOSED); } const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || 'That did not work'); return j; }
export const api = (name, b) => ask(name, b).catch(e => { toast(e.message); return null; });

// ---------- times and words ----------
export const many = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`, clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
export const dur = s => s == null ? '–' : s < 90 ? `${Math.round(s)} s` : s < 5400 ? `${Math.round(s / 60)} min` : `${Math.floor(Math.round(s / 60) / 60)} h${Math.round(s / 60) % 60 ? ` ${Math.round(s / 60) % 60} min` : ''}`;
export const day = t => new Date(t).toLocaleDateString('en-US', { month: 'short', day: 'numeric', ...(Date.now() - t > 200 * 864e5 ? { year: 'numeric' } : {}) }), when = t => new Date(t).toLocaleString('en-US', { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
export function ago(t) { const s = (Date.now() - t) / 1000; if (s < 50) return 'just now'; if (s < 3570) return `${many(Math.max(1, Math.round(s / 60)), 'minute')} ago`; if (s < 86400) return `${many(Math.round(s / 3600), 'hour')} ago`; return s < 129600 ? 'yesterday' : day(t); }
export const time = t => el('time', { 'data-t': t }, ago(t));
export const tick = () => { for (const e of document.querySelectorAll('time[data-t]')) { const x = ago(+e.dataset.t); if (e.textContent !== x) e.textContent = x; } for (const e of document.querySelectorAll('[data-since]')) e.textContent = dur((Date.now() - +e.dataset.since) / 1000); };
setInterval(tick, 1000);

export async function copyText(text, b) { let ok = true; try { await navigator.clipboard.writeText(text); } catch { const a = el('textarea', { value: text, class: 'off' }); document.body.append(a); a.select(); ok = document.execCommand('copy'); a.remove(); } const was = b.dataset.was ||= b.textContent; b.textContent = ok ? 'Copied' : 'Mark the text and copy it by hand'; setTimeout(() => { b.textContent = was; }, 2200); }
export const copyButton = (text, props = {}) => { const b = el('button', { type: 'button', ...props, onclick: () => copyText(typeof text === 'function' ? text() : text, b) }, 'Copy'); return b; };
export const twice = (label, sure, fn, cls = 'quiet') => { let t; const b = el('button', { type: 'button', class: cls, onclick: () => { if (b.dataset.sure) { clearTimeout(t); fn(); } else { b.dataset.sure = 1; b.textContent = sure; t = setTimeout(() => { delete b.dataset.sure; b.textContent = label; }, 5000); } } }, label); return b; };

// ---------- pictures ----------
export const src = (slug, p) => `/v/${slug}/${encodeURI(p.u)}?t=${p.t}`, frame = (slug, d, n) => `/v/${slug}/${d.dir}/f_${String(n).padStart(4, '0')}.jpg?t=${d.t}`;
export const swap = (img, u) => { if (img.dataset.want === u) return; img.dataset.want = u; const n = new Image(); n.onload = () => { if (img.dataset.want === u) { img.src = u; img.hidden = false; } }; n.onerror = () => { if (img.dataset.want === u) img.dataset.want = ''; }; n.src = u; };   // the old picture stays until the new one is there

// a flip-book: the frames of one or more scenes in the right speed, without sound (parts: [{ slug, name, len, play: { dir, f, t, step }, still }])
let playing = null; export const stopAll = but => { if (playing && playing !== but) playing.stop(); };
export function flip(parts, { loop = true, onmove, onstate } = {}) {
  const W = 540, H = 960, cv = el('canvas', { width: W, height: H }), ctx = cv.getContext('2d'), pics = new Map(), lists = new Map(); let t = 0, on = false, raf = 0, last = 0, key0 = '';
  const total = parts.reduce((s, p) => s + p.len, 0), where = x => { let s = 0; for (const [i, p] of parts.entries()) { if (x < s + p.len || i === parts.length - 1) return [i, x - s]; s += p.len; } return [0, 0]; };
  const get = u => { let i = pics.get(u); if (!i) { i = new Image(); i.onload = () => { i.ok = true; if (!on) show(); }; i.onerror = () => { i.bad = true; }; i.src = u; pics.set(u, i); } return i; };
  const listOf = p => { if (!lists.has(p)) lists.set(p, p.play ? p.play.f.filter((n, i) => i % p.play.step === 0).map(n => [n - p.play.f[0], frame(p.slug, p.play, n)]) : p.still ? [[0, src(p.slug, p.still)]] : []); return lists.get(p); };
  function show() {                           // true: the picture for this moment is on the canvas
    if (!parts.length) return true; const [i, x] = where(t), p = parts[i], l = listOf(p); let img = null, k = 0; for (let j = 0; j < l.length && l[j][0] <= x * 30 + .01; j++) k = j;
    while (l[k]) { img = get(l[k][1]); if (!img.bad) break; k--; img = null; } if (img && !img.ok) return false;
    const key = `${i}|${img?.src}`; if (key !== key0) { key0 = key; ctx.fillStyle = '#18191b'; ctx.fillRect(0, 0, W, H);
      if (img) { const s = Math.min(W / img.naturalWidth, H / img.naturalHeight), w = img.naturalWidth * s, h = img.naturalHeight * s; ctx.drawImage(img, (W - w) / 2, (H - h) / 2, w, h); }
      else { ctx.fillStyle = '#a9acb3'; ctx.font = '32px InterV, system-ui, sans-serif'; ctx.textAlign = 'center'; let line = '', y = 400; for (const w of p.name.split(' ')) { if (ctx.measureText(`${line} ${w}`).width > 430) { ctx.fillText(line, 270, y); y += 44; line = w; } else line = line ? `${line} ${w}` : w; } ctx.fillText(line, 270, y); ctx.font = '24px InterV, system-ui, sans-serif'; ctx.fillText('No picture yet', 270, y + 60); } }
    onmove?.(t, i); return true;
  }
  function ahead() { const [i] = where(t); for (const p of [parts[i], parts[(i + 1) % parts.length]]) if (p) for (const [, u] of listOf(p)) get(u); for (const [j, p] of parts.entries()) if (Math.abs(j - i) > 4) for (const [, u] of listOf(p)) pics.delete(u); }
  function tick(ts) { if (!on) return; const dt = Math.min(.1, (ts - last) / 1000 || 0), [i0] = where(t), old = t; last = ts; t += dt; if (t >= total) { if (!loop) { t = total - .001; show(); me.stop(); me.ended = true; return; } t = 0; } if (!show()) t = old; else if (where(t)[0] !== i0) ahead(); raf = requestAnimationFrame(tick); }
  const me = { canvas: cv, total, get on() { return on; }, get t() { return t; }, seek(x) { t = Math.max(0, Math.min(total - .001, x)); me.ended = false; ahead(); show(); },
    play() { if (on || !parts.length) return; stopAll(me); if (me.ended) t = 0; me.ended = false; playing = me; on = true; last = performance.now(); ahead(); raf = requestAnimationFrame(tick); onstate?.(true); },
    stop() { if (!on) return; on = false; cancelAnimationFrame(raf); if (playing === me) playing = null; onstate?.(false); } }; return me;
}
export const partOf = (slug, s, still, coarse) => ({ slug, name: s.text, len: Math.max(.4, s.b - s.a), play: s.play && { ...s.play, step: s.state === 3 ? coarse ? 3 : 2 : 1 }, still });
export function movie(url, poster) {          // a real video: nothing is loaded before the click
  const v = el('video', { preload: poster ? 'none' : 'metadata', playsInline: true, controls: true, src: url, poster }), me = { stop: () => v.pause() }; v.addEventListener('play', () => { stopAll(me); playing = me; }); return v;
}

// ---------- the large view: pictures and moving scenes, with the arrow keys ----------
let big = null; export const bigOpen = () => !!big;    // items: { url, l, k, t } or { part, l, k, t }
export function openBig(items, i = 0) {
  if (!items.length) return; stopAll(); const box = $('#big'), before = document.activeElement; let mine = null;
  const see = el('div', { class: 'see' }), prev = el('button', { class: 'step', 'aria-label': 'Previous', onclick: () => go(-1) }, '‹'), next = el('button', { class: 'step', 'aria-label': 'Next', onclick: () => go(1) }, '›'), info = el('div', { class: 'info' }), shut = el('button', { class: 'shut', onclick: () => close() }, 'Close');
  box.replaceChildren(prev, see, next, info, shut); box.hidden = false; document.body.classList.add('still');
  function draw() {
    mine?.stop(); mine = null; const x = items[i]; prev.disabled = i === 0; next.disabled = i === items.length - 1;
    if (x.part) { mine = flip([x.part]); mine.canvas.onclick = () => mine.on ? mine.stop() : mine.play(); see.replaceChildren(mine.canvas); mine.play(); }
    else { const im = el('img', { alt: x.l || 'Picture', src: x.url }); im.onerror = () => see.replaceChildren(el('p', { class: 'dim' }, 'This picture has just been replaced by a newer one.')); see.replaceChildren(im); if (items[i + 1]?.url) new Image().src = items[i + 1].url; }
    info.replaceChildren(el('b', {}, x.l || 'Picture'), el('span', { class: 'dim' }, [x.k, `${i + 1} of ${items.length}`].filter(Boolean).join(' · '), x.t ? ' · ' : '', x.t ? time(x.t) : ''));
  }
  const go = d => { if (items[i + d]) { i += d; draw(); } }, close = () => { mine?.stop(); big = null; box.hidden = true; box.replaceChildren(); document.body.classList.remove('still'); before?.focus?.({ preventScroll: true }); };
  big = { go, close, toggle: () => mine && (mine.on ? mine.stop() : mine.play()) }; see.onclick = e => { if (e.target === see) close(); }; draw(); shut.focus({ preventScroll: true });
}
addEventListener('keydown', e => { if (!big) return; const b = [...$('#big').querySelectorAll('button:not(:disabled)')]; if (e.key === 'ArrowRight') big.go(1); else if (e.key === 'ArrowLeft') big.go(-1); else if (e.key === 'Escape') big.close(); else if (e.key === ' ' && e.target.tagName !== 'BUTTON') big.toggle(); else if (e.key === 'Tab') b[(b.indexOf(document.activeElement) + (e.shiftKey ? b.length - 1 : 1)) % b.length]?.focus(); else return; e.preventDefault(); });
export function wall(slug, pics, first = 12) {          // pictures, newest first, a page at a time
  const items = pics.map(p => ({ url: src(slug, p), l: p.l, k: p.k, t: p.t })), g = el('div', { class: 'grid' }), more = el('button', { class: 'more' }); let n = 0;
  const page = k => { const from = n; g.append(...items.slice(from, from + k).map((x, j) => el('div', { class: 'item' }, el('button', { class: 'box', 'aria-label': `Open large: ${x.l}`, onclick: () => openBig(items, from + j) }, el('img', { loading: 'lazy', decoding: 'async', alt: '', src: x.url })), el('span', { class: 'dim small' }, x.l, ' · ', time(x.t))))); n = Math.min(items.length, from + k); more.hidden = n >= items.length; more.textContent = `Show ${Math.min(24, items.length - n)} more`; };
  more.onclick = () => page(24); page(first); return [g, more];
}
