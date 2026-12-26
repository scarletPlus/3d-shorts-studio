// Thumbnails: where designs live, the answers to the page, and the command `thumb <slug>`.
// The drawing is in app/public/thumb-draw.js. The page runs it in the friend's browser, this file runs the same code in the studio's hidden browser, so both give the same picture.
// A design is a small text file: videos/<slug>/thumb/<name>.json. All its pictures are named by their place inside videos/<slug>/.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { P, VIDEOS, FPS, isSlug, vdir, getVideo, patchVideo, readJSON, writeText, childEnv } from './core.mjs';

const PIC = /\.(jpe?g|png|webp)$/i, NAME = /^[a-z0-9][a-z0-9-]{0,30}$/, home = slug => path.join(vdir(slug), 'thumb');
const ls = (d, re) => { try { return fs.readdirSync(d).filter(f => re.test(f)).sort(); } catch { return []; } }, mt = f => { try { return fs.statSync(f).mtimeMs; } catch { return 0; } };
const named = n => { if (typeof n !== 'string' || !NAME.test(n)) throw new Error('A design name has only small letters, numbers and dashes.'); return n; };

// ---------- files ----------
// GET /t/...: a picture of a video, a flag or a font. Returns a real file inside those folders, or null.
export function file(p) {
  let m; if ((m = /^\/t\/_flags\/([a-z0-9-]+\.svg)$/.exec(p))) return P('assets/flags', m[1]);
  if ((m = /^\/t\/_fonts\/([\w-]+\.ttf)$/.exec(p))) return P('assets/fonts', m[1]); if ((m = /^\/t\/_fonts\/(f\d\.woff2)$/.exec(p))) return P('engine/core/fonts', m[1]);
  m = /^\/t\/([a-z0-9-]+)\/(.+)$/.exec(p); if (!m || !isSlug(m[1]) || !PIC.test(m[2]) || !(m[2] === 'thumb.jpg' || /^(stills|frames|assets|thumb)\//.test(m[2])) || /\0|\\|(^|\/)\.\.?(\/|$)/.test(m[2])) return null;
  try { const root = fs.realpathSync(vdir(m[1])), f = fs.realpathSync(path.join(root, m[2])); return f.startsWith(root + path.sep) ? f : null; } catch { return null; }   // a link that leads out of the video's folder is refused
}
const pretty = d => `{\n${Object.entries(d).filter(([, v]) => v !== undefined).map(([k, v]) => k === 'layers' ? ` "layers": [\n${v.map(l => '  ' + JSON.stringify(l)).join(',\n')}\n ]` : ` ${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(',\n')}\n}\n`;   // one line per thing on the picture: easy to read and to change by hand
function read(slug, name) {
  const f = path.join(home(slug), `${named(name)}.json`); let s; try { s = fs.readFileSync(f, 'utf8'); } catch { throw new Error(`There is no design "${name}" for this video.`); }
  let d; try { d = JSON.parse(s); } catch (e) { throw new Error(`The design file thumb/${name}.json has a typing mistake: ${e.message}`); }
  if (!d || typeof d !== 'object' || !Array.isArray(d.layers ||= []) || !d.layers.every(l => l && typeof l === 'object')) throw new Error(`thumb/${name}.json is not a thumbnail design.`); d.pic ||= {}; return d;
}
function write(slug, name, d) {
  if (!d || typeof d !== 'object' || !Array.isArray(d.layers) || !d.pic) throw new Error('That is not a thumbnail design.'); const s = pretty(d); if (s.length > 4e5) throw new Error('This design is too big: use fewer rubbed-out strokes.');
  const f = path.join(home(slug), `${named(name)}.json`); writeText(f, s); return mt(f);
}
const names = slug => ls(home(slug), /^[a-z0-9][a-z0-9-]*\.json$/).map(f => f.slice(0, -5)).sort();
const fresh = slug => { const n = new Set(names(slug)); for (let i = 0; ; i++) { const x = String.fromCharCode(97 + i % 26) + (i > 25 ? Math.floor(i / 26) + 1 : ''); if (!n.has(x)) return x; } };
function others(slug) {                    // the thumbnails this one will stand beside, newest first, and the looks they used
  let v = []; try { v = fs.readdirSync(VIDEOS).filter(s => isSlug(s) && s !== slug); } catch {}
  return v.map(s => { const c = readJSON(path.join(vdir(s), 'video.json'))?.cover, t = mt(path.join(vdir(s), 'thumb.jpg')); return { slug: s, t, look: c ? readJSON(path.join(home(s), `${c}.json`))?.look : null, chosen: !!c }; }).filter(x => x.t).sort((a, b) => b.chosen - a.chosen || b.t - a.t).slice(0, 5);
}
export function list(slug) {
  const v = getVideo(slug), d = vdir(slug), fr = ls(path.join(d, 'frames'), /^f_\d+\.jpg$/).map(f => +f.slice(2, -4)), whole = fr.length && fr.at(-1) - fr[0] + 1 === fr.length;
  const out = { slug, title: v.title || slug, cover: v.cover || null, seconds: readJSON(path.join(d, 'timeline.json'))?.dur || null, fps: FPS, video: fs.existsSync(path.join(d, `${slug}.mp4`)),
    frames: whole ? { first: fr[0], last: fr.at(-1) } : fr.length ? { list: fr } : null, stills: ls(path.join(d, 'stills'), PIC).map(f => `stills/${f}`),
    pictures: [...ls(path.join(d, 'assets'), PIC).map(f => `assets/${f}`), ...ls(path.join(home(slug), 'pics'), PIC).map(f => `thumb/pics/${f}`)], flags: ls(P('assets/flags'), /\.svg$/).map(f => f.slice(0, -4)).sort(), others: others(slug),
    designs: names(slug).map(n => { try { return { name: n, design: read(slug, n), rev: mt(path.join(home(slug), `${n}.json`)) }; } catch (e) { return { name: n, error: e.message }; } }) }; out.choice = choice(out); return out;
}

// ---------- the hidden browser ----------
const TYPE = { '.js': 'text/javascript', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.ttf': 'font/ttf', '.woff2': 'font/woff2' };
async function studio(work) {
  let chromium; try { ({ chromium } = await import('playwright-core')); } catch { throw new Error('The caption maker is not installed yet: open Setup and press "Install what is missing".'); }
  let b; for (let i = 0; !b; i++) try { b = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROME || undefined, args: ['--disable-gpu', '--font-render-hinting=none', '--force-color-profile=srgb'] }); } catch (e) { if (/Executable doesn't exist|playwright install/i.test(e.message)) throw new Error('The caption maker is not installed yet: open Setup and press "Install what is missing".'); if (i) throw new Error(`The picture could not be drawn, the hidden browser did not start. Try again. (${e.message.split('\n')[0]})`); }   // it sometimes needs a second try on a busy computer
  try {
    const page = await b.newPage({ viewport: { width: 400, height: 300 } }); let bad = null; page.on('pageerror', e => { bad = e; });
    await page.route('**/*', r => {        // nothing leaves this computer: every address is answered from the studio's own folders
      const p = decodeURIComponent(new URL(r.request().url()).pathname); if (p === '/') return r.fulfill({ contentType: 'text/html', body: '<!doctype html><script type="module">import * as D from "/thumb-draw.js"; window.D = D;</script>' });
      const f = p === '/thumb-draw.js' ? P('app/public/thumb-draw.js') : file(p); if (!f || !fs.existsSync(f)) return r.fulfill({ status: 404, body: '' }); return r.fulfill({ contentType: TYPE[path.extname(f).toLowerCase()], body: fs.readFileSync(f) });
    });
    await page.goto('http://thumb.local/'); await page.waitForFunction(() => window.D, null, { timeout: 15000 }).catch(() => { throw bad || new Error('The drawing code did not start.'); }); return await work(page);
  } finally { await b.close(); }
}
const put = (f, b64) => { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, Buffer.from(b64, 'base64')); return Math.round(fs.statSync(f).size / 1024); };
async function drawOne(page, slug, name) {
  const v = list(slug), r = await page.evaluate(([d, v]) => D.finish(d, v), [read(slug, name), { slug, title: v.title, others: v.others }]);
  const f = path.join(home(slug), `${name}.jpg`), kb = put(f, r.jpg); put(path.join(home(slug), `${name}_sheet.jpg`), r.sheet); return { name, kb, wide: r.wide, notes: r.notes };
}
function use(slug, { name, wide, notes }) { const gone = notes.find(n => /is gone|no picture yet/.test(n.text)); if (gone) throw new Error(`${gone.text} Until then the thumbnail stays as it was.`); const from = path.join(home(slug), `${name}.jpg`); fs.copyFileSync(from, path.join(vdir(slug), wide ? 'thumb-wide.jpg' : 'thumb.jpg')); if (!wide) patchVideo(slug, { cover: name }); }
async function twin(page, slug, name) {    // the same idea for a 1280x720 place: its own design file, so it can be moved around too
  const n = `${name}-wide`; if (!names(slug).includes(n)) write(slug, n, await page.evaluate(([d, v]) => D.toWide(d, v), [read(slug, name), { slug }])); return n;
}
const moments = v => { const F = v.frames, all = F ? F.list || Array.from({ length: F.last - F.first + 1 }, (_, i) => F.first + i) : [], n = Math.min(24, all.length); return Array.from({ length: n }, (_, i) => `frames/f_${String(all[Math.floor((i + .5) * all.length / n)]).padStart(4, '0')}.jpg`); };
export const choice = v => { const l = [...moments(v), ...v.stills.filter(s => !/page_/.test(s)).slice(-24), ...v.pictures.filter(p => /\/moment-/.test(p))]; return l.length ? l : v.pictures; };   // for the starting layouts: the video's own pictures, loaded ones only when there is nothing else

// ---------- what the page may ask ----------
async function body(req, limit) { const got = []; let n = 0; for await (const c of req) { n += c.length; if (n > limit) throw new Error(limit > 1e7 ? 'That picture is bigger than 25 MB.' : 'This design is too big.'); got.push(c); } return Buffer.concat(got); }
export async function post(what, req) {
  let m; if ((m = /^upload\/([a-z0-9-]+)\/(.+)$/.exec(what))) {
    getVideo(m[1]); const b = await body(req, 25e6), h = b.subarray(0, 12).toString('latin1'), ext = h.startsWith('\xff\xd8\xff') ? 'jpg' : h.startsWith('\x89PNG') ? 'png' : h.startsWith('RIFF') && h.endsWith('WEBP') ? 'webp' : null; if (!ext) throw new Error('Please use a JPG, PNG or WebP picture.');
    const n = m[2].replace(/\.[^.]*$/, '').normalize('NFKD').replace(/[^\w-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'picture', d = path.join(home(m[1]), 'pics'); fs.mkdirSync(d, { recursive: true }); let f = `${n}.${ext}`; for (let i = 2; fs.existsSync(path.join(d, f)); i++) f = `${n}-${i}.${ext}`; fs.writeFileSync(path.join(d, f), b); return { src: `thumb/pics/${f}` };
  }
  const b = JSON.parse((await body(req, 3e6)).toString('utf8') || '{}'), slug = b.slug; getVideo(slug);
  if (what === 'list') return list(slug);
  if (what === 'save') { const n = b.name ? named(b.name) : fresh(slug), f = path.join(home(slug), `${n}.json`), on = mt(f); if (b.rev && on && Math.abs(on - b.rev) > 1) return { changed: true, rev: on, design: read(slug, n) }; return { name: n, rev: write(slug, n, b.design) }; }
  if (what === 'remove') { const n = named(b.name), old = path.join(home(slug), 'removed'); fs.mkdirSync(old, { recursive: true }); fs.renameSync(path.join(home(slug), `${n}.json`), path.join(old, `${n}-${Date.now()}.json`)); return {}; }   // kept, not thrown away
  if (what === 'moment') return { src: grab(slug, +b.t) };
  if (what === 'export') return studio(async page => { const r = await drawOne(page, slug, named(b.name)); if (b.use) use(slug, r); return { ...r, url: `/t/${slug}/thumb/${b.name}.jpg` }; });
  throw new Error('That button does nothing.');
}
function grab(slug, t) {                   // a moment of the finished video, when its single frames are gone (it has the captions on it)
  if (!(t >= 0 && t < 36e3)) throw new Error('That is not a moment of the video.'); const d = path.join(home(slug), 'pics'), f = `moment-${t.toFixed(2).replace('.', '-')}.jpg`; fs.mkdirSync(d, { recursive: true });
  if (!fs.existsSync(path.join(d, f))) { const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-ss', String(t), '-i', path.join(vdir(slug), `${slug}.mp4`), '-frames:v', '1', '-q:v', '2', path.join(d, f)], { env: childEnv(), windowsHide: true }); if (r.status || !fs.existsSync(path.join(d, f))) throw new Error('That moment could not be read from the video.'); } return `thumb/pics/${f}`;
}

// ---------- the command ----------
export async function cli(slug, a) {
  getVideo(slug); const on = k => { const i = a.indexOf(k); return i >= 0 ? !!a.splice(i, 1) : false; }, chosen = on('--use'), wide = on('--wide'), what = a[0], rel = f => `videos/${slug}/thumb/${f}`;
  let v = list(slug); if ((!what || what === 'new') && !v.frames && v.video && v.seconds && !v.pictures.some(p => /\/moment-/.test(p))) { for (let k = 0; k < 8; k++) try { grab(slug, v.seconds * (k + .5) / 8); } catch {} v = list(slug); }   // the frames are gone: take moments from the finished video
  const show = r => { console.log(`${rel(`${r.name}.jpg`)} (${r.kb} KB)\n  look at the small sizes with Read: ${rel(`${r.name}_sheet.jpg`)}`); for (const n of r.notes) console.log(`  ${n.bad ? 'FIX ' : 'note'} ${n.text}`); };
  if (!what) {
    for (const d of v.designs) console.log(d.error ? `${d.name}: ${d.error}` : `${d.name}${v.cover === d.name ? ' (the chosen one)' : ''}: ${d.design.look || 'own design'} on ${d.design.pic.src || 'no picture'}, ${d.design.layers.map(l => l.type === 'words' ? `"${l.text}"` : l.type === 'flag' ? `flag ${l.flag}` : l.type).join(', ') || 'nothing on it'}`);
    if (!v.designs.length) console.log(`no designs yet: node studio.mjs thumb ${slug} new "WORD"`); const c = v.choice; if (!c.length) { console.log('no pictures yet: make some with still or render first'); return 1; }
    await studio(async page => put(path.join(home(slug), '_pictures.jpg'), await page.evaluate(([c, s]) => D.overview(c, { slug: s }), [c, slug]))); console.log(`pictures to choose from (each with the name for "src"): ${rel('_pictures.jpg')}\nflags: ${v.flags.join(' ')}`); return 0;
  }
  if (what === 'new') {
    const c = v.choice; if (!c.length) { console.log('no pictures yet: make some with still or render first'); return 1; }
    return studio(async page => { const L = await page.evaluate(([c, o]) => D.starters(c, o), [c, { slug, word: a[1] || '', used: v.others.map(o => o.look).filter(Boolean) }]); for (const d of L) { const n = fresh(slug); write(slug, n, d); show(await drawOne(page, slug, n)); } console.log(`starting points, not results: open the sheets, change the text files in ${rel('')} and draw again`); return 0; });
  }
  const todo = what === 'all' ? v.designs.map(d => d.name) : [named(what)]; if (!todo.length) { console.log('no designs yet'); return 1; }
  return studio(async page => {
    let bad = 0; for (const n of todo) { const r = await drawOne(page, slug, n); show(r); if (r.notes.some(x => x.bad)) bad = 1; if (wide && !r.wide) { const w = await twin(page, slug, n), q = await drawOne(page, slug, w); show(q); if (chosen) use(slug, q); } if (chosen && todo.length === 1) { use(slug, r); console.log(`this is the thumbnail now: videos/${slug}/${r.wide ? 'thumb-wide.jpg' : 'thumb.jpg'}`); } }
    return bad;
  });
}
