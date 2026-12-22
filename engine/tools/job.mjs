// A long job in the background: render, build or bench. One at a time (they all need the GPU). Progress goes to data/job.json, which the app shows.
//   node engine/tools/job.mjs render <slug> [--frames a-b] [--samples 32] [--sets a,b]  |  build <slug>  |  bench
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { ROOT, P, JOB, FPS, vdir, getVideo, patchVideo, writeJSON, readJSON, findBlender, PY, childEnv, frameStats, saveSettings, getSettings, gpuInfo } from '../../app/lib/core.mjs';
import { mux } from './mux.mjs';
import { check } from './check.mjs';

const [kind, slug, ...rest] = process.argv.slice(2), opt = (k, d) => { const i = rest.indexOf(k); return i >= 0 ? rest[i + 1] : d; };
const dir = slug && slug !== '-' ? vdir(slug) : null, logs = dir ? path.join(dir, 'logs') : P('data/logs'); fs.mkdirSync(logs, { recursive: true });
const log = fs.createWriteStream(path.join(logs, `${kind}.log`)); const job = { id: Date.now().toString(36), kind, slug: dir ? slug : null, status: 'running', pid: process.pid, started: Date.now(), step: 'Starting', pct: 0 };
const save = p => { Object.assign(job, p, { beat: Date.now() }); try { writeJSON(JOB, job); } catch {} };
const say = s => { log.write(s + '\n'); console.log(s); };
let kid = null; for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { kid?.kill(); save({ status: 'stopped', finished: Date.now() }); process.exit(1); });
const run = (cmd, args, { cwd = ROOT, onLine } = {}) => new Promise(res => {
  let tail = []; kid = spawn(cmd, args, { cwd, env: childEnv(), windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
  const feed = d => { for (const l of String(d).split(/\r?\n/)) if (l.trim()) { if (!/Fra:|Sample \d|Denois|Synchroniz|Saved:/.test(l)) log.write(l + '\n'); tail.push(l); if (tail.length > 40) tail.shift(); onLine?.(l); } };
  kid.stdout.on('data', feed); kid.stderr.on('data', feed); kid.on('error', e => res({ code: -1, tail: [e.message] })); kid.on('close', code => { kid = null; res({ code, tail }); });
});
const why = r => (r.tail.filter(l => /error|exception|traceback|^\s+File|not found/i.test(l)).slice(-6).join('\n') || r.tail.slice(-6).join('\n')).slice(0, 1200);
const must = async (label, p) => { const r = await p; if (r.code !== 0) throw new Error(`${label} failed (exit ${r.code})\n${why(r)}`); return r; };
export const blenderArgs = (script, ...a) => ['-b', '--factory-startup', '--python-exit-code', '1', '--python', script, '--', ...a];

async function render() {
  const bl = findBlender(); if (!bl) throw new Error('Blender 5 is not installed (Setup in the app installs it)');
  const v = getVideo(slug), sets = (opt('--sets') || (v.sets || ['build']).join(',')).split(','), range = opt('--frames', '0-99999'), samples = opt('--samples', '32');
  const fd = path.join(dir, 'frames'); fs.mkdirSync(fd, { recursive: true });
  const sweep = () => { for (const f of fs.readdirSync(fd)) if (fs.statSync(path.join(fd, f)).size < 1000) fs.rmSync(path.join(fd, f)); };   // empty placeholders of a stopped render
  sweep(); const st0 = frameStats(slug), hist = [[Date.now(), st0.done]]; patchVideo(slug, { stage: 'render' }); const [ra, rb] = range.split('-').map(Number), goal = Math.min(rb, st0.total - 1) - ra + 1;
  let step = 'Setting up the scene'; const show = () => {
    const s = frameStats(slug), now = Date.now(); if (s.done !== hist.at(-1)[1]) hist.push([now, s.done]); while (hist.length > 80) hist.splice(1, 1);
    const a = hist[Math.max(1, hist.length - 40)] || hist[0], z = hist.at(-1), n = z[1] - a[1], spf = n > 0 ? (z[0] - a[0]) / 1000 / n : null, left = Math.max(0, s.total - s.done);
    save({ step, done: s.done, total: s.total, pct: s.total ? Math.floor(1000 * s.done / s.total) / 10 : 0, secPerFrame: spf && +spf.toFixed(2), etaSec: spf ? Math.round(spf * left) : null, last: s.last, lastT: s.lastT });
  };
  const tick = setInterval(show, 1500); show();
  try {
    for (const [i, set] of sets.entries()) {
      step = sets.length > 1 ? `Rendering “${set}” (${i + 1} of ${sets.length})` : 'Rendering';
      for (let tries = 0; ; tries++) {
        const before = frameStats(slug).done, r = await run(bl, blenderArgs(path.join('blender', `${set}.py`), '--events', '--frames', range, '--samples', samples), { cwd: dir }); if (r.code === 0) break;
        sweep(); const got = frameStats(slug).done - before;                                 // a graphics crash: drop the last frames (they can be black) and go on; a code error renders nothing, so stop
        if (tries >= 6 || got < 1 || r.tail.some(l => /^Traceback|Error: Python/.test(l))) throw new Error(`Blender stopped in the set "${set}"\n${why(r)}`);
        for (const f of fs.readdirSync(fd).map(f => [fs.statSync(path.join(fd, f)).mtimeMs, f]).sort((a, b) => b[0] - a[0]).slice(0, Math.min(got, 8))) fs.rmSync(path.join(fd, f[1])); say(`Blender crashed after ${got} frames; continuing (try ${tries + 2})`);
      }
    }
  } finally { clearInterval(tick); }
  if (fs.readdirSync(dir).some(f => /^anchors_.+\.json$/.test(f))) await must('merging the sets', run(PY(), ['-I', P('engine/tools/merge_sets.py'), dir]));
  show(); const s = frameStats(slug), sec = Math.round((Date.now() - job.started) / 1000), made = s.done - st0.done; if (made > 60) patchVideo(slug, { measured: +(sec / made).toFixed(2) });
  if (goal >= st0.total && s.done < s.total) throw new Error(`${s.total - s.done} of ${s.total} frames are missing: some times belong to no set. See logs/render.log`);
  return `${s.done} of ${s.total} frames are ready (${made} new in ${Math.round(sec / 60)} min${made > 5 ? `, ${(sec / made).toFixed(1)} s a frame` : ''}).`;
}
async function cloud() {
  const c = readJSON(P('data/cloud.json')); if (!getSettings().runpod || !c || c.slug !== slug || c.used) throw new Error('the owner has not approved a rented GPU for this video (app: the render card, “Use a rented GPU”)');
  writeJSON(P('data/cloud.json'), { ...c, used: Date.now() }); patchVideo(slug, { stage: 'render' }); const { cloudRender } = await import('./cloud.mjs'), note = await cloudRender(slug, c, { save, say, run, must, blenderArgs });
  if (fs.readdirSync(dir).some(f => /^anchors_.+\.json$/.test(f))) await must('merging the sets', run(PY(), ['-I', P('engine/tools/merge_sets.py'), dir])); return note;
}
async function build() {
  const s = frameStats(slug); if (!s.total || s.done < s.total) throw new Error(`the frames are not finished (${s.done} of ${s.total}): render first`);
  patchVideo(slug, { stage: 'build' }); const nx = process.execPath, core = P('engine/core/render'), size = ['--size', '1080x1920'], out = path.join(dir, 'out/video.mp4'); let w = {};
  save({ step: 'Reading the sound cues', pct: 3 }); await must('sound cues', run(nx, [path.join(core, 'events.mjs'), dir, ...size]));
  save({ step: 'Drawing captions on every frame', pct: 6 });
  await must('captions', run(nx, [path.join(core, 'video.mjs'), dir, ...size, '--fps', String(FPS), '--workers', '4', '--out', out], { onLine: l => { const m = /^w(\d+) (\d+)\/(\d+)/.exec(l); if (m) { w[m[1]] = +m[2] / +m[3]; save({ pct: Math.round(6 + 64 * Object.values(w).reduce((a, b) => a + b, 0) / 4) }); } } }));
  save({ step: 'Mixing voice, music and sounds', pct: 72 }); await must('the sound mix', run(PY(), [path.join(dir, 'mix.py')]));
  save({ step: 'Making the final file', pct: 82 }); const env = childEnv(), m = mux(out, path.join(dir, 'mix.wav'), path.join(dir, `${slug}.mp4`), env, say);
  try { const { spawnSync } = await import('node:child_process'); spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-ss', '0.4', '-i', path.join(dir, `${slug}.mp4`), '-frames:v', '1', '-vf', 'scale=540:-2', path.join(dir, 'thumb.jpg')], { env, windowsHide: true }); } catch {}
  save({ step: 'Checking it', pct: 94 }); const c = check(slug, env); patchVideo(slug, { stage: 'done', checks: c.items }); return `The video is ready: videos/${slug}/${slug}.mp4 (${m.seconds.toFixed(1)} s). ${c.text}`;
}
async function bench() {
  const bl = findBlender(); if (!bl) throw new Error('Blender 5 is not installed yet'); save({ step: 'Rendering a few test frames', pct: 20 });
  const r = await must('the speed test', run(bl, blenderArgs(P('engine/tools/bench.py'), P('data/bench')))); const g = l => r.tail.map(x => new RegExp(l).exec(x)).find(Boolean)?.[1];
  const b = { secPerFrame: +g('^BENCH ([\\d.]+)'), gpu: gpuInfo().name, when: Date.now() }; if (!b.secPerFrame) throw new Error('the speed test gave no number\n' + why(r)); saveSettings({ bench: b }); return `${b.gpu}: ${b.secPerFrame.toFixed(2)} s for a test frame.`;
}
save({});
try { const note = await { render, build, bench, cloud }[kind](); say(note); save({ status: 'done', pct: 100, step: 'Done', note, etaSec: 0, finished: Date.now() }); log.end(); }
catch (e) { say('FAILED: ' + e.message); save({ status: 'failed', error: e.message, finished: Date.now() }); log.end(); process.exitCode = 1; }
