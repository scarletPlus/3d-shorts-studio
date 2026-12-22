// Timing: every time in a video comes from timeline.json (built from the recorded voice by timeline.mjs).
import { seg } from '/core/lib.js';

export async function loadTimeline(url = 'timeline.json') {
  const TL = await (await fetch(url)).json();
  const LN = Object.fromEntries(TL.lines.map(l => [l.id, l]));
  const S = id => LN[id] ? LN[id].t0 : TL.dur;                                   // start of line id
  const E = id => LN[id] ? LN[id].t1 : TL.dur;                                   // end of line id
  const norm = s => s.toLowerCase().replace(/[^a-z0-9']/g, '');
  // the start of a word in a line; several spellings can be tried ('cofferdam', 'coffer')
  const word = (id, ...alts) => { for (const w of alts) { const x = LN[id]?.words.find(x => norm(x[0]) === norm(w)); if (x) return x[1]; } console.warn('word not found', id, alts); return LN[id] ? LN[id].t0 : 0; };
  const wordEnd = (id, w) => { const x = LN[id]?.words.find(x => norm(x[0]) === norm(w)); return x ? x[2] : (LN[id]?.t1 ?? 0); };
  const SHOTS = TL.lines.map((l, i) => ({ id: l.id, a: i ? l.t0 : 0, b: i < TL.lines.length - 1 ? TL.lines[i + 1].t0 : TL.dur }));
  const shotAt = t => SHOTS.find(s => t < s.b) || SHOTS[SHOTS.length - 1];
  return { TL, LN, S, E, norm, word, wordEnd, SHOTS, shotAt, dur: TL.dur };
}

// 0→1 over fi after a, 1→0 over fo before b
export const env = (t, a, b, fi, fo) => Math.max(0, Math.min(seg(t, a, a + fi), 1 - seg(t, b - fo, b)));
