// Builds timeline.json from voice/dur.json + voice/words.json: when each line starts, and every word's absolute time.
// node engine/tools/timeline.mjs <video_dir> [--estimate]   (estimates from word counts when there is no voice yet)
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const dir = pathToFileURL(path.resolve(process.argv[2]) + path.sep);
const lines = JSON.parse(fs.readFileSync(new URL('lines.json', dir)));
const EST = process.argv.includes('--estimate') || !fs.existsSync(new URL('voice/dur.json', dir));
const dur = EST ? Object.fromEntries(lines.map(L => [L.id, L.text.split(/\s+/).length / 3.75])) : JSON.parse(fs.readFileSync(new URL('voice/dur.json', dir)));
const words = EST ? Object.fromEntries(lines.map(L => { const ws = L.text.split(/\s+/), st = dur[L.id] / ws.length; return [L.id, ws.map((w, i) => [w, i * st, (i + .85) * st])]; }))
  : JSON.parse(fs.readFileSync(new URL('voice/words.json', dir)));
if (EST) console.log('(estimated timing from word counts: no voice yet)');

// captions show the script's spelling; Whisper only gives the times ("waits" -> "Weights", "over speed" -> "overspeed", "20" -> "twenty")
const nrm = x => x.toLowerCase().replace(/[^a-z0-9]/g, '');
function spell(text, ws) {
  const sw = text.split(/\s+/), out = []; let j = 0;
  for (let i = 0; i < sw.length && j < ws.length; i++) {
    if (j + 1 < ws.length && nrm(ws[j][0]) !== nrm(sw[i]) && nrm(ws[j][0] + ws[j + 1][0]) === nrm(sw[i])) { out.push([sw[i], ws[j][1], ws[j + 1][2]]); j += 2; }
    else { out.push([sw[i], ws[j][1], ws[j][2]]); j++; }
  }
  return out.length === sw.length ? out : ws;
}
const LEAD = 0.08, GAP = 0.06, TAIL = 1.0;   // tight gaps, short tail
// a line can carry "gap": seconds of silence before it (a beat after the hook, tight into a re-hook, a breath before the payoff)
let t = LEAD; const out = [];
for (const L of lines) {
  if (out.length) t += L.gap ?? GAP;
  const d = dur[L.id];
  const w = spell(L.text, words[L.id] || []).map(([s, a, b]) => [s, +(t + Math.max(0, a)).toFixed(3), +(t + Math.min(d, b)).toFixed(3)]);
  out.push({ id: L.id, text: L.text, t0: +t.toFixed(3), t1: +(t + d).toFixed(3), words: w });
  t += d;
}
const DUR = +(t + TAIL).toFixed(2);
fs.writeFileSync(new URL('timeline.json', dir), JSON.stringify({ dur: DUR, lines: out }, null, 1));
console.log('dur', DUR); for (const L of out) console.log(L.id, L.t0, L.t1);
