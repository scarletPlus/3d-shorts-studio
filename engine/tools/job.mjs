// A long job in the background: render, build or bench. One at a time (they all need the GPU). Progress goes to data/job.json, which the app shows.
//   node engine/tools/job.mjs render <slug> [--frames a-b] [--samples 32] [--sets a,b]  |  rough <slug> [--lines 03,04] [--cpu] [--threads 3]  |  build <slug>  |  bench
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { ROOT, P, JOB, FPS, vdir, getVideo, patchVideo, writeJSON, readJSON, findBlender, PY, childEnv, frameStats, saveSettings, getSettings, gpuInfo } from '../../app/lib/core.mjs';
import { mux, ff, swapIn } from './mux.mjs';
import { check } from './check.mjs';

const [kind, slug, ...rest] = process.argv.slice(2), opt = (k, d) => { const i = rest.indexOf(k); return i >= 0 ? rest[i + 1] : d; };
const dir = slug && slug !== '-' ? vdir(slug) : null, logs = dir ? path.join(dir, 'logs') : P('data/logs'); fs.mkdirSync(logs, { recursive: true });
const log = fs.createWriteStream(path.join(logs, `${kind}.log`)); const job = { id: Date.now().toString(36), kind, slug: dir ? slug : null, status: 'running', pid: process.pid, started: Date.now(), step: 'Starting', pct: 0 };
const save = p => { Object.assign(job, p, { beat: Date.now() }); try { writeJSON(JOB, job); } catch {} };
const say = s => { log.write(s + '\n'); console.log(s); };
let kid = null; for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { kid?.kill(); save({ status: 'stopped', finished: Date.now() }); process.exit(1); });
const run = (cmd, args, { cwd = ROOT, onLine, env } = {}) => new Promise(res => {
  let tail = []; kid = spawn(cmd, args, { cwd, env: childEnv(env), windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
  const feed = d => { for (const l of String(d).split(/\r?\n/)) if (l.trim()) { if (!/Fra:|Sample \d|Denois|Synchroniz|Saved:/.test(l)) log.write(l + '\n'); tail.push(l); if (tail.length > 40) tail.shift(); onLine?.(l); } };
  kid.stdout.on('data', feed); kid.stderr.on('data', feed); kid.on('error', e => res({ code: -1, tail: [e.message] })); kid.on('close', code => { kid = null; res({ code, tail }); });
});
const why = r => (r.tail.filter(l => /error|exception|traceback|^\s+File|not found/i.test(l)).slice(-6).join('\n') || r.tail.slice(-6).join('\n')).slice(0, 1200);
const brief = r => r.tail.filter(l => /^\s*[\w.]*(Error|Exception)\b.*:/.test(l) && !/script failed/.test(l)).at(-1)?.trim() || why(r).split('\n').at(-1);
const must = async (label, p) => { const r = await p; if (r.code !== 0) throw new Error(`${label} failed (exit ${r.code})\n${why(r)}`); return r; };
export const blenderArgs = (script, ...a) => ['-b', '--factory-startup', '--python-exit-code', '1', '--python', script, '--', ...a];

async function render() {
  const bl = findBlender(); if (!bl) throw new Error('Blender 5 is not installed (Setup in the app installs it)');
  const v = getVideo(slug), sets = (opt('--sets') || (v.sets || ['build']).join(',')).split(','), range = opt('--frames', '0-99999'), samples = opt('--samples', '32');
  if (!frameStats(slug).total) throw new Error(`there is no timing yet: node studio.mjs voice ${slug} (or, without a voice: timeline ${slug})`); const fd = path.join(dir, 'frames'); fs.mkdirSync(fd, { recursive: true });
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
// The whole video, small and quick: a quarter of the size, few samples, every 3rd frame; then captions, voice and sound if they exist; then the swipe check.
async function rough() {
  const bl = findBlender(); if (!bl) throw new Error('Blender 5 is not installed (Setup in the app installs it)');
  const EV = 3, cpu = rest.includes('--cpu'), rd = path.join(dir, 'rough'), out = path.join(rd, 'rough.mp4'), info = readJSON(path.join(rd, 'info.json')), notes = [], env = childEnv(), threads = opt('--threads', cpu ? String(Math.max(1, os.cpus().length - 2)) : ''); fs.mkdirSync(rd, { recursive: true });
  const vid = getVideo(slug), sets = vid.sets || ['build']; if (['script', 'voice', 'look'].includes(vid.stage)) patchVideo(slug, { stage: 'rough' });
  if (!fs.existsSync(path.join(dir, 'timeline.json'))) await must('the timeline', run(process.execPath, [P('engine/tools/timeline.mjs'), dir]));
  const T = readJSON(path.join(dir, 'timeline.json')), L = T.lines, NF = Math.round(T.dur * FPS) + 1; let ids = opt('--lines')?.split(',');
  if (ids && info?.dur !== T.dur) { ids = null; notes.push('The timing has changed since the last small version (or there was none), so every scene was drawn.'); }
  const spans = !ids ? [[0, NF - 1]] : ids.map(id => { const i = L.findIndex(l => l.id === id); if (i < 0) throw new Error(`there is no line "${id}" in lines.json`); return [i ? Math.floor(L[i].t0 * FPS) : 0, i + 1 < L.length ? Math.ceil(L[i + 1].t0 * FPS) : NF - 1]; });
  const pic = f => `f_${String(f).padStart(4, '0')}.jpg`, there = f => { try { return fs.statSync(path.join(rd, pic(f))).size > 500; } catch { return false; } };
  const all = Array.from({ length: Math.ceil(NF / EV) }, (_, i) => i * EV), want = all.filter(f => spans.some(([a, b]) => f >= a && f <= b));
  for (const f of fs.readdirSync(rd)) { const m = /^f_(\d+)\.jpg$/.exec(f); if (m && (!ids || want.includes(+m[1]))) fs.rmSync(path.join(rd, f)); }
  let step = 'Setting up the scene'; save({ cpu }); const show = () => {
    const got = want.filter(there), n = got.length, spf = n > 3 ? (Date.now() - job.started) / 1000 / n : null;
    save({ step, done: n, total: want.length, pct: Math.floor(85 * n / want.length), secPerFrame: spf && +spf.toFixed(2), etaSec: spf ? Math.round(spf * (want.length - n)) : null, last: n ? pic(got.at(-1)) : null, lastT: Date.now() });
  };
  const tick = setInterval(show, 1500);
  try {
    for (const [i, set] of sets.entries()) {
      step = `Drawing the small version${sets.length > 1 ? ` (“${set}”, ${i + 1} of ${sets.length})` : ''}`;
      const a = blenderArgs(P('engine/tools/rough.py'), path.join(dir, 'blender', `${set}.py`), '--events', '--samples', opt('--samples', '8'), '--res', '.25', '--every', String(EV), '--want', spans.map(s => s.join('-')).join(','), ...(cpu ? ['--cpu'] : []));
      for (let tries = 0; ; tries++) {
        const before = want.filter(there).length, r = await run(bl, [...(threads ? ['-t', threads] : []), ...a], { cwd: dir }); if (r.code === 0) break;
        if (tries < 3 && want.filter(there).length > before && !r.tail.some(l => /^Traceback|Error: Python/.test(l))) continue;                 // a graphics crash: go on from there
        if (sets.length === 1) throw new Error(`Blender stopped\n${why(r)}${cpu ? '' : '\n(No graphics card, or it is busy? Try again with --cpu)'}`); notes.push(`The set "${set}" could not be drawn: ${brief(r)}`); break;
      }
    }
  } finally { clearInterval(tick); }
  show(); const miss = all.filter(f => !there(f)).length; if (miss === all.length) throw new Error('no picture was drawn, see logs/rough.log\n' + notes.join('\n')); if (miss) notes.push(`${miss} of ${all.length} pictures are missing (grey in the video).`);
  if (fs.readdirSync(dir).some(f => /^anchors_.+\.json$/.test(f))) await must('merging the sets', run(PY(), ['-I', P('engine/tools/merge_sets.py'), dir]));
  const nx = process.execPath, core = P('engine/core/render'), mute = path.join(rd, 'picture.mp4'), part = path.join(rd, 'rough.part.mp4'), aac = ['-ar', '48000', '-c:a', 'aac', '-b:a', '160k'];
  save({ step: 'Drawing captions', pct: 87, etaSec: null }); const c = await run(nx, [path.join(core, 'video.mjs'), dir, '--size', '540x960', '--fps', String(FPS / EV), '--workers', '2', '--out', mute], { env: { ROUGH_EVERY: String(EV) } });
  if (c.code !== 0) {                    // the words are often written later: show the pictures anyway
    notes.push(`No words on the picture yet, main.js has a mistake: ${why(c).split('\n')[0]}`); const list = path.join(rd, 'list.txt'); fs.writeFileSync(list, all.filter(there).map(f => `file '${pic(f)}'\nduration ${EV / FPS}`).join('\n'));
    ff(['-y', '-loglevel', 'error', '-f', 'concat', '-i', list, '-vf', `scale=540:960,fps=${FPS / EV}`, '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', mute], env); fs.rmSync(list);
  }
  save({ step: 'Adding the sound', pct: 94 }); let sound = 'none', a = []; const wav = l => path.join(dir, 'voice', `${l.id}.wav`);
  if (fs.existsSync(path.join(dir, 'voice/dur.json')) && L.every(l => fs.existsSync(wav(l)))) {
    let m = c; if (m.code === 0) m = await run(nx, [path.join(core, 'events.mjs'), dir, '--size', '1080x1920']); if (m.code === 0) { m = await run(PY(), [path.join(dir, 'mix.py')]); if (m.code !== 0) notes.push(`Only the voice is in it, mix.py has a mistake: ${brief(m)}`); }
    sound = m.code === 0 ? 'all' : 'voice'; const loud = 'loudnorm=I=-14:TP=-1.5';
    a = sound === 'all' ? ['-i', path.join(dir, 'mix.wav'), '-map', '0:v', '-map', '1:a', '-af', loud, ...aac]
      : [...L.flatMap(l => ['-i', wav(l)]), '-filter_complex', `${L.map((l, i) => `[${i + 1}:a]adelay=${Math.round(l.t0 * 1000)}:all=1[a${i}]`).join(';')};${L.map((_, i) => `[a${i}]`).join('')}amix=inputs=${L.length}:normalize=0,${loud}[a]`, '-map', '0:v', '-map', '[a]', ...aac];
  }
  ff(['-y', '-loglevel', 'error', '-i', mute, ...a, '-c:v', 'copy', '-t', String(T.dur), '-movflags', '+faststart', part], env); swapIn(part, out); fs.rmSync(mute, { force: true });
  writeJSON(path.join(rd, 'info.json'), { dur: T.dur, every: EV, made: Date.now(), sound, cpu, lines: ids || null });
  save({ step: 'The swipe check', pct: 97 }); await must('the swipe check', run(PY(), [P('engine/tools/strip.py'), dir, 'rough'])); const s = readJSON(path.join(dir, 'sheets/strip.json')), at = s.holds.map(h => `${h.a.toFixed(1)}–${h.b.toFixed(1)} s${h.line ? ` (line ${h.line})` : ''}`);
  return [`The small moving version is ready: ${T.dur.toFixed(0)} seconds, ${{ all: 'with voice and sound', voice: 'with the voice', none: 'silent, there is no voice yet' }[sound]}.`, ...notes, at.length ? `Swipe check: the picture hardly changes at ${at.join(', ')}. People may swipe there.` : 'Swipe check: no stretch over 1.5 seconds where the picture hardly changes.', `(The rows of pictures: ${s.sheets.map(x => `sheets/${x}`).join(', ')})`].join('\n');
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
  if (!getVideo(slug).cover) try { const { spawnSync } = await import('node:child_process'); spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-ss', '0.4', '-i', path.join(dir, `${slug}.mp4`), '-frames:v', '1', '-vf', 'scale=540:-2', path.join(dir, 'thumb.jpg')], { env, windowsHide: true }); } catch {}
  save({ step: 'Checking it', pct: 94 }); const c = check(slug, env); patchVideo(slug, { stage: 'done', checks: c.items }); return `The video is ready: videos/${slug}/${slug}.mp4 (${m.seconds.toFixed(1)} s). ${c.text}`;
}
async function bench() {
  const bl = findBlender(); if (!bl) throw new Error('Blender 5 is not installed yet'); save({ step: 'Rendering a few test frames', pct: 20 });
  const r = await must('the speed test', run(bl, blenderArgs(P('engine/tools/bench.py'), P('data/bench')))); const g = l => r.tail.map(x => new RegExp(l).exec(x)).find(Boolean)?.[1];
  const b = { secPerFrame: +g('^BENCH ([\\d.]+)'), gpu: gpuInfo().name, when: Date.now() }; if (!b.secPerFrame) throw new Error('the speed test gave no number\n' + why(r)); saveSettings({ bench: b }); return `${b.gpu}: ${b.secPerFrame.toFixed(2)} s for a test frame.`;
}
save({});
try { const note = await { render, rough, build, bench, cloud }[kind](); say(note); save({ status: 'done', pct: 100, step: 'Done', note, etaSec: 0, finished: Date.now() }); log.end(); }
catch (e) { say('FAILED: ' + e.message); save({ status: 'failed', error: e.message, finished: Date.now() }); log.end(); process.exitCode = 1; }
