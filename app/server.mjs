#!/usr/bin/env node
// 3D Shorts Studio: the app. Runs only on this computer (127.0.0.1). No packages needed.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { randomBytes, timingSafeEqual } from 'node:crypto';
import { spawn } from 'node:child_process';
import { pipeline } from 'node:stream';
import * as C from './lib/core.mjs';
import * as U from './lib/setup.mjs';
import * as V from './lib/look.mjs';
import * as T from './lib/thumb.mjs';
import * as K from './lib/comments.mjs';
import { turn, agentBusy, stopAgent, stopSmall } from './lib/agent.mjs';
import { channel as readChannel } from '../engine/tools/yt.mjs';
import { parseSSH } from '../engine/tools/cloud.mjs';
import { ensureLessons, readLessons, saveNumbers, addLesson } from '../engine/tools/lessons.mjs';
const { P } = C, PORT = +process.env.PORT || 4848, ORIGIN = `http://localhost:${PORT}`;

// ---------- state: who said what, open questions, ideas ----------
const SF = P('data/state.json'), st = { chats: {}, ask: {}, ideas: [], niches: [], busy: null, waiting: null, ...C.readJSON(SF, {}) };
if (st.busy) { const w = st.busy.where; st.busy = null; st.ask[w] = resume('The app was closed while Claude was working.'); }
function resume(text) { return { text, gate: 'resume', options: [{ label: 'Continue', detail: 'Pick up where it stopped', recommended: true }] }; }
let doc = null, docT = 0, clients = new Set(), lastSent = '', films = [], learned = {}, reading = null;
const SAVED = P('channel/ideas-saved.json'), saved = () => C.readJSON(SAVED, []);
const doctor = async force => { if (!doc || force || Date.now() - docT > 60000) { doc = await U.doctor(); docT = Date.now(); } return doc; };
const atWork = slug => st.busy?.where === slug || st.waiting?.slug === slug, refresh = () => reading ||= (async () => { films = await V.videos(new Set([st.busy?.where, st.waiting?.slug, C.getJob()?.slug])); learned = Object.fromEntries(readLessons().map(l => [l.slug, l])); })().finally(() => { reading = null; });
const groupOf = v => v.hold ? 'hold' : v.posted ? 'posted' : st.ask[v.slug] || atWork(v.slug) || !v.final || !['', 'done'].includes(v.stage) ? 'making' : 'finished';
const dueOf = v => { const h = v.posted ? (Date.now() - v.posted.at) / 36e5 : 0, n = h > 720 ? null : [['7d', 168], ['48h', 48], ['24h', 24]].find(([, x]) => h >= x)?.[0]; return n && !learned[v.slug]?.checks?.[n] ? n : null; };   // which numbers the owner can look up now (nobody is asked after a month)
function view() {
  const s = C.getSettings(), keys = C.envFile();
  return { ...st, settings: s, channel: C.getChannel(), keys: Object.fromEntries(C.KEYS.map(k => [k, !!keys[k]])), doctor: doc, install: U.install, job: C.getJob(), videos: films.map(v => ({ ...v, group: groupOf(v), due: dueOf(v), learned: learned[v.slug] || null, tube: tube(v), stats: K.numbers(tube(v)) })), saved: saved(), general: C.generalEstimate(s.lengthSec, s.bench) };
}
const push = () => { const v = JSON.stringify(view()); if (v === lastSent) return; lastSent = v; for (const r of clients) r.write(`data: ${v}\n\n`); };
const save = () => { C.writeJSON(SF, st); push(); };
const add = (where, who, text, kind) => { (st.chats[where] ||= []).push({ who, text, t: Date.now(), ...(kind ? { kind } : {}) }); st.chats[where] = st.chats[where].slice(-120); save(); };
setInterval(() => { if (clients.size) refresh().then(push).catch(e => console.error(e.message)); }, 1500).unref();

// ---------- Claude's turns ----------
async function run(where, kind, prompt, session, extra = {}) {
  if (agentBusy() || st.busy) throw new Error('Claude is busy. Wait for it, or press Stop.');
  delete st.ask[where]; st.busy = { where, kind, since: Date.now(), doing: 'Starting' }; save();
  const r = await turn({ kind, prompt, session, onActivity: a => { if (st.busy) { st.busy.doing = a; push(); } }, onSession: id => { if (kind === 'build') try { C.patchVideo(where, { session: id }); } catch {} } }); st.busy = null;
  if (r.stopped) { add(where, 'note', 'Stopped.', kind); st.ask[where] = resume('You stopped Claude.'); save(); return null; }
  if (r.error) { add(where, 'note', r.error, kind); st.ask[where] = { ...resume('Claude could not finish this step.'), retry: { kind, prompt, ...extra } }; save(); return null; }
  if (r.out.say) add(where, 'claude', r.out.say, kind); save(); return r;
}
const who = () => { const c = C.getChannel() || {}; return `Channel: ${c.name || 'not named yet'}${c.link ? ` (${c.link})` : ''}\nNiche: ${c.niche ? `${c.niche.name}: ${c.niche.promise}` : 'not chosen yet'}\nThe owner's three answers: ${(c.answers || []).map((a, i) => `${i + 1}) ${a}`).join('  ') || 'none'}\nTheir recent videos: ${(c.videos || []).slice(0, 12).map(v => `"${v.title}" (${v.views} views)`).join(', ') || 'none yet'}${c.notes ? `\nWhat their numbers say: ${c.notes}` : ''}${Object.keys(learned).length ? '\nWhat their own videos taught: read channel/LESSONS.md first.' : ''}`; };
async function doNiche() {
  const r = await run('setup', 'niche', `Use the shorts3d skill (read references/niche.md). Propose exactly 3 niches for this YouTube Shorts channel, made as 3D story videos in Blender.\n\n${who()}\n\nCheck the real demand first: a few quick searches for channels and Shorts in each direction, with view counts. Build on what already works on their channel. Keep it to about 10 searches. Be honest about the downside of each.`);
  if (r) { st.niches = r.out.niches; save(); }
}
async function doIdeas(text, unique) {
  const seen = C.readJSON(P('channel/ideas-seen.json'), []), made = [...films, ...saved()].map(v => v.title).filter(Boolean), think = C.getSettings().lengthSec; if (text) add('ideas', 'you', text);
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
const autoTurns = {}, JOBS = { render: 'render', cloud: 'render', build: 'final build', rough: 'small moving version' };
async function build(slug, msg) {
  const v = C.getVideo(slug); if (C.getSettings().auto && (autoTurns[slug] = (autoTurns[slug] || 0) + 1) > 30) { st.ask[slug] = resume('Auto mode has taken 30 steps on this video, so it paused for you to look.'); autoTurns[slug] = 0; return save(); }
  await after(slug, await run(slug, 'build', `${msg}\n\n${AUTO()}`, v.session));
}
const jobDone = (slug, j) => { st.waiting = null; const ok = j?.status === 'done', what = JOBS[j?.kind] || j?.kind; add(slug, 'note', !j ? 'No job is running.' : ok ? j.note : j.status === 'stopped' ? `The ${what} was stopped.` : `The ${what} failed.`); if (j?.status === 'stopped') { st.ask[slug] = resume('You stopped it. Finished frames are kept.'); return save(); }
  return build(slug, !j ? 'No job is running. Start it with node studio.mjs, then answer with next = "job".' : ok ? `The ${what} finished: ${j.note} Go on with the next step.` : `The ${what} failed: ${j.error}\nRead videos/${slug}/logs/${j.kind}.log, fix the cause, and start it again.`).catch(e => add(slug, 'note', e.message)); };
setInterval(() => { if (!st.waiting || st.busy) return; const j = C.getJob(); if (!j || j.status !== 'running') jobDone(st.waiting.slug, j); }, 2000).unref();
const slugOf = t => { let b = t.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').split('-').slice(0, 4).join('-').slice(0, 30) || 'video', s = b, i = 2; while (fs.existsSync(path.join(C.VIDEOS, s))) s = `${b}-${i++}`; return s; };

// ---------- the API ----------
const text = (v, n = 2000) => String(v ?? '').slice(0, n).trim(), later = p => { p.catch(e => { st.busy = null; add('setup', 'note', e.message); }); return {}; }, free = () => { if (st.busy) throw new Error('Claude is busy. Wait for it, or press Stop.'); };
const startJob = (kind, slug) => { if (C.getJob()?.status === 'running') throw new Error('Something is already rendering.'); const k = spawn(process.execPath, [P('engine/tools/job.mjs'), kind, slug || '-'], { cwd: C.ROOT, detached: true, stdio: 'ignore', windowsHide: true, env: C.childEnv() }); C.writeJSON(C.JOB, { kind, slug: slug || null, status: 'running', pid: k.pid, started: Date.now(), step: 'Starting', pct: 0 }); k.unref(); };
const keep = fn => { C.writeJSON(SAVED, fn(saved())); };
const tube = v => K.videoId(v?.posted?.link), out = v => v?.posted && v.posted.at <= Date.now(), film = b => films.find(v => v.slug === b.slug), onTube = b => { const v = film(b); if (!out(v) || !tube(v)) throw new Error('This video is not on YouTube yet.'); return tube(v); };
const API = {
  doctor: async () => { await doctor(true); }, install: () => later(U.installMissing(push).then(() => doctor(true)).then(push)), signin: () => U.openSignIn(),
  key: async b => { C.saveKey(text(b.name, 40), text(b.value, 300)); return b.value ? U.testKey(b.name) : { ok: true, text: 'removed' }; }, voices: async () => ({ list: await U.elevenVoices() }),
  settings: b => { const o = {}; for (const k of ['auto', 'unique', 'runpod', 'setupDone']) if (typeof b[k] === 'boolean') o[k] = b[k]; if ([30, 45, 60, 90, 120, 180].includes(b.lengthSec)) o.lengthSec = b.lengthSec; if (['opus', 'sonnet', 'fable'].includes(b.model)) o.model = b.model; if (b.voice && ['kokoro', 'elevenlabs'].includes(b.voice.engine) && /^\w{3,40}$/.test(b.voice.id)) o.voice = { engine: b.voice.engine, id: b.voice.id }; C.saveSettings(o);
    if (b.auto === true && !st.busy && !st.waiting) { const slug = films.find(v => !v.hold && ['script', 'look', 'archive', 'final'].includes(st.ask[v.slug]?.gate))?.slug; if (slug) later(autoPick(slug)); } },
  'channel/read': async b => { const c = await readChannel(text(b.link, 300)); C.saveChannel({ ...(C.getChannel() || {}), name: c.name, handle: c.handle, link: c.url, image: c.image, about: c.about, subs: c.subs, videos: c.videos }); },
  'channel/save': b => { if (!text(b.name, 80)) throw new Error('Type a name first'); C.saveChannel({ ...(C.getChannel() || {}), name: text(b.name, 80), ...(b.fresh ? { link: null, handle: null, image: null, videos: [], subs: null, about: '', notes: '' } : {}) }); },
  'channel/chrome': () => { free(); return later((async () => { const r = await run('setup', 'channel', 'Use the Claude in Chrome tools (load them with ToolSearch if needed) to read which YouTube channel this person is signed in to. Open a NEW tab at https://studio.youtube.com and read the page text: channel name, subscribers, and the numbers of the latest videos. If it opens on the wrong page, https://www.youtube.com/account shows the channel name. Only read. Never click, type, post or change anything, and never read any other tab. If nobody is signed in, or Chrome is not connected, answer found = false and say in one sentence what to do.'); if (!r?.out.found) return; const o = r.out; let c = null; if (o.link || o.handle) try { c = await readChannel(o.link || o.handle); } catch {} C.saveChannel({ ...(C.getChannel() || {}), name: o.name || c?.name, handle: o.handle || c?.handle, link: c?.url || o.link || null, image: c?.image || null, subs: o.subs || c?.subs, about: o.about || c?.about || '', notes: o.notes, videos: c?.videos || [] }); push(); })()); },
  niche: b => { free(); const a = (b.answers || []).slice(0, 3).map(x => text(x, 400)); if (a.length < 3 || a.some(x => !x)) throw new Error('Answer the three questions first'); C.saveChannel({ ...(C.getChannel() || { name: '' }), answers: a }); st.niches = []; return later(doNiche()); },
  'niche/pick': b => { const n = b.own ? { name: text(b.own, 80), promise: text(b.own, 300), own: true } : st.niches[+b.i]; if (!n) throw new Error('Pick one'); C.saveChannel({ ...C.getChannel(), niche: n }); },
  bench: () => startJob('bench'), ideas: b => { free(); return later(doIdeas(text(b.text), !!b.unique)); },
  build: async b => {
    free(); const x = st.ideas.find(i => i.id === b.id) || saved().find(i => i.id === b.id && !i.note); if (!x) throw new Error('That idea is gone: ask for new ones'); if ([30, 45, 60, 90, 120, 180].includes(b.lengthSec)) C.saveSettings({ lengthSec: b.lengthSec }); const s = C.getSettings(), slug = slugOf(x.title);
    fs.mkdirSync(path.join(C.VIDEOS, slug, 'stills'), { recursive: true }); for (const f of fs.readdirSync(P('engine/template'), { recursive: true })) { const src = P('engine/template', f); if (!fs.statSync(src).isFile()) continue; const o = path.join(C.VIDEOS, slug, f); fs.mkdirSync(path.dirname(o), { recursive: true }); fs.writeFileSync(o, fs.readFileSync(src, 'utf8').replaceAll('TITLE', x.title.replace(/[`$\\<>]/g, '')).replaceAll('SLUGNAME', slug)); }
    C.writeJSON(path.join(C.VIDEOS, slug, 'video.json'), { title: x.title, idea: x, stage: 'script', sets: ['build'], created: Date.now(), lengthSec: s.lengthSec }); st.ideas = st.ideas.filter(i => i.id !== x.id); keep(l => l.filter(i => i.id !== x.id)); await refresh(); save(); if (text(b.note)) add(slug, 'you', text(b.note));
    later(build(slug, `Use the shorts3d skill and follow it step by step. The owner picked and confirmed this idea. Build it in videos/${slug}/ (already created from the template).\n\n${who()}\n\nThe idea:\n${JSON.stringify({ ...x, at: undefined, star: undefined }, null, 1)}\n\nLength: about ${s.lengthSec} seconds. Voice: ${s.voice.engine} (${s.voice.id}). Computer: ${doc?.gpu?.name || 'unknown GPU'}, test frame ${s.bench ? s.bench.secPerFrame + ' s' : 'not measured'} (RTX 3070 = 0.43 s).${text(b.note) ? `\nThe owner adds: ${text(b.note)}` : ''}\n\nStart with the facts and the script: about 15 searches and page reads in all, then ask the owner about the script.`)); return { slug };
  },
  answer: b => { free(); const w = text(b.where, 60), a = st.ask[w], t = text(b.text); if (!t) throw new Error('Say something first'); add(w, 'you', t); if (w === 'ideas') return later(a?.retry && t === 'Continue' ? doIdeas('', C.getSettings().unique) : doIdeas(t, C.getSettings().unique)); if (w === 'setup') { delete st.ask.setup; save(); return a?.retry?.kind === 'niche' ? later(doNiche()) : {}; } if (C.getVideo(w).hold) C.patchVideo(w, { hold: null }); autoTurns[w] = 0; return later(build(w, a ? `The owner answered "${a.text}" with: ${t}` : `The owner says: ${t}`)); },
  stop: () => ({ stopped: stopAgent() }), 'job/stop': () => ({ stopped: U.stopJob() }),
  'job/again': b => { C.getVideo(b.slug); startJob('render', b.slug); st.waiting = { slug: b.slug }; delete st.ask[b.slug]; save(); },
  cloud: b => { C.getVideo(b.slug); if (!C.getSettings().runpod) throw new Error('Turn on RunPod in Setup first'); parseSSH(b.ssh); const rate = +b.rate, capUsd = +b.cap; if (!(rate > 0 && rate < 20 && capUsd > 0 && capUsd <= 50)) throw new Error('Fill in the price per hour and your spending cap (up to $50)'); if (C.getJob()?.status === 'running') throw new Error('Stop the render on this computer first: finished frames are kept.'); C.writeJSON(P('data/cloud.json'), { slug: b.slug, ssh: text(b.ssh, 400), rate, capUsd, approved: Date.now() }); startJob('cloud', b.slug); st.waiting = { slug: b.slug }; delete st.ask[b.slug]; save(); },
  'video/posted': b => { const v = C.getVideo(b.slug), l = text(b.link, 300), at = +b.at; if (b.undo) { C.patchVideo(b.slug, { posted: null }); return; } let u; try { u = new URL(/^https?:\/\//i.test(l) ? l : `https://${l}`); } catch { throw new Error('Paste the link of the video first'); }
    if (!/^(?:(?:www|m|studio)\.)?(?:youtube\.com|youtu\.be|tiktok\.com|instagram\.com|facebook\.com)$|^vm\.tiktok\.com$|^fb\.watch$/i.test(u.hostname)) throw new Error('That is not a link to YouTube, TikTok, Instagram or Facebook'); if (/youtu/i.test(u.hostname) && !K.videoId(u.href)) throw new Error('That is a YouTube link, but not of a video. Open the video there and copy its link');
    if (!(at > 1262304000000 && at < Date.now() + 366 * 864e5)) throw new Error('Choose the day and time it went out'); C.patchVideo(b.slug, { posted: { link: `https://${u.host}${u.pathname}${K.videoId(u.href) && u.searchParams.get('v') ? `?v=${K.videoId(u.href)}` : ''}`, at }, hold: null, ...(v.stage !== 'done' && !atWork(b.slug) ? { stage: 'done' } : {}) }); if (!atWork(b.slug)) delete st.ask[b.slug]; save(); },
  'video/hold': b => { C.getVideo(b.slug); if (b.on && atWork(b.slug)) throw new Error('Something is still running for this video. Press Stop first.'); C.patchVideo(b.slug, { hold: b.on ? { since: Date.now(), note: text(b.note, 200) } : null }); },
  'video/numbers': b => { const v = C.getVideo(b.slug); saveNumbers(b.slug, v.title, { after: text(b.after, 5), views: text(b.views, 20), stayed: text(b.stayed, 20), watched: text(b.watched, 20), likes: text(b.likes, 20), comments: text(b.comments, 20), ...(v.posted ? { posted: new Intl.DateTimeFormat('sv-SE', { dateStyle: 'short' }).format(v.posted.at) } : {}) }); },
  'video/lesson': b => { const v = C.getVideo(b.slug), t = text(b.text, 600); if (!t) throw new Error('Write the lesson first'); addLesson(b.slug, v.title, t); },
  'idea/save': b => { const x = st.ideas.find(i => i.id === b.id), t = text(b.note, 1500); if (!x && !t) throw new Error('Write your idea in the box first'); keep(l => x && l.some(i => i.id === x.id) ? l : [{ ...(x || { id: Date.now().toString(36), title: t.split('\n')[0].slice(0, 90), note: t }), at: Date.now(), star: false }, ...l].slice(0, 500)); },
  'idea/star': b => keep(l => l.map(i => i.id === b.id ? { ...i, star: !i.star } : i)), 'idea/delete': b => keep(l => l.filter(i => i.id !== b.id)),
  'youtube/stats': async () => { try { await K.stats(films.filter(out).map(tube).filter(Boolean)); } catch {} push(); }, comments: b => K.list(onTube(b)), 'comments/look': async b => { const id = onTube(b); let note = ''; try { await K.look(id); } catch (e) { note = e.message; } return { ...K.list(id), note }; }, 'comments/draft': b => K.draft(b, film(b) || null), 'comments/stop': () => ({ stopped: stopSmall() }),
  open: b => { const d = C.vdir(b.slug); spawn(C.WIN ? 'explorer' : C.MAC ? 'open' : 'xdg-open', [d], { detached: true, stdio: 'ignore' }).unref(); },
  sample: async b => { const id = text(b.id, 40); if (!/^[a-z]{2}_[a-z]+$/.test(id)) throw new Error('unknown voice'); const f = P('data/samples', `${id}.wav`); if (!fs.existsSync(f)) { if (!C.PY()) throw new Error('To hear a voice, first install what is missing (step 1)'); fs.mkdirSync(path.dirname(f), { recursive: true }); const code = 'import os,sys,soundfile as sf\nfrom kokoro_onnx import Kokoro\nm=os.environ["KOKORO_DIR"]\na,r=Kokoro(m+"/kokoro-v1.0.onnx",m+"/voices-v1.0.bin").create("This jet is a fake. And it fooled the best spy planes in the world.",voice=sys.argv[1],speed=1.1,lang="en-gb" if sys.argv[1][0]=="b" else "en-us")\nsf.write(sys.argv[2],a,r)'; await new Promise((y, n) => { const k = spawn(C.PY(), ['-c', code, id, f], { env: C.childEnv(), windowsHide: true }); k.on('error', n); k.on('close', x => x === 0 ? y() : n(new Error('the voice could not be played: install the free voice first'))); }); } return { url: `/sample/${id}.wav` }; },
};

// ---------- http ----------
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.mp4': 'video/mp4', '.wav': 'audio/wav', '.ttf': 'font/ttf', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' };
const foreign = req => req.headers.origin && !HOSTS.some(h => req.headers.origin === `http://${h}`);
const SAFE = { 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'Cross-Origin-Resource-Policy': 'same-origin', 'X-Frame-Options': 'DENY',            // the page may load only its own files (and the channel's picture from YouTube)
  'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; media-src 'self' blob:; img-src 'self' data: blob: https://*.googleusercontent.com https://*.ggpht.com; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" };
const no = (res, code, t = '', type = 'text/plain; charset=utf-8') => { res.writeHead(code, { ...SAFE, 'Content-Type': type, 'Cache-Control': 'no-store' }).end(t); }, reply = (res, x, code = 200) => no(res, code, JSON.stringify(x || {}), 'application/json');
function send(req, res, f, cache) {
  let s; try { s = fs.statSync(f); if (!s.isFile()) throw 0; } catch { return no(res, 404, 'not found'); }
  const h = { ...SAFE, 'Content-Type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', 'Cache-Control': cache ? 'private, max-age=604800' : 'no-cache', 'Accept-Ranges': 'bytes' }, m = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range || '');
  if (m && (m[1] || m[2]) && s.size) { const a = m[1] ? +m[1] : Math.max(0, s.size - +m[2]), b = Math.min(m[1] && m[2] ? +m[2] : s.size - 1, s.size - 1, a + 2 ** 21);   /* small pieces: a paused player must not keep the file open, or Windows refuses to replace it */ if (a > b) { res.writeHead(416, { 'Content-Range': `bytes */${s.size}` }).end(); return; } res.writeHead(206, { ...h, 'Content-Range': `bytes ${a}-${b}/${s.size}`, 'Content-Length': b - a + 1 }); pipeline(fs.createReadStream(f, { start: a, end: b }), res, () => {}); }
  else { res.writeHead(200, { ...h, 'Content-Length': s.size }); pipeline(fs.createReadStream(f), res, () => {}); }
}
const HOSTS = [`localhost:${PORT}`, `127.0.0.1:${PORT}`], TOKEN = randomBytes(24).toString('base64url'), LIMIT = 1e5;
const ours = t => { const a = Buffer.from(String(t || '')), b = Buffer.from(TOKEN); return a.length === b.length && timingSafeEqual(a, b); };   // the page gets this word when it opens; every button sends it back
async function click(req, res, p) {                       // other web pages cannot press our buttons
  if (!ours(req.headers['x-studio']) || foreign(req)) return no(res, 403);
  if (p.startsWith('/api/thumb/')) { const r = await T.post(p.slice(11), req); await refresh(); push(); return reply(res, r); }
  const name = p.slice(5), fn = Object.hasOwn(API, name) && API[name]; if (!fn) return no(res, 404); if (!/^application\/json(;|$)/i.test(req.headers['content-type'] || '')) return no(res, 415);
  const got = []; let n = 0; for await (const c of req) { n += c.length; if (n > LIMIT) { res.setHeader('Connection', 'close'); return reply(res, { error: 'That text is too long.' }, 413); } got.push(c); }
  const b = n ? JSON.parse(Buffer.concat(got).toString('utf8')) : {}; if (!b || typeof b !== 'object' || Array.isArray(b)) return no(res, 400);
  const r = await fn(b); if (typeof b.slug === 'string') V.forget(b.slug); await refresh(); push(); reply(res, r);
}
const server = http.createServer(async (req, res) => {
  try {
    if (!HOSTS.includes((req.headers.host || '').toLowerCase())) return no(res, 403);                         // only this computer's own browser, only by this name
    if ((/^(cross-site|same-site)$/.test(req.headers['sec-fetch-site'] || '') && req.headers['sec-fetch-mode'] !== 'navigate') || foreign(req)) return no(res, 403);
    const url = new URL(req.url, ORIGIN), p = decodeURIComponent(url.pathname);
    if (req.method === 'POST' && p.startsWith('/api/')) return await click(req, res, p); if (req.method !== 'GET') return no(res, 405);
    if (p === '/api/events') { await refresh(); res.writeHead(200, { ...SAFE, 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache', Connection: 'keep-alive' }); clients.add(res); res.write(`data: ${JSON.stringify(view())}\n\n`); req.on('close', () => clients.delete(res)); if (!doc) doctor().then(push); return; }
    let m; if ((m = /^\/api\/video\/([a-z0-9-]+)$/.exec(p))) { const v = await V.video(m[1]); return v ? reply(res, v) : no(res, 404); }
    if (p.startsWith('/t/')) { const f = T.file(p); return f ? send(req, res, f, false) : no(res, 404, 'not found'); }
    if ((m = /^\/v\/([a-z0-9-]+)\/(.+)$/.exec(p))) { const f = await V.file(m[1], m[2]); return f ? send(req, res, f, !!url.search) : no(res, 404, 'not found'); }
    if ((m = /^\/sample\/([a-z]{2}_[a-z]+\.wav)$/.exec(p))) return send(req, res, P('data/samples', m[1]), true); if ((m = /^\/fonts\/([\w-]+\.ttf)$/.exec(p))) return send(req, res, P('assets/fonts', m[1]), true);
    if (p === '/') return no(res, 200, fs.readFileSync(P('app/public/index.html'), 'utf8').replace('{{token}}', TOKEN), MIME['.html']);
    if (/^\/[\w-]+\.(js|css|svg)$/.test(p)) return send(req, res, P('app/public', p.slice(1)), false); no(res, 404, 'not found');
  } catch (e) { if (res.headersSent) res.destroy(); else reply(res, { error: e instanceof SyntaxError || e instanceof URIError ? 'That did not work' : e.message }, 400); }
});
const openUI = () => { if (process.argv.includes('--open') && !process.env.NO_OPEN) spawn(C.WIN ? 'explorer' : C.MAC ? 'open' : 'xdg-open', [ORIGIN], { detached: true, stdio: 'ignore' }).unref(); };
server.on('error', e => { if (e.code === 'EADDRINUSE') { console.log(`The studio is already open: ${ORIGIN}`); openUI(); setTimeout(() => process.exit(0), 500); } else throw e; });
server.listen(PORT, '127.0.0.1', () => { console.log(`\n  3D Shorts Studio is open at ${ORIGIN}\n  Keep this window open while you work. Close it to stop.\n`); openUI(); try { ensureLessons(); } catch (e) { console.error(e.message); } doctor().catch(() => {}); });
