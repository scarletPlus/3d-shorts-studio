// Shared by the app and the command line: folders, settings, keys, finding programs, videos, estimates.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
export const P = (...a) => path.join(ROOT, ...a);
export const WIN = process.platform === 'win32', MAC = process.platform === 'darwin';
export const VIDEOS = P('videos'), DATA = P('data'), ENV = P('.env');
export const readJSON = (f, d = null) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
export function writeText(f, s, o) {        // write beside, then rename: a reader never sees half a file
  fs.mkdirSync(path.dirname(f), { recursive: true }); const t = `${f}.${process.pid}.tmp`; fs.writeFileSync(t, s, o);
  for (let i = 0; ; i++) try { fs.renameSync(t, f); return; } catch (e) { if (i > 20) throw e; Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 15); }
}
export const writeJSON = (f, v) => writeText(f, JSON.stringify(v, null, 1));

// ---- keys (.env, never shown again once saved) ----
export const KEYS = ['ELEVENLABS_API_KEY', 'YOUTUBE_API_KEY', 'FREESOUND_API_KEY'];
export function envFile() {
  const o = {}; let s = ''; try { s = fs.readFileSync(ENV, 'utf8'); } catch {}
  for (const l of s.split(/\r?\n/)) { const m = /^([A-Z_]+)=(.*)$/.exec(l); if (m) o[m[1]] = m[2].trim().replace(/^["']|["']$/g, ''); } return o;
}
export function saveKey(name, value) {
  if (!KEYS.includes(name)) throw new Error('unknown key'); if (/[\r\n]/.test(value)) throw new Error('that key has a line break in it');
  let s = ''; try { s = fs.readFileSync(ENV, 'utf8'); } catch (e) { if (e.code !== 'ENOENT') throw e; }
  const l = s.trimEnd().split(/\r?\n/).filter(x => x && !x.startsWith(`${name}=`)); if (value.trim()) l.push(`${name}=${value.trim()}`); writeText(ENV, l.join('\n') + '\n', { mode: 0o600 });   // everything else in the file stays
}

// ---- settings ----
const DEF = { auto: false, unique: true, model: 'opus', voice: { engine: 'kokoro', id: 'am_michael' }, lengthSec: 60, runpod: false, bench: null, setupDone: false };
export const getSettings = () => { const s = readJSON(P('data/settings.json'), {}); return { ...DEF, ...s, voice: { ...DEF.voice, ...(s.voice || {}) } }; };
export const saveSettings = patch => { const s = { ...getSettings(), ...patch }; writeJSON(P('data/settings.json'), s); return s; };
export const getChannel = () => readJSON(P('channel/profile.json'), null);
export const saveChannel = c => writeJSON(P('channel/profile.json'), c);

// ---- programs ----
const ok = f => { try { return !!f && fs.existsSync(f); } catch { return false; } };
export function which(name) {
  try { return execFileSync(WIN ? 'where' : 'which', [name], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true }).split(/\r?\n/).map(s => s.trim()).filter(Boolean); } catch { return []; }
}
const verOf = s => (/(\d+)\.(\d+)/.exec(s) || []).slice(1).map(Number);
export function findBlender() {            // the kit needs Blender 5.0 or newer
  if (ok(process.env.BLENDER)) return process.env.BLENDER;
  const c = [];
  if (WIN) for (const base of [process.env.ProgramFiles, process.env['ProgramFiles(x86)'], path.join(process.env.LOCALAPPDATA || '', 'Programs')]) {
    const d = path.join(base || '', 'Blender Foundation'); if (ok(d)) for (const n of fs.readdirSync(d)) if (verOf(n)[0] >= 5) c.push([verOf(n), path.join(d, n, 'blender.exe')]);
  }
  if (MAC) c.push([[5, 0], '/Applications/Blender.app/Contents/MacOS/Blender']);
  c.sort((a, b) => b[0][0] - a[0][0] || b[0][1] - a[0][1]);
  return c.map(x => x[1]).find(ok) || which('blender')[0] || null;
}
export const PY = () => [P('.venv/Scripts/python.exe'), P('.venv/bin/python')].find(ok) || null;
export function basePython() {             // a real Python 3.10-3.13 to make the private environment from
  const tries = WIN ? [['py', '-3.12'], ['py', '-3.13'], ['py', '-3.11'], ['python']] : [['python3.12'], ['python3.13'], ['python3.11'], ['python3']];
  for (const [b, ...a] of tries) { const r = spawnSync(b, [...a, '-c', 'import sys; print(sys.executable, *sys.version_info[:2], sep="|")'], { encoding: 'utf8', windowsHide: true }); const [exe, x, y] = (r.stdout || '').trim().split('|'); if (r.status === 0 && +x === 3 && +y >= 10 && +y <= 13) return exe; }
  return null;
}
export function findFfmpeg() {
  const w = which('ffmpeg')[0]; if (w) return path.dirname(w); if (!WIN) return ['/opt/homebrew/bin', '/usr/local/bin'].find(d => ok(d + '/ffmpeg')) || null;
  const base = path.join(process.env.LOCALAPPDATA || '', 'Microsoft/WinGet'); if (ok(path.join(base, 'Links/ffmpeg.exe'))) return path.join(base, 'Links');
  try { for (const n of fs.readdirSync(path.join(base, 'Packages'))) if (/ffmpeg/i.test(n)) for (const m of fs.readdirSync(path.join(base, 'Packages', n))) { const b = path.join(base, 'Packages', n, m, 'bin'); if (ok(path.join(b, 'ffmpeg.exe'))) return b; } } catch {}
  return null;
}
export function findClaude() {             // → [program, ...first args]
  const extra = [path.join(os.homedir(), '.local/bin', WIN ? 'claude.exe' : 'claude')]; const w = [...which('claude'), ...extra].filter(ok);
  if (!WIN) return w[0] ? [w[0]] : null;
  const exe = w.find(f => /\.exe$/i.test(f)); if (exe) return [exe];
  for (const f of w) { const d = path.join(path.dirname(f), 'node_modules/@anthropic-ai/claude-code'); for (const x of ['bin/claude.exe', 'cli.js']) if (ok(path.join(d, x))) return x.endsWith('.js') ? [process.execPath, path.join(d, x)] : [path.join(d, x)]; }
  return null;
}
export function childEnv(extra = {}) {     // what our own tools run with: ffmpeg on PATH, keys, no trace of a parent Claude session
  const e = { ...process.env, ...envFile(), PYTHONUTF8: '1', KOKORO_DIR: P('data/models/kokoro'), ...extra }; for (const k of Object.keys(e)) if (k === 'CLAUDECODE' || /^CLAUDE_CODE_(ENTRYPOINT|SESSION|SSE|CHILD)/.test(k)) delete e[k];
  const ff = findFfmpeg(), pk = Object.keys(e).find(k => k.toUpperCase() === 'PATH') || 'PATH'; if (ff) e[pk] = ff + path.delimiter + (e[pk] || ''); return e;
}
export function gpuInfo() {
  let r = spawnSync('nvidia-smi', ['--query-gpu=name,memory.total', '--format=csv,noheader,nounits'], { encoding: 'utf8', windowsHide: true });
  if (r.status === 0 && r.stdout.trim()) { const [name, mb] = r.stdout.trim().split('\n')[0].split(',').map(s => s.trim()); return { name, vramGB: Math.round(+mb / 1024) }; }
  if (WIN) { r = spawnSync('powershell', ['-NoProfile', '-Command', '(Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | Select-Object -First 1).Name'], { encoding: 'utf8', windowsHide: true }); if (r.stdout?.trim()) return { name: r.stdout.trim(), vramGB: null }; }
  if (MAC) { r = spawnSync('sysctl', ['-n', 'machdep.cpu.brand_string'], { encoding: 'utf8' }); return { name: (r.stdout || 'Apple').trim(), vramGB: null }; }
  return { name: 'unknown', vramGB: null };
}

// ---- videos ----
export const FPS = 30;
export const isSlug = s => typeof s === 'string' && /^[a-z0-9][a-z0-9-]{0,40}$/.test(s);
export function vdir(slug) { if (slug === undefined) throw new Error('say which video: the name of its folder in videos/'); if (!isSlug(slug)) throw new Error(`"${slug}" is not a video name (small letters, numbers and dashes)`); return path.join(VIDEOS, slug); }
export function getVideo(slug) { const v = readJSON(path.join(vdir(slug), 'video.json')); if (!v) throw new Error(`there is no video "${slug}" yet: node studio.mjs new ${slug} "Title"`); return v; }
export const patchVideo = (slug, patch) => { const v = { ...getVideo(slug), ...patch }; writeJSON(path.join(vdir(slug), 'video.json'), v); return v; };
const mt = f => { try { return fs.statSync(f).mtimeMs; } catch { return 0; } };
export function frameStats(slug) {
  const d = vdir(slug), n = readJSON(path.join(d, 'timeline.json')); const total = n ? Math.round(n.dur * FPS) + 1 : 0; let done = 0, last = null, lt = 0;
  try { for (const f of fs.readdirSync(path.join(d, 'frames'))) { if (!/^f_\d+\.jpg$/.test(f)) continue; const s = fs.statSync(path.join(d, 'frames', f)); if (s.size > 1000) { done++; if (s.mtimeMs > lt) { lt = s.mtimeMs; last = f; } } } } catch {}
  return { total, done: Math.min(done, total || done), last, lastT: lt };
}
export function listVideos() {
  let out = []; try { out = fs.readdirSync(VIDEOS).filter(isSlug); } catch {}
  return out.map(slug => {
    const d = vdir(slug), v = readJSON(path.join(d, 'video.json')); if (!v) return null;
    let stills = []; try { stills = fs.readdirSync(path.join(d, 'stills')).filter(f => /\.(jpg|png)$/i.test(f)).map(f => ({ f, t: mt(path.join(d, 'stills', f)) })).sort((a, b) => b.t - a.t).slice(0, 60); } catch {}
    const fin = path.join(d, `${slug}.mp4`), copy = ['COPY.md', 'CREDITS'].filter(f => ok(path.join(d, f))); const lines = readJSON(path.join(d, 'lines.json'), []);
    return { slug, ...v, stills, frames: frameStats(slug), final: ok(fin) ? mt(fin) : 0, thumb: ok(path.join(d, 'thumb.jpg')) ? mt(path.join(d, 'thumb.jpg')) : 0, copy, seconds: readJSON(path.join(d, 'timeline.json'))?.dur || null, script: lines.map(l => l.text), estimate: estimate(slug) };
  }).filter(Boolean).sort((a, b) => (b.created || 0) - (a.created || 0));
}

// ---- how long will it take on THIS computer? ----
// Measured on an RTX 3070 with real videos (seconds per 1080x1920 frame, 32 samples); scaled by this computer's own speed test.
export const REF = { gpu: 'RTX 3070', bench: .433, simple: .8, normal: 4, heavy: 11 };
export function generalEstimate(sec, bench) {
  if (!bench) return null; const k = bench.secPerFrame / REF.bench, m = x => Math.round(sec * FPS * x * k / 60); return { simple: m(REF.simple), normal: m(REF.normal), heavy: m(REF.heavy) };
}
export function estimate(slug) {           // from this video's own rendered frames, or before that from its test stills (measured: half-size 0.3 s -> 0.6 s full frame in a simple scene, 2.9 s -> 3.2 s in a full one: most of the time is the scene, not the pixels)
  const d = vdir(slug), s = readJSON(path.join(d, 'timings.json'), []), n = readJSON(path.join(d, 'timeline.json')), m = readJSON(path.join(d, 'video.json'))?.measured; if (!n || (!s.length && !m)) return null;
  const k = (getSettings().bench?.secPerFrame || REF.bench) / REF.bench, v = s.slice(-24).map(x => x.res >= 1 && (x.smp || 32) >= 32 ? x.sec : x.sec * 1.15 + .3 * k).sort((a, b) => a - b), med = m || v.reduce((a, b) => a + b, 0) / v.length; return { secPerFrame: +med.toFixed(2), minutes: Math.max(1, Math.round(med * n.dur * FPS / 60)), from: v.length, measured: !!m };
}
export const JOB = P('data/job.json');
export const alive = pid => { if (!Number.isInteger(pid) || pid <= 0) return false; try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
export function getJob() { const j = readJSON(JOB); if (j && j.status === 'running' && (!alive(j.pid) || (j.beat || j.started) < Date.now() - os.uptime() * 1000 - 6e4)) {   // from before a restart of the computer: its number may belong to another program now
    j.status = 'failed'; j.error = 'the job stopped unexpectedly (was the computer restarted?). Finished frames are kept; start it again to continue.'; j.finished = Date.now(); writeJSON(JOB, j); } return j; }
