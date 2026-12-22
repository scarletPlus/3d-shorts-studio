#!/usr/bin/env node
// The one command for making a video. Claude runs everything through this file.
const HELP = `node studio.mjs <command>
  doctor                              what is installed, which GPU, what is missing
  install                             install what is missing
  status [slug]                       the current job, and where a video stands
  new <slug> "Title" [--from snow-cave]   start a video: videos/<slug>/ (lines.json, blender/build.py, main.js, mix.py), from the template or an example
  voice <slug> [line ids]             voice the script and time every word (then rebuilds timeline.json)
  timeline <slug> [--estimate]        rebuild timeline.json (without a voice: estimated from word counts)
  still <slug> 0,1.5,3 [--set name] [--res .5] [--samples 16]     test pictures → videos/<slug>/stills/ (the owner sees them live)
  page <slug> 0,1.5,3                 the same moments with captions on top (needs rendered frames) → stills/
  sheet <slug> stills|frames|video [every seconds]                one overview picture → videos/<slug>/sheets/
  estimate <slug>                     how long the full render takes on this computer
  render <slug> [--frames a-b] [--sets a,b] [--samples 32] [--wait]   all frames, in the background; skips finished frames
  redo <slug> <a-b>                   throw away frames a to b, so the next render makes them again
  build <slug> [--wait]               captions + sound + final file + checks, in the background
  check <slug>                        the final checks again
  merge <slug>                        join the sets' anchors and sound cues
  archive <slug> <https link> <file name> "<title · credit · licence>"   one real photo or document → videos/<slug>/assets/, logged in ARCHIVE.md
  assets <hdri|ph-tex|ph-model|acg|freesound|zip|polypizza> ...       free (CC0) skies, ground, models, sounds; every download is logged
  yt search "words"                   Shorts that already exist on a story (needs the free YouTube key)
  yt channel <link>                   a channel's public page
  cloud <slug>                        render on the owner's rented GPU (only after they approve it in the app)
  stop                                stop the running job (finished frames stay)`;
import fs from 'node:fs';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import * as C from './app/lib/core.mjs';
const { P, vdir } = C, [cmd, ...a] = process.argv.slice(2), take = k => { const i = a.indexOf(k); return i >= 0 ? a.splice(i, 2)[1] : null; }, flag = k => { const i = a.indexOf(k); return i >= 0 ? !!a.splice(i, 1) : false; };
const die = m => { console.error(m); process.exit(1); };
const sh = (bin, args, o = {}) => spawnSync(bin, args, { stdio: 'inherit', env: C.childEnv(o.env), cwd: o.cwd || C.ROOT, windowsHide: true }).status ?? 1;
const py = (...x) => { const V = C.getSettings().voice; const p = C.PY(); if (!p) die('the Python tools are not installed: open the app, Setup, “Install what is missing”'); return sh(p, x, { env: { VOICE_ENGINE: V.engine, VOICE_ID: V.id } }); };
const need = () => { const j = C.getJob(); if (j?.status === 'running') die(`a ${j.kind} is already running (${j.slug || ''} ${j.pct}%). Wait for it, or: node studio.mjs stop`); };
async function job(kind, slug, args, wait) {
  need(); fs.mkdirSync(C.DATA, { recursive: true }); C.writeJSON(C.JOB, { kind, slug, status: 'running', pid: process.pid, started: Date.now(), step: 'Starting', pct: 0 });
  const k = spawn(process.execPath, [P('engine/tools/job.mjs'), kind, slug || '-', ...args], { cwd: C.ROOT, detached: !wait, stdio: wait ? 'inherit' : 'ignore', windowsHide: true, env: C.childEnv() });
  if (wait) return process.exit(await new Promise(r => k.on('close', r)));
  C.writeJSON(C.JOB, { kind, slug, status: 'running', pid: k.pid, started: Date.now(), step: 'Starting', pct: 0 }); k.unref();
  console.log(`${kind} started in the background. The app shows its progress and wakes you when it is done: end your turn now with next = "job".`);
}
try {
  const slug = a[0];
  if (cmd === 'doctor') { const { doctor } = await import('./app/lib/setup.mjs'); const d = await doctor(); for (const x of d.items) console.log(`${x.ok ? 'ok     ' : x.optional ? 'option ' : 'MISSING'} ${x.name}: ${x.value}`); process.exit(d.ready ? 0 : 1); }
  else if (cmd === 'install') { const S = await import('./app/lib/setup.mjs'); let l = ''; await S.installMissing(() => { const t = S.install.step + ' ' + (S.install.log.at(-1) || ''); if (t !== l) console.log(l = t); }); if (S.install.error) die(S.install.error); console.log('everything is installed'); }
  else if (cmd === 'status') { const j = C.getJob(); console.log('job:', j ? `${j.kind} ${j.slug || ''} ${j.status} ${j.pct}% ${j.step || ''} ${j.error || j.note || ''}` : 'none'); for (const v of C.listVideos()) if (!slug || v.slug === slug) console.log(JSON.stringify({ slug: v.slug, title: v.title, stage: v.stage, seconds: v.seconds, frames: `${v.frames.done}/${v.frames.total}`, final: !!v.final, estimate: v.estimate, checks: slug ? v.checks : undefined })); }
  else if (cmd === 'new') {
    const from = take('--from'), T = from ? P('engine/examples', path.basename(from)) : P('engine/template'); if (!fs.existsSync(T)) die('no such example'); const title = a[1] || slug, d = vdir(slug); if (fs.existsSync(path.join(d, 'video.json'))) die(`"${slug}" already exists`); fs.mkdirSync(path.join(d, 'stills'), { recursive: true });
    for (const f of fs.readdirSync(T, { recursive: true })) { const s = path.join(T, f); if (!fs.statSync(s).isFile()) continue; const o = path.join(d, f); fs.mkdirSync(path.dirname(o), { recursive: true }); fs.writeFileSync(o, fs.readFileSync(s, 'utf8').replaceAll('TITLE', title.replace(/[`$\\<>]/g, '')).replaceAll('SLUGNAME', slug)); }
    C.writeJSON(path.join(d, 'video.json'), { title, stage: 'script', sets: ['build'], created: Date.now() }); console.log(`videos/${slug}/ is ready`);
  }
  else if (cmd === 'voice') {
    C.getVideo(slug); const d = vdir(slug), ids = a.slice(1); C.patchVideo(slug, { stage: 'voice' });
    if (py(P("engine/tools/voice.py"), d, ...ids)) process.exit(1); if (py('-I', P('engine/tools/words.py'), d, ...ids)) process.exit(1); process.exit(sh(process.execPath, [P('engine/tools/timeline.mjs'), d]));
  }
  else if (cmd === 'timeline') { C.getVideo(slug); process.exit(sh(process.execPath, [P('engine/tools/timeline.mjs'), vdir(slug), ...(flag('--estimate') ? ['--estimate'] : [])])); }
  else if (cmd === 'still') {
    const set = take('--set'), res = +(take('--res') || .5), smp = take('--samples') || '16', v = C.getVideo(slug), d = vdir(slug), bl = C.findBlender(); if (!bl) die('Blender 5 is not installed'); const j = C.getJob(); if (j?.status === 'running' && j.kind === 'render') console.log('(a render is using the GPU: this will be slow)');
    if (!fs.existsSync(path.join(d, 'timeline.json'))) sh(process.execPath, [P('engine/tools/timeline.mjs'), d]); if (['script', 'voice'].includes(v.stage)) C.patchVideo(slug, { stage: 'look' });
    let bad = 0; const tf = path.join(d, 'timings.json'), T = C.readJSON(tf, []);
    for (const s of set ? [set] : v.sets || ['build']) {
      const r = spawnSync(bl, ['-b', '--factory-startup', '--python-exit-code', '1', '--python', path.join('blender', `${s}.py`), '--', '--still', a[1], '--res', String(res), '--samples', smp], { cwd: d, encoding: 'utf8', env: C.childEnv(), windowsHide: true, maxBuffer: 1 << 27 }), o = (r.stdout || '') + (r.stderr || ''), L = o.split(/\r?\n/);
      console.log(L.filter(l => /^still|^baked|^skip|Error|Traceback|^\s+File|^[a-z]\w+:/.test(l) && !/^Fra:/.test(l)).slice(-60).join('\n')); if (r.status !== 0) { bad = 1; console.log(L.slice(-15).join('\n')); }
      const t = L.map(l => /^still \S+ frame \d+ ([\d.]+)s/.exec(l)?.[1]).filter(Boolean).map(Number); for (const x of t.slice(1)) T.push({ sec: x, res, smp: +smp });
    }
    C.writeJSON(tf, T.slice(-60)); const e = C.estimate(slug); if (e) console.log(`full render on this computer: about ${e.minutes} min (${e.secPerFrame} s a frame)`); else console.log('(for a time estimate, ask for two or more moments at once: the first picture always includes setting up)'); console.log(`pictures in videos/${slug}/stills/: look at each one with Read`); process.exit(bad);
  }
  else if (cmd === 'page') { C.getVideo(slug); process.exit(sh(process.execPath, [P('engine/core/render/still.mjs'), vdir(slug), ...a[1].split(','), '--size', '1080x1920', '--prefix', 'page_'])); }
  else if (cmd === 'sheet') {
    const d = vdir(slug), what = a[1] || 'stills', every = +(a[2] || 1), o = path.join(d, 'sheets', `${what}.jpg`); fs.mkdirSync(path.dirname(o), { recursive: true }); let fsx = [];
    if (what === 'video') { const t = path.join(d, 'sheets/_v'); fs.rmSync(t, { recursive: true, force: true }); fs.mkdirSync(t); if (sh('ffmpeg', ['-loglevel', 'error', '-i', path.join(d, `${slug}.mp4`), '-vf', `fps=1/${every},scale=270:-2`, path.join(t, 's%03d.jpg')])) process.exit(1); fsx = fs.readdirSync(t).map(f => path.join(t, f)); }
    else { fsx = fs.readdirSync(path.join(d, what)).filter(f => /\.jpg$/.test(f)).sort().map(f => path.join(d, what, f)); if (what === 'frames') fsx = fsx.filter((_, i) => i % Math.round(every * C.FPS) === 0); }
    process.exit(py(P('engine/tools/sheet.py'), o, '6', ...fsx.slice(0, 72)));
  }
  else if (cmd === 'estimate') { const e = C.estimate(slug); console.log(e ? `about ${e.minutes} min on this computer (${e.secPerFrame} s a frame, from ${e.from} test pictures)` : 'make some test pictures first: node studio.mjs still ' + slug + ' 0,2,5'); }
  else if (cmd === 'render') { C.getVideo(slug); const w = flag('--wait'); await job('render', slug, a.slice(1), w); }
  else if (cmd === 'redo') { need(); const [x, y] = a[1].split('-').map(Number), d = path.join(vdir(slug), 'frames'); if (!(y >= x)) die('give a range, like 120-180'); let n = 0; for (let f = x; f <= y; f++) { const p = path.join(d, `f_${String(f).padStart(4, '0')}.jpg`); if (fs.existsSync(p)) { fs.rmSync(p); n++; } } console.log(`${n} frames removed; now: node studio.mjs render ${slug}`); }
  else if (cmd === 'build') { C.getVideo(slug); await job('build', slug, [], flag('--wait')); }
  else if (cmd === 'cloud') { C.getVideo(slug); await job('cloud', slug, [], flag('--wait')); }
  else if (cmd === 'check') { const { check } = await import('./engine/tools/check.mjs'); const c = check(slug, C.childEnv()); C.patchVideo(slug, { checks: c.items }); for (const i of c.items) console.log(i.ok ? 'ok ' : 'BAD', i.name + ':', i.value); }
  else if (cmd === 'merge') process.exit(py('-I', P('engine/tools/merge_sets.py'), vdir(slug)));
  else if (cmd === 'archive') {
    const [, link, name, credit] = a, d = vdir(slug); C.getVideo(slug); const u = new URL(link); if (u.protocol !== 'https:' || !u.hostname.includes('.') || /^[\d.]+$|localhost|\.local$/.test(u.hostname)) die('only public https links');
    if (!/^[\w-]+\.(jpg|jpeg|png|tif|tiff|pdf|mp4|webm|mp3|wav|ogg)$/i.test(name || '')) die('give a simple file name, like report-p1.jpg'); if (!credit || credit.length < 12) die('say the title, the credit and the licence');
    const r = await fetch(u, { headers: { 'User-Agent': 'shorts3d-studio/1.0 (archive download)' }, signal: AbortSignal.timeout(120000) }); if (!r.ok) die('download failed: ' + r.status); if (/text\/html/.test(r.headers.get('content-type') || '')) die('that link is a web page, not the file itself'); if (+r.headers.get('content-length') > 1e8) die('bigger than 100 MB');
    fs.mkdirSync(path.join(d, 'assets'), { recursive: true }); const b = Buffer.from(await r.arrayBuffer()); fs.writeFileSync(path.join(d, 'assets', name), b); fs.appendFileSync(path.join(d, 'ARCHIVE.md'), `- \`${name}\` · ${credit.replace(/\s+/g, ' ')} · ${link}\n`); console.log(`videos/${slug}/assets/${name} (${Math.round(b.length / 1024)} KB)`);
  }
  else if (cmd === 'assets') process.exit(sh(process.execPath, [P('engine/tools/fetch-assets.mjs'), ...a]));
  else if (cmd === 'yt') { const Y = await import('./engine/tools/yt.mjs'); if (a[0] === 'channel') console.log(JSON.stringify(await Y.channel(a[1]), null, 1)); else try { console.log(JSON.stringify(await Y.competition(a.slice(1).join(' ')), null, 1)); } catch (e) { if (!e.noKey) throw e; console.log('No YouTube key on this computer. Check with WebSearch instead ("<story> youtube shorts"), and tell the owner the count is approximate. The key is free: in the app, Setup, step 5 (Voice and extras).'); } }
  else if (cmd === 'stop') { const { stopJob } = await import('./app/lib/setup.mjs'); console.log(stopJob() ? 'stopped; finished frames are kept' : 'nothing is running'); }
  else console.log(HELP);
} catch (e) { die(e.message); }
