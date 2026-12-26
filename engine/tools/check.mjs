// The checks every finished video goes through: loudness, black frames, reading time, what Whisper heard in the voice, and the swipe check.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { P, PY, vdir, readJSON } from '../../app/lib/core.mjs';
import { loudness, seconds } from './mux.mjs';
export function check(slug, env) {
  const d = vdir(slug), f = path.join(d, `${slug}.mp4`), items = []; const add = (name, ok, value) => items.push({ name, ok, value });
  if (!fs.existsSync(f)) throw new Error('no finished video yet: node studio.mjs build ' + slug);
  const l = loudness(f, env); add('Loudness', Math.abs(l.lufs + 14) <= 1 && l.peak <= -.9, `${l.lufs} LUFS, peak ${l.peak} dBTP`);
  const s = seconds(f, env); add('Length', s <= 180, `${s.toFixed(1)} s`);
  const b = spawnSync('ffmpeg', ['-hide_banner', '-i', f, '-vf', 'blackdetect=d=0.1:pix_th=0.06', '-an', '-f', 'null', '-'], { encoding: 'utf8', env, windowsHide: true, maxBuffer: 1 << 26 }).stderr.match(/black_start:[\d.]+/g) || [];
  add('No black frames', !b.length, b.length ? 'black at ' + b.map(x => x.slice(12) + ' s').join(', ') : 'none');
  const r = spawnSync(process.execPath, [P('engine/core/render/readcheck.mjs'), d, '--size', '1080x1920'], { encoding: 'utf8', env, windowsHide: true }), bad = (r.stdout || '').split('\n').filter(x => /^BAD(?!\s+hud)/.test(x));   // live counters (hud…) change on purpose
  add('Text stays long enough to read', !bad.length, r.status === 2 ? 'no extra text on screen' : bad.length ? bad.map(x => { const m = /at\s+([\d.]+)s.*?need\s+([\d.]+)s\s+got\s+([\d.]+)s\s+"(.*)"/.exec(x); return m ? `“${m[4]}” at ${(+m[1]).toFixed(1)} s is up for ${(+m[3]).toFixed(1)} s, needs ${(+m[2]).toFixed(1)} s` : x; }).join('; ').slice(0, 600) : 'all of it');
  const h = readJSON(path.join(d, 'voice/heard.json')); if (h) { const w = Object.entries(h).filter(([, k]) => k < .8).map(([i]) => i); add('Voice says the script', !w.length, w.length ? 'listen to lines ' + w.join(', ') : 'every line'); }
  if (PY() && spawnSync(PY(), [P('engine/tools/strip.py'), d, 'video'], { env, windowsHide: true }).status === 0) { const w = readJSON(path.join(d, 'sheets/strip.json'), {}).holds || []; add('The picture keeps changing', !w.length, w.length ? `hardly changes at ${w.map(x => `${x.a.toFixed(1)}–${x.b.toFixed(1)} s`).join(', ')}: people may swipe there` : 'no still stretch over 1.5 s'); }
  const n = items.filter(i => !i.ok); return { items, text: n.length ? 'Needs a look: ' + n.map(i => `${i.name} (${i.value})`).join('; ') : 'All checks passed.' };
}
