// Checks what this computer has, and installs what is missing (one button in the app).
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawn, spawnSync, execFile } from 'node:child_process';
import { ROOT, P, WIN, MAC, PY, JOB, basePython, findBlender, findFfmpeg, findClaude, which, childEnv, gpuInfo, getSettings, envFile, getJob, alive, writeJSON } from './core.mjs';

const out = (cmd, args, ms = 30000) => new Promise(r => execFile(cmd, args, { encoding: 'utf8', timeout: ms, windowsHide: true, env: childEnv(), cwd: ROOT }, (e, so, se) => r({ ok: !e, text: `${so || ''}${se || ''}`.trim() })));
const KOKORO = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/', MODELS = [['kokoro-v1.0.onnx', '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5', 325532387], ['voices-v1.0.bin', 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d', 28214398]];
const kdir = P('data/models/kokoro'), hasVoice = () => MODELS.every(([f, , n]) => { try { return fs.statSync(path.join(kdir, f)).size === n; } catch { return false; } });
export async function claudeStatus() {
  const c = findClaude(); if (!c) return { installed: false, signedIn: false }; const [v, a] = await Promise.all([out(c[0], [...c.slice(1), '--version']), out(c[0], [...c.slice(1), 'auth', 'status'])]); let j = {}; try { j = JSON.parse(a.text.slice(a.text.indexOf('{'), a.text.lastIndexOf('}') + 1)); } catch {}
  return { installed: v.ok, version: v.text.split(' ')[0], signedIn: !!j.loggedIn, plan: j.subscriptionType || null };
}
let gpu = null;
export async function doctor() {
  const bl = findBlender(), py = PY(), [cl, bv, pk, br] = await Promise.all([claudeStatus(), bl ? out(bl, ['--version']) : null, py ? out(py, ['-c', 'import kokoro_onnx, faster_whisper, numpy, scipy, soundfile, PIL; print("ok")'], 60000) : null,
    out(process.execPath, ['--input-type=module', '-e', 'import { chromium } from "playwright-core"; const b = await chromium.launch(); await b.close();'])]);
  gpu ||= gpuInfo(); const bver = /Blender (\d+)\.(\d+)/.exec(bv?.text || ''), blOK = !!bver && (+bver[1] > 5 || (+bver[1] === 5 && +bver[2] >= 3)), node = +process.versions.node.split('.')[0], free = (() => { try { const s = fs.statfsSync(ROOT); return Math.round(s.bavail * s.bsize / 1e9); } catch { return null; } })();
  const items = [
    { id: 'node', name: 'Node.js', ok: node >= 22, value: process.versions.node, why: 'runs this app' },
    { id: 'claude', name: 'Claude Code', ok: cl.installed, value: cl.version || 'not installed', why: 'writes the story and builds the scenes' },
    { id: 'blender', name: 'Blender', ok: blOK, value: bver ? `${bver[1]}.${bver[2]}${blOK ? '' : ' (needs 5.3 or newer)'}` : 'not installed', why: 'draws the 3D pictures' },
    { id: 'ffmpeg', name: 'ffmpeg', ok: !!findFfmpeg(), value: findFfmpeg() ? 'installed' : 'not installed', why: 'makes the final video file' },
    { id: 'python', name: 'Python tools', ok: !!pk?.ok, value: pk?.ok ? 'installed' : py ? 'some packages are missing' : 'not installed', why: 'voice, sound and word timing' },
    { id: 'browser', name: 'Caption maker', ok: br.ok, value: br.ok ? 'installed' : 'not installed', why: 'draws the captions (a small hidden browser)' },
    { id: 'voice', name: 'Free voice', ok: hasVoice(), value: hasVoice() ? 'installed' : 'not downloaded (350 MB)', why: 'the free narrator, on your computer', optional: getSettings().voice.engine !== 'kokoro' },
  ];
  return { items, ready: items.every(i => i.ok || i.optional), claude: cl, gpu, freeGB: free, canInstall: WIN || (MAC && !!which('brew')[0]), os: process.platform };
}

// ---- install ----
export const install = { running: false, step: '', log: [], error: null, done: 0, total: 0 };
const line = s => { for (const l of String(s).split(/[\r\n]+/)) { const t = l.replace(/\x1b\[[0-9;?]*[a-zA-Z]/g, '').trim(); if (t && !/^[-\\|/█▒\s]+/.test(t)) { install.log.push(t.slice(0, 200)); if (install.log.length > 60) install.log.shift(); } } };
const go = (cmd, args) => new Promise((res, rej) => { const k = spawn(cmd, args, { cwd: ROOT, env: childEnv(), windowsHide: true }); k.stdout.on('data', line); k.stderr.on('data', line); k.on('error', rej); k.on('close', c => c === 0 ? res() : rej(new Error(`exit ${c}: ${install.log.slice(-3).join(' · ')}`))); });
const PKG = { claude: ['Anthropic.ClaudeCode', ['--cask', 'claude-code']], blender: ['BlenderFoundation.Blender', ['--cask', 'blender']], ffmpeg: ['Gyan.FFmpeg', ['ffmpeg']], py: ['Python.Python.3.12', ['python@3.12']] };
const pkg = async (id, upgrade) => {
  if (WIN) { const a = ['--exact', '--id', PKG[id][0], '--source', 'winget', '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity']; try { await go('winget', [upgrade ? 'upgrade' : 'install', ...a]); } catch (e) { if (!upgrade) throw e; await go('winget', ['install', ...a]); } }
  else if (MAC && which('brew')[0]) await go('brew', [upgrade ? 'upgrade' : 'install', ...PKG[id][1]]); else throw new Error('install it by hand on this system (see README), then press Check again');
};
async function download(url, dest, sha, size) {
  fs.mkdirSync(path.dirname(dest), { recursive: true }); const r = await fetch(url); if (!r.ok) throw new Error(`download failed (${r.status})`); const h = crypto.createHash('sha256'), f = fs.createWriteStream(dest + '.part'); let n = 0, last = 0;
  for await (const c of r.body) { h.update(c); n += c.length; if (!f.write(c)) await new Promise(x => f.once('drain', x)); if (n - last > 2e7) { last = n; line(`${path.basename(dest)} ${Math.round(100 * n / size)}%`); } }
  await new Promise(x => f.end(x)); if (h.digest('hex') !== sha) { fs.rmSync(dest + '.part'); throw new Error('the download is damaged (checksum is wrong): try again'); } fs.renameSync(dest + '.part', dest);
}
const STEPS = {
  claude: ['Installing Claude Code', () => pkg('claude')], blender: ['Installing Blender (about 400 MB)', () => pkg('blender', !!findBlender())], ffmpeg: ['Installing ffmpeg', () => pkg('ffmpeg')],
  python: ['Installing the voice and sound tools', async () => { if (!PY()) { if (!basePython()) await pkg('py'); const b = basePython() || path.join(process.env.LOCALAPPDATA || '', 'Programs/Python/Python312/python.exe'); await go(b, ['-m', 'venv', P('.venv')]); } await go(PY(), ['-m', 'pip', 'install', '--disable-pip-version-check', '-r', P('engine/requirements.txt')]); }],
  browser: ['Installing the caption maker', async () => { if (!fs.existsSync(P('node_modules/playwright-core'))) await npmInstall(); await go(process.execPath, [P('node_modules/playwright-core/cli.js'), 'install', 'chromium-headless-shell']); }],
  voice: ['Downloading the free voice (350 MB)', async () => { for (const [f, sha, n] of MODELS) { const d = path.join(kdir, f); if (!fs.existsSync(d) || fs.statSync(d).size !== n) await download(KOKORO + f, d, sha, n); } }],
};
const npmInstall = () => { const cli = [path.join(path.dirname(process.execPath), 'node_modules/npm/bin/npm-cli.js'), path.join(path.dirname(process.execPath), '../lib/node_modules/npm/bin/npm-cli.js')].find(f => fs.existsSync(f)); return cli ? go(process.execPath, [cli, 'install', '--no-audit', '--no-fund']) : go('npm', ['install', '--no-audit', '--no-fund']); };
export async function installMissing(changed = () => {}) {
  if (install.running) return; Object.assign(install, { running: true, error: null, log: [], done: 0, step: 'Checking' }); const t = setInterval(changed, 700);
  try { const d = await doctor(), todo = d.items.filter(i => !i.ok && !(i.optional) && STEPS[i.id]); install.total = todo.length; for (const i of todo) { install.step = STEPS[i.id][0]; changed(); await STEPS[i.id][1](); install.done++; } install.step = 'Done'; }
  catch (e) { install.error = `${install.step}: ${e.message}`; } finally { install.running = false; clearInterval(t); changed(); }
}
// a real terminal window for Claude's own sign-in (it opens the browser and may ask for a code)
export function openSignIn() {
  const c = findClaude(); if (!c) throw new Error('Claude Code is not installed yet'); const env = childEnv();
  if (WIN) spawn('cmd', ['/c', 'start', 'Sign in to Claude', 'cmd', '/k', ...c, 'auth', 'login'], { env, detached: true, stdio: 'ignore' }).unref();
  else if (MAC) spawn('osascript', ['-e', `tell app "Terminal" to do script "${c.map(x => `'${x}'`).join(' ')} auth login"`, '-e', 'tell app "Terminal" to activate'], { detached: true, stdio: 'ignore' }).unref(); else throw new Error('open a terminal and run: claude auth login');
}
export function killTree(pid) { if (!alive(pid)) return false; if (WIN) spawnSync('taskkill', ['/PID', String(pid), '/T', '/F'], { windowsHide: true }); else { try { process.kill(-pid, 'SIGTERM'); } catch { try { process.kill(pid, 'SIGTERM'); } catch {} } } return true; }
export function stopJob() { const j = getJob(); if (j?.status !== 'running') return false; killTree(j.pid); writeJSON(JOB, { ...j, status: 'stopped', finished: Date.now() }); return true; }
export async function testKey(name) {
  const k = envFile()[name]; if (!k) return { ok: false, text: 'no key saved' };
  const t = { ELEVENLABS_API_KEY: ['https://api.elevenlabs.io/v1/voices', { 'xi-api-key': k }], YOUTUBE_API_KEY: [`https://www.googleapis.com/youtube/v3/videos?part=id&id=dQw4w9WgXcQ&key=${encodeURIComponent(k)}`, {}], FREESOUND_API_KEY: ['https://freesound.org/apiv2/search/text/?query=wind&page_size=1', { Authorization: `Token ${k}` }] }[name];
  try { const r = await fetch(t[0], { headers: t[1], signal: AbortSignal.timeout(15000) }); return { ok: r.ok, text: r.ok ? 'works' : `the key was refused (${r.status})` }; } catch { return { ok: false, text: 'could not reach the service' }; }
}
export async function elevenVoices() { const k = envFile().ELEVENLABS_API_KEY; if (!k) return []; const r = await fetch('https://api.elevenlabs.io/v1/voices', { headers: { 'xi-api-key': k }, signal: AbortSignal.timeout(15000) }); return r.ok ? (await r.json()).voices.map(v => ({ id: v.voice_id, name: v.name, preview: v.preview_url })) : []; }
