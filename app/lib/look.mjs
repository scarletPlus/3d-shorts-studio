// What the page shows of the videos, read from their folders without wearing them out: a folder is read again only when something in it changed.
import fs from 'node:fs/promises';
import path from 'node:path';
import * as C from './core.mjs';

const PIC = /\.(jpe?g|png)$/i, now = () => Date.now(), num = f => +/^f_(\d+)\.jpg$/.exec(f)[1];
const stat = f => fs.stat(f).catch(() => null), T = async f => { const s = await stat(f); return s?.isFile() && s.size ? Math.round(s.mtimeMs) : 0; };

const pics = new Map();                       // a folder of a few pictures: every file is looked at, because Blender writes over the old one
async function pictures(dir, keep = 0) {
  const s = await stat(dir); if (!s?.isDirectory()) return [];
  const c = pics.get(dir); if (c && c.m === s.mtimeMs && now() - c.at < keep) return c.r;
  const r = []; for (const f of (await fs.readdir(dir)).filter(f => PIC.test(f)).slice(0, 400)) { const t = await T(path.join(dir, f)); if (t) r.push({ f, t }); }
  r.sort((a, b) => b.t - a.t); pics.set(dir, { m: s.mtimeMs, at: now(), r }); return r;
}
const films = new Map();                      // a folder of film frames (f_0000.jpg ...): thousands of files, so only their names are read
async function frames(dir) {
  const s = await stat(dir); if (!s?.isDirectory()) return { f: [] }; const c = films.get(dir); if (c?.m === s.mtimeMs) return c.r;
  const f = (await fs.readdir(dir)).filter(n => /^f_\d+\.jpg$/.test(n)).map(num).sort((a, b) => a - b), r = { f };
  films.set(dir, { m: s.mtimeMs, r }); return r;
}
const texts = new Map();
async function text(f) { const t = await T(f); if (!t) return ''; const c = texts.get(f); if (c?.t === t) return c.x; const x = (await fs.readFile(f, 'utf8').catch(() => '')).replace(/^\uFEFF/, '').replace(/\r/g, ''); texts.set(f, { t, x }); return x; }
const json = async (f, d = null) => { try { return JSON.parse(await text(f)) ?? d; } catch { return d; } };

// ---------- the list: one small card per video ----------
const cards = new Map();
export const forget = slug => cards.delete(slug);
export async function videos(busy) {          // busy: the videos where something can change any second; the others are looked at every ten seconds
  let names = []; try { names = (await fs.readdir(C.VIDEOS)).filter(C.isSlug); } catch {}
  const out = []; for (const slug of names) {
    let c = cards.get(slug); if (!c || busy.has(slug) || now() - c.at > 10000) { c = { at: now(), r: await card(slug) }; cards.set(slug, c); } if (c.r) out.push(c.r);
  }
  return out.sort((a, b) => b.created - a.created);
}
async function card(slug) {
  const d = path.join(C.VIDEOS, slug), v = await json(path.join(d, 'video.json')); if (!v) return null;
  const final = await T(path.join(d, `${slug}.mp4`)), thumb = await T(path.join(d, 'thumb.jpg')), st = await pictures(path.join(d, 'stills'), v.stage === 'done' ? 30000 : 0), tl = await json(path.join(d, 'timeline.json'));
  const more = []; for (const f of ['rough', 'frames', 'video.json', 'timeline.json', 'lines.json', 'timings.json', 'COPY.md', 'CREDITS', 'rough/rough.mp4', 'sheets/strip.json']) more.push(Math.round((await stat(path.join(d, f)))?.mtimeMs || 0));
  return { slug, title: v.title || slug, stage: v.stage || '', created: v.created || Math.round((await stat(d)).birthtimeMs), final, posted: v.posted || null, hold: v.hold || null, seconds: tl?.dur || null,
    cover: thumb ? { u: 'thumb.jpg', t: thumb } : st[0] ? { u: `stills/${st[0].f}`, t: st[0].t } : null, pics: st.length, thumb: !!v.cover, prog: v.posted || v.hold ? null : await progress(d, v, tl, st, final), rev: [final, thumb, st.length, st[0]?.t || 0, ...more].map(x => x.toString(36)).join('.') };
}

// ---------- how much of a video is done, counted from its files ----------
// A step is worth about as much as it takes. It is counted only where there is something to count (scenes, pictures, voice files); otherwise it is done or not.
// Starting a render, or the small version a second time, changes nothing here: only pictures that are thrown away make the number smaller.
const STEPS = [['Script', 10], ['Voice', 5], ['Test pictures', 30], ['Small moving version', 8], ['Final pictures', 35], ['Final build and checks', 7], ['Thumbnail', 5]], ORDER = ['script', 'voice', 'look', 'rough', 'render', 'build', 'done'];
const lists = new Map(); async function names(dir) { const s = await stat(dir); if (!s?.isDirectory()) return new Set(); const c = lists.get(dir); if (c?.m === s.mtimeMs) return c.r; const r = new Set(await fs.readdir(dir)); lists.set(dir, { m: s.mtimeMs, r }); return r; }
async function progress(d, v, tl, st, final) {
  const at = v.stage ? ORDER.indexOf(v.stage) : final ? 6 : 0, scenes = await scenesOf(tl, await json(path.join(d, 'lines.json'), [])), N = scenes.length, total = tl ? Math.round(tl.dur * C.FPS) + 1 : 0, part = (n, all) => all > 0 ? 100 * Math.min(n, all) / all : 0;
  const fin = (await frames(path.join(d, 'frames'))).f.filter(f => f < total), rough = (await frames(path.join(d, 'rough'))).f.length, small = await T(path.join(d, 'rough/rough.mp4')) && await T(path.join(d, 'rough/info.json')), voice = await names(path.join(d, 'voice'));
  const shot = st.map(p => +/^(?:bl|page)_(\d+(?:\.\d+)?)\.\w+$/.exec(p.f)?.[1]).filter(t => t >= 0), seen = scenes.filter((s, i) => { const b = i === N - 1 ? Infinity : s.b, a = s.a - .001; return shot.some(t => t >= a && t < b - .001) || part(fin.filter(f => f >= a * C.FPS && f < b * C.FPS).length, Math.floor((Math.min(b, tl?.dur || 0) - a) * C.FPS)) > 98; }).length;
  const drawn = total && fin.length >= total || at === 6 && final, over = drawn || at >= 5, spoken = scenes.filter(s => voice.has(`${s.id}.wav`)).length, built = final && (at === 6 || final >= ((await stat(path.join(d, 'frames')))?.mtimeMs || 0)) && (v.checks || []).every(x => x.ok);
  const p = [at > 0 ? 100 : 0, over ? 100 : Math.min(part(spoken, N), voice.has('words.json') ? 100 : 99), over ? 100 : part(seen, N), small ? 100 : over || at >= 4 && !rough ? null : Math.min(99, part(rough, Math.ceil(total / 3))), drawn ? 100 : Math.min(99.9, part(fin.length, total)), built ? 100 : 0, v.cover ? 100 : 0];
  const todo = i => p[i] !== null && p[i] < 100, rest = p.map((_, i) => i).filter(todo), now = at === 5 || todo(at) ? at : rest.find(i => i > at) ?? rest[0], use = STEPS.map((s, i) => [...s, p[i], i]).filter(s => s[2] !== null);   // a small version that was never made is left out
  const sum = use.reduce((n, s) => n + s[1] * s[2] / 100, 0), most = use.reduce((n, s) => n + s[1], 0);
  return { done: rest.length ? Math.min(99, Math.floor(100 * sum / most + 1e-6)) : 100, steps: use.map(([n, , x, i]) => [n, Math.floor(x), i === now]) };
}

// ---------- one video: its scenes, pictures and words ----------
export async function video(slug) {
  const d = C.vdir(slug), v = await json(path.join(d, 'video.json')); if (!v) return null; const c = await card(slug), tl = await json(path.join(d, 'timeline.json')), said = await json(path.join(d, 'lines.json'), []);
  const rough = await frames(path.join(d, 'rough')), fin = await frames(path.join(d, 'frames')), stills = await pictures(path.join(d, 'stills')), info = await json(path.join(d, 'rough/info.json')), strip = await json(path.join(d, 'sheets/strip.json'));
  const scenes = await scenesOf(tl, said), dur = tl?.dur || scenes.at(-1)?.b || 0, of = t => scenes.findLast(s => t >= s.a - .001)?.id;
  const shots = stills.map(({ f, t }) => { const m = /^(bl|page)_(\d+(?:\.\d+)?)\.\w+$/.exec(f), at = m ? +m[2] : null; return { u: `stills/${f}`, t, at, s: at === null ? null : of(at), words: m?.[1] === 'page' }; });
  const over = c.final && !fin.f.length && ['', 'done'].includes(c.stage);   // finished long ago, and the single frames were cleaned up
  for (const [i, s] of scenes.entries()) {
    const a = Math.ceil(s.a * C.FPS - .01), z = i === scenes.length - 1 ? Math.round(dur * C.FPS) + 1 : Math.ceil(s.b * C.FPS - .01), full = Math.max(1, z - a), cut = l => l.filter(n => n >= a && n < z), F = cut(fin.f), R = cut(rough.f), mine = shots.filter(p => p.s === s.id);
    s.state = F.length >= full * .98 || over ? 3 : R.length > 2 ? 2 : mine.length ? 1 : 0; s.part = F.length && s.state !== 3 ? [F.length, full] : null; s.tests = mine.length;
    s.play = s.state === 3 && F.length ? { dir: 'frames', f: F } : s.state === 2 ? { dir: 'rough', f: R } : null;
    if (s.play) s.play.t = await T(path.join(d, s.play.dir, `f_${String(s.play.f[s.play.f.length >> 1]).padStart(4, '0')}.jpg`)); s.t = Math.max(s.play?.t || 0, mine[0]?.t || 0);
  }
  const mp4 = await T(path.join(d, 'rough/rough.mp4')), lines = await words(d);
  return { slug, rev: c.rev, title: c.title, stage: c.stage, final: c.final, thumb: await T(path.join(d, 'thumb.jpg')), dur, scenes, pics: shots, rough: mp4 ? { u: 'rough/rough.mp4', t: mp4, sound: info?.sound || '' } : null,
    frames: { done: fin.f.length, total: tl ? Math.round(tl.dur * C.FPS) + 1 : 0 }, swipe: strip?.holds ? { from: strip.source, made: strip.made || 0, holds: strip.holds.slice(0, 40), sheets: (strip.sheets || []).filter(f => /^strip_\d+\.jpg$/.test(f)) } : null,
    checks: v.checks || null, estimate: C.estimate(slug), words: lines, credits: (await text(path.join(d, 'CREDITS'))).trim(), idea: v.idea ? { hook: v.idea.hook, sources: v.idea.sources || [] } : null };
}
let blank = null;
async function scenesOf(tl, said) {           // a scene is one line of the script, with everything that is seen while it is spoken
  if (tl?.lines?.length) return tl.lines.map((L, i, l) => ({ id: String(L.id), text: L.text, a: i ? L.t0 : 0, b: l[i + 1]?.t0 ?? tl.dur }));
  blank ??= await text(C.P('engine/template/lines.json')); if (!Array.isArray(said) || JSON.stringify(said) === JSON.stringify(JSON.parse(blank || '[]'))) return [];
  let t = 0; return said.filter(L => L?.text).map(L => { const a = t; t += L.text.split(/\s+/).length / 3.75; return { id: String(L.id), text: L.text, a, b: t }; });   // no timing yet: guessed from the number of words
}
async function words(d) {                     // COPY.md, one box per heading (of the titles, the first one is copied); "Before you publish" and the like are for reading, not for copying
  const md = await text(path.join(d, 'COPY.md')), r = []; for (const p of md.split(/^##\s+/m).slice(1)) { const i = p.indexOf('\n'), h = (i < 0 ? p : p.slice(0, i)).trim(), x = i < 0 ? '' : p.slice(i).trim(); if (!x) continue; const y = x.replace(/\*\*|`/g, ''); r.push({ h, x: y, copy: /before|check|note|listen/i.test(h) ? '' : /^titles?$/i.test(h) ? y.split('\n')[0].replace(/^\W*\d*[.)]?\s*/, '').trim() : y }); }
  return r;
}
export const factsOf = slug => text(path.join(C.vdir(slug), 'FACTS.md'));
export async function title(slug) { const w = (await words(C.vdir(slug))).find(x => /^title/i.test(x.h)); return w?.copy || ''; }
export async function under(slug) { const w = (await words(C.vdir(slug))).find(x => /^desc/i.test(x.h)); return w ? w.x.split(/\n\s*(?:sources?|credits?)\b/i)[0].trim() : ''; }

// ---------- which files the page may open: pictures and films of a video, nothing else ----------
const MAY = /^(?:stills\/[\w.-]+\.(?:jpe?g|png)|(?:frames|rough)\/f_\d+\.jpg|rough\/rough\.mp4|sheets\/strip_\d+\.jpg|thumb\.jpg)$/i;
export async function file(slug, rel) {
  if (!C.isSlug(slug) || rel.includes('..') || !(MAY.test(rel) || rel === `${slug}.mp4`)) return null;
  const home = await fs.realpath(path.join(C.VIDEOS, slug)).catch(() => null), real = home && await fs.realpath(path.join(home, rel)).catch(() => null);   // a link that leads out of the video's folder is refused
  return real && path.relative(home, real).split(path.sep).join('/').toLowerCase() === rel.toLowerCase() ? real : null;
}
