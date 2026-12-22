#!/usr/bin/env node
// 3D Shorts Studio: the app. Runs only on this computer (127.0.0.1). No packages needed.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { pipeline } from 'node:stream';
import * as C from './lib/core.mjs';
import * as U from './lib/setup.mjs';
import { turn, agentBusy, stopAgent } from './lib/agent.mjs';
import { channel as readChannel } from '../engine/tools/yt.mjs';
import { parseSSH } from '../engine/tools/cloud.mjs';
const { P } = C, PORT = +process.env.PORT || 4848, ORIGIN = `http://localhost:${PORT}`;

// ---------- state: who said what, open questions, ideas ----------
const SF = P('data/state.json'), st = { chats: {}, ask: {}, ideas: [], niches: [], busy: null, waiting: null, ...C.readJSON(SF, {}) };
if (st.busy) { const w = st.busy.where; st.busy = null; st.ask[w] = resume('The app was closed while Claude was working.'); }
function resume(text) { return { text, gate: 'resume', options: [{ label: 'Continue', detail: 'Pick up where it stopped', recommended: true }] }; }
let doc = null, docT = 0, clients = new Set(), lastSent = '';
const doctor = async force => { if (!doc || force || Date.now() - docT > 60000) { doc = await U.doctor(); docT = Date.now(); } return doc; };
function view() {
  const s = C.getSettings(), keys = C.envFile();
  return { ...st, settings: s, channel: C.getChannel(), keys: Object.fromEntries(C.KEYS.map(k => [k, !!keys[k]])), doctor: doc, install: U.install, job: C.getJob(), videos: C.listVideos(), general: C.generalEstimate(s.lengthSec, s.bench) };
}
const push = () => { const v = JSON.stringify(view()); if (v === lastSent) return; lastSent = v; for (const r of clients) r.write(`data: ${v}\n\n`); };
const save = () => { C.writeJSON(SF, st); push(); };
const add = (where, who, text, kind) => { (st.chats[where] ||= []).push({ who, text, t: Date.now(), ...(kind ? { kind } : {}) }); st.chats[where] = st.chats[where].slice(-120); save(); };
setInterval(() => { if (clients.size) push(); }, 1500).unref();

// ---------- Claude's turns ----------
async function run(where, kind, prompt, session, extra = {}) {
  if (agentBusy() || st.busy) throw new Error('Claude is busy. Wait for it, or press Stop.');
  delete st.ask[where]; st.busy = { where, kind, since: Date.now(), doing: 'Starting' }; save();
  const r = await turn({ kind, prompt, session, onActivity: a => { if (st.busy) { st.busy.doing = a; push(); } }, onSession: id => { if (kind === 'build') try { C.patchVideo(where, { session: id }); } catch {} } }); st.busy = null;
  if (r.stopped) { add(where, 'note', 'Stopped.', kind); st.ask[where] = resume('You stopped Claude.'); save(); return null; }
  if (r.error) { add(where, 'note', r.error, kind); st.ask[where] = { ...resume('Claude could not finish this step.'), retry: { kind, prompt, ...extra } }; save(); return null; }
  if (r.out.say) add(where, 'claude', r.out.say, kind); save(); return r;
}
const who = () => { const c = C.getChannel() || {}; return `Channel: ${c.name || 'not named yet'}${c.link ? ` (${c.link})` : ''}\nNiche: ${c.niche ? `${c.niche.name}: ${c.niche.promise}` : 'not chosen yet'}\nThe owner's three answers: ${(c.answers || []).map((a, i) => `${i + 1}) ${a}`).join('  ') || 'none'}\nTheir recent videos: ${(c.videos || []).slice(0, 12).map(v => `"${v.title}" (${v.views} views)`).join(', ') || 'none yet'}${c.notes ? `\nWhat their numbers say: ${c.notes}` : ''}`; };
async function doNiche() {
  const r = await run('setup', 'niche', `Use the shorts3d skill (read references/niche.md). Propose exactly 3 niches for this YouTube Shorts channel, made as 3D story videos in Blender.\n\n${who()}\n\nCheck the real demand first: a few quick searches for channels and Shorts in each direction, with view counts. Build on what already works on their channel. Keep it to about 10 searches. Be honest about the downside of each.`);
  if (r) { st.niches = r.out.niches; save(); }
}
async function doIdeas(text, unique) {
  const seen = C.readJSON(P('channel/ideas-seen.json'), []), made = C.listVideos().map(v => v.title), think = C.getSettings().lengthSec; if (text) add('ideas', 'you', text);
  const r = await run('ideas', 'ideas', `Use the shorts3d skill (read references/ideas.md). Give the owner new video ideas for a Short of about ${think} seconds.\n\n${who()}\n\nWhat they typed: ${text || '(nothing: surprise them, inside the niche)'}\n${unique ? 'UNIQUE STORIES ONLY is ON: every idea must score 8 or more. Dig in the untold sources the skill lists, and drop any story that already has a popular Short.' : 'A story others have told is fine if our angle is clearly better. Say who told it.'}\nCheck every idea against YouTube before you show it: node studio.mjs yt search "words".\nAlready shown or made, never repeat: ${[...made, ...seen].slice(-80).join(' | ') || 'none'}\nKeep it to about five minutes: a long list from what you know, about 15 searches in all, and check only the best six properly. Do not build anything.`);
  if (r) { st.ideas = r.out.ideas.map((x, i) => ({ ...x, id: `${Date.now().toString(36)}${i}` })); C.writeJSON(P('channel/ideas-seen.json'), [...seen, ...st.ideas.map(x => x.title)].slice(-300)); save(); }
}
const AUTO = () => C.getSettings().auto ? 'AUTO MODE is ON: the owner answers nothing between steps, the app picks your recommended option. Judge your own work harder, as they would.' : 'AUTO MODE is OFF: stop and ask at each gate (script, look, final).';
async function after(slug, r) {             // what follows a build turn: a question, a job to wait for, or the end
  if (!r) return; const o = r.out;
  if (o.next === 'job') { const j = C.getJob(); if (j?.slug === slug && j.status === 'running') { st.waiting = { slug, id: j.id || j.started }; return save(); } return jobDone(slug, j); }
  if (o.next === 'done') { C.patchVideo(slug, { stage: 'done' }); return save(); }
  st.ask[slug] = o.ask?.options?.length ? o.ask : { text: 'What next?', gate: 'other', options: [{ label: 'Continue', detail: 'Go on with the next step', recommended: true }] }; save();
  await autoPick(slug);
}
async function autoPick(slug) {             // auto mode answers script, look, photo and final questions; money and anything unexpected always wait for a person
  const a = st.ask[slug]; if (!C.getSettings().auto || !a || !['script', 'look', 'archive', 'final'].includes(a.gate)) return;
  const pick = a.options.find(x => x.recommended) || a.options[0]; add(slug, 'note', `Auto mode picked: ${pick.label}`); await build(slug, `Auto mode picked your recommended answer: "${pick.label}".`);
}
const autoTurns = {};
async function build(slug, msg) {
  const v = C.getVideo(slug); if (C.getSettings().auto && (autoTurns[slug] = (autoTurns[slug] || 0) + 1) > 30) { st.ask[slug] = resume('Auto mode has taken 30 steps on this video, so it paused for you to look.'); autoTurns[slug] = 0; return save(); }
  await after(slug, await run(slug, 'build', `${msg}\n\n${AUTO()}`, v.session));
}
const jobDone = (slug, j) => { st.waiting = null; const ok = j?.status === 'done'; add(slug, 'note', !j ? 'No job is running.' : ok ? j.note : j.status === 'stopped' ? `The ${j.kind} was stopped.` : `The ${j.kind} failed.`); if (j?.status === 'stopped') { st.ask[slug] = resume('You stopped it. Finished frames are kept.'); return save(); }
  return build(slug, !j ? 'No job is running. Start it with node studio.mjs, then answer with next = "job".' : ok ? `The ${j.kind} finished: ${j.note} Go on with the next step.` : `The ${j.kind} failed: ${j.error}\nRead videos/${slug}/logs/${j.kind}.log, fix the cause, and start it again.`).catch(e => add(slug, 'note', e.message)); };
setInterval(() => { if (!st.waiting || st.busy) return; const j = C.getJob(); if (!j || j.status !== 'running') jobDone(st.waiting.slug, j); }, 2000).unref();
const slugOf = t => { let b = t.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').split('-').slice(0, 4).join('-').slice(0, 30) || 'video', s = b, i = 2; while (fs.existsSync(path.join(C.VIDEOS, s))) s = `${b}-${i++}`; return s; };

// ---------- the API ----------
const text = (v, n = 2000) => String(v ?? '').slice(0, n).trim(), later = p => { p.catch(e => { st.busy = null; add('setup', 'note', e.message); }); return {}; }, free = () => { if (st.busy) throw new Error('Claude is busy. Wait for it, or press Stop.'); };
const startJob = (kind, slug) => { if (C.getJob()?.status === 'running') throw new Error('Something is already rendering.'); const k = spawn(process.execPath, [P('engine/tools/job.mjs'), kind, slug || '-'], { cwd: C.ROOT, detached: true, stdio: 'ignore', windowsHide: true, env: C.childEnv() }); C.writeJSON(C.JOB, { kind, slug: slug || null, status: 'running', pid: k.pid, started: Date.now(), step: 'Starting', pct: 0 }); k.unref(); };
const API = {
  doctor: async () => { await doctor(true); }, install: () => later(U.installMissing(push).then(() => doctor(true)).then(push)), signin: () => U.openSignIn(),
  key: async b => { C.saveKey(text(b.name, 40), text(b.value, 300)); return b.value ? U.testKey(b.name) : { ok: true, text: 'removed' }; }, voices: async () => ({ list: await U.elevenVoices() }),
  settings: b => { const o = {}; for (const k of ['auto', 'unique', 'runpod', 'setupDone']) if (typeof b[k] === 'boolean') o[k] = b[k]; if ([30, 45, 60, 90, 120, 180].includes(b.lengthSec)) o.lengthSec = b.lengthSec; if (['opus', 'sonnet', 'fable'].includes(b.model)) o.model = b.model; if (b.voice && ['kokoro', 'elevenlabs'].includes(b.voice.engine) && /^\w{3,40}$/.test(b.voice.id)) o.voice = { engine: b.voice.engine, id: b.voice.id }; C.saveSettings(o);
    if (b.auto === true && !st.busy && !st.waiting) { const slug = C.listVideos().map(v => v.slug).find(k => ['script', 'look', 'archive', 'final'].includes(st.ask[k]?.gate)); if (slug) later(autoPick(slug)); } },
  'channel/read': async b => { const c = await readChannel(text(b.link, 300)); C.saveChannel({ ...(C.getChannel() || {}), name: c.name, handle: c.handle, link: c.url, image: c.image, about: c.about, subs: c.subs, videos: c.videos }); },
  'channel/save': b => { if (!text(b.name, 80)) throw new Error('Type a name first'); C.saveChannel({ ...(C.getChannel() || {}), name: text(b.name, 80), ...(b.fresh ? { link: null, handle: null, image: null, videos: [], subs: null, about: '', notes: '' } : {}) }); },
  'channel/chrome': () => { free(); return later((async () => { const r = await run('setup', 'channel', 'Use the Claude in Chrome tools (load them with ToolSearch if needed) to read which YouTube channel this person is signed in to. Open a NEW tab at https://studio.youtube.com and read the page text: channel name, subscribers, and the numbers of the latest videos. If it opens on the wrong page, https://www.youtube.com/account shows the channel name. Only read. Never click, type, post or change anything, and never read any other tab. If nobody is signed in, or Chrome is not connected, answer found = false and say in one sentence what to do.'); if (!r?.out.found) return; const o = r.out; let c = null; if (o.link || o.handle) try { c = await readChannel(o.link || o.handle); } catch {} C.saveChannel({ ...(C.getChannel() || {}), name: o.name || c?.name, handle: o.handle || c?.handle, link: c?.url || o.link || null, image: c?.image || null, subs: o.subs || c?.subs, about: o.about || c?.about || '', notes: o.notes, videos: c?.videos || [] }); push(); })()); },
  niche: b => { free(); const a = (b.answers || []).slice(0, 3).map(x => text(x, 400)); if (a.length < 3 || a.some(x => !x)) throw new Error('Answer the three questions first'); C.saveChannel({ ...(C.getChannel() || { name: '' }), answers: a }); st.niches = []; return later(doNiche()); },
  'niche/pick': b => { const n = b.own ? { name: text(b.own, 80), promise: text(b.own, 300), own: true } : st.niches[+b.i]; if (!n) throw new Error('Pick one'); C.saveChannel({ ...C.getChannel(), niche: n }); },
  bench: () => startJob('bench'), ideas: b => { free(); return later(doIdeas(text(b.text), !!b.unique)); },
  build: b => {
    free(); const x = st.ideas.find(i => i.id === b.id); if (!x) throw new Error('That idea is gone: ask for new ones'); if ([30, 45, 60, 90, 120, 180].includes(b.lengthSec)) C.saveSettings({ lengthSec: b.lengthSec }); const s = C.getSettings(), slug = slugOf(x.title);
    fs.mkdirSync(path.join(C.VIDEOS, slug, 'stills'), { recursive: true }); for (const f of fs.readdirSync(P('engine/template'), { recursive: true })) { const src = P('engine/template', f); if (!fs.statSync(src).isFile()) continue; const o = path.join(C.VIDEOS, slug, f); fs.mkdirSync(path.dirname(o), { recursive: true }); fs.writeFileSync(o, fs.readFileSync(src, 'utf8').replaceAll('TITLE', x.title.replace(/[`$\\<>]/g, '')).replaceAll('SLUGNAME', slug)); }
    C.writeJSON(path.join(C.VIDEOS, slug, 'video.json'), { title: x.title, idea: x, stage: 'script', sets: ['build'], created: Date.now(), lengthSec: s.lengthSec }); st.ideas = st.ideas.filter(i => i.id !== x.id); save(); if (text(b.note)) add(slug, 'you', text(b.note));
    later(build(slug, `Use the shorts3d skill and follow it step by step. The owner picked and confirmed this idea. Build it in videos/${slug}/ (already created from the template).\n\n${who()}\n\nThe idea:\n${JSON.stringify(x, null, 1)}\n\nLength: about ${s.lengthSec} seconds. Voice: ${s.voice.engine} (${s.voice.id}). Computer: ${doc?.gpu?.name || 'unknown GPU'}, test frame ${s.bench ? s.bench.secPerFrame + ' s' : 'not measured'} (RTX 3070 = 0.43 s).${text(b.note) ? `\nThe owner adds: ${text(b.note)}` : ''}\n\nStart with the facts and the script: about 15 searches and page reads in all, then ask the owner about the script.`)); return { slug };
  },
  answer: b => { free(); const w = text(b.where, 60), a = st.ask[w], t = text(b.text); if (!t) throw new Error('Say something first'); add(w, 'you', t); if (w === 'ideas') return later(a?.retry && t === 'Continue' ? doIdeas('', C.getSettings().unique) : doIdeas(t, C.getSettings().unique)); if (w === 'setup') { delete st.ask.setup; save(); return a?.retry?.kind === 'niche' ? later(doNiche()) : {}; } autoTurns[w] = 0; return later(build(w, a ? `The owner answered "${a.text}" with: ${t}` : `The owner says: ${t}`)); },
  stop: () => ({ stopped: stopAgent() }), 'job/stop': () => ({ stopped: U.stopJob() }),
  'job/again': b => { C.getVideo(b.slug); startJob('render', b.slug); st.waiting = { slug: b.slug }; delete st.ask[b.slug]; save(); },
  cloud: b => { C.getVideo(b.slug); if (!C.getSettings().runpod) throw new Error('Turn on RunPod in Setup first'); parseSSH(b.ssh); const rate = +b.rate, capUsd = +b.cap; if (!(rate > 0 && rate < 20 && capUsd > 0 && capUsd <= 50)) throw new Error('Fill in the price per hour and your spending cap (up to $50)'); if (C.getJob()?.status === 'running') throw new Error('Stop the render on this computer first: finished frames are kept.'); C.writeJSON(P('data/cloud.json'), { slug: b.slug, ssh: text(b.ssh, 400), rate, capUsd, approved: Date.now() }); startJob('cloud', b.slug); st.waiting = { slug: b.slug }; delete st.ask[b.slug]; save(); },
  open: b => { const d = C.vdir(b.slug); spawn(C.WIN ? 'explorer' : C.MAC ? 'open' : 'xdg-open', [d], { detached: true, stdio: 'ignore' }).unref(); },
  sample: async b => { const id = text(b.id, 40); if (!/^[a-z]{2}_[a-z]+$/.test(id)) throw new Error('unknown voice'); const f = P('data/samples', `${id}.wav`); if (!fs.existsSync(f)) { fs.mkdirSync(path.dirname(f), { recursive: true }); const code = 'import os,sys,soundfile as sf\nfrom kokoro_onnx import Kokoro\nm=os.environ["KOKORO_DIR"]\na,r=Kokoro(m+"/kokoro-v1.0.onnx",m+"/voices-v1.0.bin").create("This jet is a fake. And it fooled the best spy planes in the world.",voice=sys.argv[1],speed=1.1,lang="en-gb" if sys.argv[1][0]=="b" else "en-us")\nsf.write(sys.argv[2],a,r)'; await new Promise((y, n) => { const k = spawn(C.PY() || 'python', ['-c', code, id, f], { env: C.childEnv(), windowsHide: true }); k.on('error', n); k.on('close', x => x === 0 ? y() : n(new Error('the voice could not be played: install the free voice first'))); }); } return { url: `/sample/${id}.wav` }; },
};

// ---------- http ----------
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.jpg': 'image/jpeg', '.png': 'image/png', '.mp4': 'video/mp4', '.wav': 'audio/wav', '.ttf': 'font/ttf', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.md': 'text/plain; charset=utf-8', '': 'text/plain; charset=utf-8' };
function send(req, res, f, cache) {
  let s; try { s = fs.statSync(f); if (!s.isFile()) throw 0; } catch { res.writeHead(404).end('not found'); return; }
  const h = { 'Content-Type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', 'Cache-Control': cache ? 'max-age=86400' : 'no-cache', 'X-Content-Type-Options': 'nosniff', 'Accept-Ranges': 'bytes' }, m = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range || '');
  if (m && s.size) { const a = m[1] ? +m[1] : Math.max(0, s.size - +m[2]), b = Math.min(m[1] && m[2] ? +m[2] : s.size - 1, s.size - 1, a + 2 ** 21);   /* small pieces: a paused player must not keep the file open, or Windows refuses to replace it */ if (a > b) { res.writeHead(416, { 'Content-Range': `bytes */${s.size}` }).end(); return; } res.writeHead(206, { ...h, 'Content-Range': `bytes ${a}-${b}/${s.size}`, 'Content-Length': b - a + 1 }); pipeline(fs.createReadStream(f, { start: a, end: b }), res, () => {}); }
  else { res.writeHead(200, { ...h, 'Content-Length': s.size }); pipeline(fs.createReadStream(f), res, () => {}); }
}
const HOSTS = [`localhost:${PORT}`, `127.0.0.1:${PORT}`];
const server = http.createServer(async (req, res) => {
  try {
    if (!HOSTS.includes(req.headers.host)) { res.writeHead(403).end(); return; }                               // only this computer's own browser, only by this name
    const p = decodeURIComponent(new URL(req.url, ORIGIN).pathname);
    if (req.method === 'POST' && p.startsWith('/api/')) {
      if (req.headers['x-studio'] !== '1' || (req.headers.origin && !HOSTS.some(h => req.headers.origin === `http://${h}`))) { res.writeHead(403).end(); return; }   // other web pages cannot press our buttons
      const fn = Object.hasOwn(API, p.slice(5)) && API[p.slice(5)]; if (!fn) { res.writeHead(404).end(); return; } let b = ''; for await (const c of req) { b += c; if (b.length > 1e5) throw new Error('too long'); }
      const r = await fn(b ? JSON.parse(b) : {}); push(); res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify(r || {})); return;
    }
    if (req.method !== 'GET') { res.writeHead(405).end(); return; }
    if (p === '/api/events') { res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache', Connection: 'keep-alive' }); clients.add(res); res.write(`data: ${JSON.stringify(view())}\n\n`); req.on('close', () => clients.delete(res)); if (!doc) doctor().then(push); return; }
    let m; if ((m = /^\/v\/([a-z0-9-]+)\/((?:stills|frames)\/[\w.-]+\.(?:jpg|png)|thumb\.jpg|COPY\.md|CREDITS|([a-z0-9-]+)\.mp4)$/.exec(p)) && !m[2].includes('..')) return send(req, res, path.join(C.vdir(m[1]), m[2]), false);
    if ((m = /^\/sample\/([a-z]{2}_[a-z]+\.wav)$/.exec(p))) return send(req, res, P('data/samples', m[1]), true); if ((m = /^\/fonts\/([\w-]+\.ttf)$/.exec(p))) return send(req, res, P('assets/fonts', m[1]), true);
    if (p === '/' || /^\/[\w-]+\.(html|js|css|svg)$/.test(p)) return send(req, res, P('app/public', p === '/' ? 'index.html' : p.slice(1)), false); res.writeHead(404).end('not found');
  } catch (e) { if (!res.headersSent) res.writeHead(400, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ error: e.message })); }
});
const openUI = () => { if (process.argv.includes('--open') && !process.env.NO_OPEN) spawn(C.WIN ? 'explorer' : C.MAC ? 'open' : 'xdg-open', [ORIGIN], { detached: true, stdio: 'ignore' }).unref(); };
server.on('error', e => { if (e.code === 'EADDRINUSE') { console.log(`The studio is already open: ${ORIGIN}`); openUI(); setTimeout(() => process.exit(0), 500); } else throw e; });
server.listen(PORT, '127.0.0.1', () => { console.log(`\n  3D Shorts Studio is open at ${ORIGIN}\n  Keep this window open while you work. Close it to stop.\n`); openUI(); doctor().catch(() => {}); });
