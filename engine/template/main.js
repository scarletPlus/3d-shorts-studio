// TITLE: the overlay page. Blender renders the picture (blender/build.py -> frames/f_####.jpg); this page draws each frame
// and puts the words on it. Screen points come from anchors.json, times from timeline.json. Formats: engine/kit/src/formats.js.
import { clamp, seg, lerp, back } from '/core/lib.js';
import { loadTimeline } from '/kit/src/timing.js';
import { makeCaptions, makeLabels, drawIcon, readableLabels } from '/kit/src/overlay.js';
import { makeWordCaptions, makePhraseCaptions, hudPill, termCard, stepPill, stamp, stampShots, endCard } from '/kit/src/formats.js';

const { TL, S, E, word } = await loadTimeline();
await document.fonts.load('96px "Lilita One"'); await document.fonts.load('600 96px "Fredoka"');
const AN = await (await fetch('anchors.json')).json();
const BL = (await (await fetch('bl_events.json')).json()).ev;
const cv = document.getElementById('ov'), W = (cv.width = innerWidth), H = (cv.height = innerHeight), cx = cv.getContext('2d'), U = H / 1920, SX = W / 1080;
const fidx = t => clamp(Math.round(t * AN.fps), 0, AN.n - 1);
const anc = (name, t) => { const d = AN.a[name]; if (!d) return [-999, -999]; const f = fidx(t); for (let k = 0; k < 8; k++) { const p = d[f - k] || d[f + k]; if (p) return [p[0] * SX, p[1] * U]; } return [-999, -999]; };
const off = (p, dx, dy) => [p[0] + dx * U, p[1] + dy * U];

// the picture: Blender frames
const IM = new Map();
function frame(i) {
  if (!IM.has(i)) {
    const im = new Image(); im.src = `frames/f_${String(i).padStart(4, '0')}.jpg`;
    IM.set(i, im.decode().then(() => im, () => null));
    if (IM.size > 12) IM.delete(IM.keys().next().value);
  }
  return IM.get(i);
}

const captions = makeWordCaptions(TL, { keys: [] });      // or makeCaptions (pop) / makePhraseCaptions (documentary)
const LB = [];                                              // { id, text, a: () => t0, b: () => t1, at: t => off(anc('x', t), 0, -300), to: t => anc('x', t) }
readableLabels(LB, AN.fps, W, H, AN.shots); stampShots(AN.shots);   // every text stays up for its reading time, inside its shot
const labels = makeLabels(LB, p => p);
let extra = [];

function overlay(t) {
  extra = [];
  labels.draw(cx, t, W, H);
  // extra.push(...termCard(cx, t, word('03', 'snow'), E('03'), 'SNOW CAVE', {}, W, H));
  captions(cx, t, W, H);
}

window.DUR = TL.dur;
window.render = async t => {
  const im = await frame(fidx(t));
  cx.setTransform(1, 0, 0, 1, 0, 0);
  if (im) cx.drawImage(im, 0, 0, W, H); else { cx.fillStyle = '#556'; cx.fillRect(0, 0, W, H); }
  overlay(t);
};
window.TEXTS = t => { overlay(t); return [...labels.boxes.map(b => ({ ...b })), ...extra.map(b => ({ ...b }))]; };
// sound cues: Blender's events + the overlay's (mix.py places a sound for each type with m.on(type, ...))
window.EV = (() => {
  const ev = BL.map(e => ({ ...e }));
  for (const L of LB) ev.push({ t: L.a() + .02, type: 'pop', gain: .6 });
  return ev.sort((a, b) => a.t - b.t);
})();
await window.render(+(new URLSearchParams(location.search).get('t') || 0));
window.READY = true;
