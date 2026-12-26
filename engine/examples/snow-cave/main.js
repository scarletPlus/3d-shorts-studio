// Snow cave: the overlay page. Blender renders the picture (blender/build.py -> frames/f_####.jpg); this page draws each frame
// and puts the words on it. Screen points come from anchors.json, times from timeline.json. Formats: engine/kit/src/formats.js.
import { clamp, seg, lerp, back } from '/core/lib.js';
import { loadTimeline } from '/kit/src/timing.js';
import { makeCaptions, makeLabels, drawIcon } from '/kit/src/overlay.js';
import { makeWordCaptions, makePhraseCaptions, hudPill, termCard, stepPill, stamp, endCard } from '/kit/src/formats.js';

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

const captions = makeWordCaptions(TL, { keys: ['minus', 'forty.', 'dig', 'trapped', 'air,', 'heat.', 'snow', 'cave.'] });
const T = { forty: word('01', 'forty.'), dig: word('02', 'dig'), air: word('02', 'trapped'), heat: word('02', 'heat.'), congrats: word('03', 'Congratulations!'), roof: word('03', 'snow') - .1 };
const LB = [
  { id: 'air', text: 'TRAPPED AIR', a: () => T.air - .3, b: () => S('03') - .02, at: t => off(anc('wall', t), -60, -330), to: t => anc('wall', t) },
];
const labels = makeLabels(LB, p => p);
let extra = [];

function overlay(t) {
  extra = [];
  labels.draw(cx, t, W, H);
  const temp = t => -10 - 30 * Math.min(1, Math.max(0, (t - .3) / (T.forty - .3)));
  extra.push(...hudPill(cx, t, .25, T.congrats - .1, temp, { label: 'OUTSIDE', fmt: v => `${Math.round(v)}°`, y: 300, color: '#7fd3ff' }, W, H));
  extra.push(...endCard(cx, t, T.congrats - .3, T.roof, 'YOU BUILT A SNOW CAVE', { y: 380, line1: 'CONGRATS!' }, W, H));      // gone when the roof cracks: the joke needs a clear picture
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
  ev.push({ t: .25, type: 'pop', gain: .5 }, { t: T.congrats - .05, type: 'ding', gain: 1 });
  return ev.sort((a, b) => a.t - b.t);
})();
await window.render(+(new URLSearchParams(location.search).get('t') || 0));
window.READY = true;
