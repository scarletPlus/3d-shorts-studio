// Picture + sound → the finished file: -14 LUFS, true peak under -1 dBTP (measured first, corrected, then measured again).
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
export const ff = (args, env) => { const r = spawnSync('ffmpeg', ['-hide_banner', '-nostats', ...args], { encoding: 'utf8', env, windowsHide: true, maxBuffer: 1 << 26 }); if (r.error?.code === 'ENOENT') throw new Error('ffmpeg is not installed: open the app, Setup, “Install what is missing”'); if (r.status !== 0) throw new Error('ffmpeg failed: ' + (r.stderr || r.error?.message || '').split('\n').slice(-6).join('\n')); return r.stderr; };
export function loudness(f, env) { const s = ff(['-i', f, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'], env), z = s.slice(s.lastIndexOf('Summary:')); return { lufs: +/I:\s+(-?[\d.]+)/.exec(z)?.[1], peak: +/Peak:\s+(-?[\d.]+)/.exec(z)?.[1] }; }
export const seconds = (f, env) => +spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], { encoding: 'utf8', env, windowsHide: true }).stdout.trim();
export function swapIn(tmp, out) { for (let i = 0; ; i++) try { fs.renameSync(tmp, out); return; } catch (e) { if (i > 40) throw new Error('the old video is open in another program: close it, then build again'); Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 250); } }
export function mux(video, wav, out, env, say = () => {}) {
  const s = ff(['-i', wav, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], env), j = JSON.parse(s.slice(s.lastIndexOf('{'), s.lastIndexOf('}') + 1));
  if (!Number.isFinite(+j.input_i)) throw new Error('the sound mix is silent');
  const ln = `loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=${j.input_i}:measured_TP=${j.input_tp}:measured_LRA=${j.input_lra}:measured_thresh=${j.input_thresh}:offset=${j.target_offset}:linear=true`;
  const tmp = out.replace(/\.mp4$/, '.part.mp4'), D = seconds(video, env); let ceil = -1.7, m;
  for (let i = 0; i < 4; i++) {
    const a = `[1:a]${ln},aresample=192000,alimiter=limit=${(10 ** (ceil / 20)).toFixed(4)}:attack=10:release=200:level=disabled:latency=1,aresample=48000,apad=whole_dur=${D}[a]`;
    ff(['-y', '-loglevel', 'error', '-i', video, '-i', wav, '-filter_complex', a, '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', '-ac', '2', '-t', String(D), '-movflags', '+faststart', tmp], env);
    m = loudness(tmp, env); say(`loudness ${m.lufs} LUFS, peak ${m.peak} dBTP`); if (!(m.peak > -1)) break; ceil -= m.peak + 1.3;
  }
  swapIn(tmp, out);
  return { ...m, seconds: D };
}
