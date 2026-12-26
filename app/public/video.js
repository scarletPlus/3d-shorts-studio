// One video: what is happening, the talk with Claude, its scenes, pictures and words, and later how it did. The same page for a video in work and for a finished one.
import { $, el, once, api, toast, many, clock, dur, day, when, time, copyButton, twice, src, frame, swap, flip, partOf, movie, openBig, wall, stopAll } from './ui.js';
import { commentsBox, studio, NUMBERS, out } from './comments.js';

export const STAGE = { script: 'Writing the script', voice: 'Recording the voice', look: 'Designing the shots', rough: 'Making the small version', render: 'Rendering', build: 'Final build', done: 'Finished' };
const AFTER = [['24h', '24 hours', 24], ['48h', '48 hours', 48], ['7d', '7 days', 168]], place = l => /tiktok/.test(l) ? 'TikTok' : /instagram/.test(l) ? 'Instagram' : 'Facebook';
export const lineOf = v => v.group === 'hold' ? `On hold since ${day(v.hold.since)}` : v.group === 'posted' ? `${v.posted.at > Date.now() ? 'Goes out' : 'Posted'} ${when(v.posted.at)}` : v.group === 'finished' ? `Finished ${day(v.final)}` : STAGE[v.stage] || 'Started';
export const count = n => n.toLocaleString('en-US'), counts = s => s ? [['view', s.views], ['like', s.likes], ['comment', s.comments]].filter(x => x[1] != null).map(([w, n]) => [count(n), n === 1 ? w : `${w}s`]) : [];
export const NOW = ([, p, now]) => now && p % 100 === 0 ? 'Now' : p >= 100 ? 'Done' : p ? `${p}%` : 'Later', gauge = (p, label) => el('progress', { max: 100, value: p, 'aria-label': label });
export async function openThumb(slug, title) { try { (await import('./thumb.js')).openThumb(slug, { title }); } catch (e) { console.error(e); toast('The thumbnail maker could not be opened. Load this page again.'); } }

// ---------- one scene: a line of the script and what is seen while it is spoken ----------
const STATE = ['Only the words so far', 'Test pictures', 'Small moving version', 'Finished'], KEY = ['only words', 'with test pictures', 'moving', 'finished'];
function sceneCard(slug, get) {
  let s = null, f = null, key = ''; const img = el('img', { alt: '', hidden: true }), none = el('span', { class: 'none' }, 'No picture yet'), playb = el('i', { class: 'playb' }), bar = el('i'), prog = el('span', { class: 'prog', hidden: true }, bar);
  const mine = () => get().pics.filter(p => p.s === s.id), tests = () => mine().map(p => ({ url: src(slug, p), l: p.l, k: p.k, t: p.t })), box = el('button', { class: 'box', onclick: () => f ? f.on ? f.stop() : f.play() : mine().length && openBig(tests()) }, img, none, playb, prog);
  const large = el('button', { class: 'corner', 'aria-label': 'Open large', title: 'Open large', onclick: () => { if (!s.play) return openBig(tests()); const l = get().scenes.filter(x => x.play); openBig(l.map(x => ({ part: partOf(slug, x), l: x.text, k: STATE[x.state], t: x.t })), l.findIndex(x => x.id === s.id)); } });
  const say = el('p', { class: 'said' }), pill = el('span', { class: 'pill' }), info = el('div', { class: 'dim small' }), node = el('article', { class: 'item scene' }, el('div', { class: 'pics' }, box, large), pill, say, info);
  return { node, show() { node.scrollIntoView({ block: 'center' }); f?.play(); }, set(x, i) {
    const l = get().pics.filter(p => p.s === x.id), k = JSON.stringify([x, i, l.length, l[0]?.t]); if (k === key || f?.on) return; key = k; s = x;
    say.textContent = x.text; say.title = x.text; pill.className = `pill st${x.state}`; pill.textContent = STATE[x.state];
    info.replaceChildren(`${clock(x.a)} to ${clock(x.b)}`, ...(x.part ? [`, ${x.part[0]} of ${x.part[1]} final pictures`] : []), ...(l.length ? [' · ', el('button', { class: 'text', onclick: () => openBig(tests()) }, many(l.length, 'test picture'))] : []));
    box.querySelector('canvas')?.remove(); f = null; box.classList.remove('on'); playb.hidden = !x.play; prog.hidden = true; const still = l.find(p => !p.words) || l[0];
    if (x.play) { f = flip([partOf(slug, x)], { onmove: v => { bar.style.width = `${v / f.total * 100}%`; }, onstate: on => { box.classList.toggle('on', on); prog.hidden = false; if (on && !box.querySelector('canvas')) img.after(f.canvas); } }); swap(img, frame(slug, x.play, x.play.f[Math.floor(x.play.f.length * .45)])); } else if (still) swap(img, src(slug, still));
    const pic = x.play || still; none.hidden = !!pic; if (!pic) img.hidden = true; large.hidden = !pic; box.disabled = !pic; box.setAttribute('aria-label', `${x.play ? 'Play' : 'Open large'}: scene ${i + 1}`);
  } };
}

// ---------- the player: finished video, newest picture of a render, small version, or the scenes in a row ----------
function player(slug, get) {
  const view = el('div', { class: 'view' }), tabs = el('div', { class: 'tabs', role: 'group', 'aria-label': 'What to watch' }), note = el('p', { class: 'dim small' }), node = el('div', { class: 'left' }, view, tabs, note); let pick = null, key = '', live = null, row = null;
  const NAME = { final: 'Finished video', live: 'Being drawn', rough: 'Small version', row: 'Scene by scene' };
  const busy = () => { const v = view.querySelector('video'); return v ? !v.paused : !!row?.on; };
  function rows(D) {
    const parts = D.scenes.map(s => partOf(slug, s, s.play ? null : D.pics.find(p => p.s === s.id && !p.words) || D.pics.find(p => p.s === s.id), true)), bar = el('input', { type: 'range', min: 0, max: 1000, value: 0, 'aria-label': 'Move through the video' }), btn = el('button', {}, 'Play'), num = el('span', { class: 'dim small' }), i = el('i', { class: 'playb' });
    const f = row = flip(parts, { loop: false, onmove: (t, n) => { bar.value = t / f.total * 1000; num.textContent = `${clock(t)} / ${clock(f.total)}`; note.textContent = `Scene ${n + 1} of ${parts.length}, no sound.${D.scenes[n].play ? '' : D.scenes[n].tests ? ' Only a test picture so far.' : ' No picture yet.'}`; }, onstate: on => { btn.textContent = on ? 'Pause' : 'Play'; i.hidden = on; } });
    f.canvas.onclick = btn.onclick = () => f.on ? f.stop() : f.play(); bar.oninput = () => f.seek(bar.value / 1000 * f.total); view.replaceChildren(f.canvas, i, el('div', { class: 'under' }, btn, bar, num)); f.seek(0);
  }
  return { node, set(D, job) {
    const on = job?.status === 'running' && ['render', 'cloud', 'rough'].includes(job.kind) && job.last, have = { ...(on ? { live: job.kind } : {}), ...(D.final ? { final: D.final } : {}), ...(D.rough ? { rough: D.rough.t } : {}), ...(D.scenes.some(s => s.state) ? { row: D.scenes.map(s => [s.id, s.state, s.play?.t, s.play?.f.length]) } : {}) };
    const auto = have.live ? 'live' : D.final && D.final >= (D.rough?.t || 0) ? 'final' : have.rough ? 'rough' : have.row ? 'row' : D.final ? 'final' : ''; if (pick && !have[pick]) pick = null; const cur = pick || auto;
    once(tabs, [Object.keys(have), cur], () => Object.keys(have).length > 1 ? Object.keys(have).map(k => el('button', { 'aria-pressed': String(k === cur), onclick: () => { pick = k; key = ''; stopAll(); this.set(D, job); } }, NAME[k])) : []);
    if (cur === 'live') { const u = `/v/${slug}/${job.kind === 'rough' ? 'rough' : 'frames'}/${job.last}?t=${Math.round(job.lastT)}`; if (!live?.isConnected) { live = el('img', { alt: 'The newest picture' }); view.replaceChildren(live); } swap(live, u); note.textContent = `The newest picture, at ${clock(+job.last.slice(2, -4) / 30)} in the video.`; key = 'live'; return; }
    const k = JSON.stringify([cur, have[cur]]); if (k === key || (key && busy())) return; key = k; row?.stop(); row = null; note.textContent = '';
    if (!cur) view.replaceChildren(el('p', { class: 'dim' }, 'The first pictures appear here as Claude makes them.')); else if (cur === 'row') rows(D);
    else if (cur === 'final') view.replaceChildren(movie(`/v/${slug}/${slug}.mp4?t=${D.final}`)); else { view.replaceChildren(movie(`/v/${slug}/rough/rough.mp4?t=${D.rough.t}`)); note.textContent = `The whole video, small and quick to make${D.rough.sound === 'none' ? ', no sound yet' : D.rough.sound === 'voice' ? ', with the voice' : ', with sound'}. Judge the story and the pace here, not the picture quality.`; }
  }, stop: () => row?.stop() };
}

// ---------- the page ----------
export function videoPage(slug, { talk, put, drafts, cloud }) {
  let S = null, c = null, D = null, got = '', loading = false, form = false, edit = ''; const cards = new Map(), get = () => D, play = player(slug, get), sec = (title, sub, ...kids) => el('section', {}, el('h2', {}, title), sub ? el('p', { class: 'dim sub' }, sub) : null, ...kids);
  const h = el('h1'), line = el('p', { class: 'dim' }), chat = el('div', { class: 'chat' }), acts = el('div'), words = el('div'), did = el('div'), seen = el('div'), whole = el('div'), talks = commentsBox(slug), say = el('textarea', { rows: 1, 'data-keep': `say-${slug}`, 'aria-label': 'Message to Claude', placeholder: 'Tell Claude what to change', value: drafts[`say-${slug}`] || '' }), send = el('button', {}, 'Send');
  const doing = el('div', { class: 'doing', role: 'status' }), pct = el('span', { class: 'num' }), fill = el('i'), stepT = el('span'), facts = el('div', { class: 'facts' }), stopJob = el('button', { 'data-do': 'jobstop' }, 'Stop'), meter = el('div', { class: 'meter', hidden: true }, el('div', { class: 'row' }, pct, el('span', { class: 'grow' }, stepT), stopJob), el('div', { class: 'bar' }, fill), facts), plan = el('div');
  const talkBox = el('div', { class: 'stack' }, chat, el('form', { class: 'say', 'data-form': 'say', 'data-where': slug }, say, el('div', { class: 'row end' }, send))), right = el('div', { class: 'right' }), strip = el('div', { class: 'strip', role: 'group', 'aria-label': 'The scenes in order, each as wide as it is long' }), key = el('div', { class: 'key' }), grid = el('div', { class: 'grid' }), script = el('div', { class: 'script' }), swipe = el('div'), newest = el('div');
  const scenes = sec('Scenes', 'Every scene is one line of the script. Click one to see it move.', strip, key, grid, script), pictures = sec('Newest pictures', 'Tests are small and rough on purpose. Click one to see it large, then use the arrow keys.', newest), rest = el('div', { class: 'rest' }, scenes, swipe, pictures);
  const node = el('div', { class: 'film' }, el('div', { class: 'work' }, play.node, right), rest);

  function what() {                           // one plain line about what is happening
    const b = S.busy?.where === slug ? S.busy : null, j = S.job?.slug === slug ? S.job : null, on = j?.status === 'running', a = S.ask[slug];
    once(doing, [b?.doing, b?.since, on, !!a, c.group, c.stage, !!S.busy, S.waiting?.slug], () => b ? el('div', { class: 'row' }, el('div', { class: 'busy grow' }, el('i'), el('span', {}, `Claude is working: ${b.doing} · `, el('span', { 'data-since': b.since }))), el('button', { 'data-do': 'stop' }, 'Stop'))
      : on ? el('p', {}, 'This runs by itself. You can close this page, but keep the black studio window open.') : a ? el('p', { class: 'turn' }, 'Your turn: Claude has a question below.') : c.group === 'hold' ? el('p', {}, `This video is on hold.${c.hold.note ? ` ${c.hold.note}` : ''}`)
      : c.group !== 'making' ? [] : S.busy ? el('p', {}, 'Waiting: Claude is working on something else right now.') : el('p', {}, 'Nothing is running for this video. Write to Claude below to go on.'));
    doing.hidden = !doing.children.length; meter.hidden = !on; if (on) {
      pct.textContent = `${j.pct}%`; fill.style.width = `${j.pct}%`; stepT.textContent = j.step; const gpu = j.kind === 'cloud' ? 'a rented card' : j.cpu ? 'the processor' : (S.settings.bench?.gpu || S.doctor?.gpu?.name || 'your graphics card').replace('NVIDIA GeForce ', '');
      once(facts, [j.cpu, j.done, j.secPerFrame, j.etaSec, j.started], () => [...(j.total ? [['Pictures', `${j.done} of ${j.total}`], ['Each one', j.secPerFrame ? `${j.secPerFrame} s` : 'measuring'], ['Time left', j.etaSec != null ? `about ${dur(j.etaSec)}` : 'measuring']] : []), ['Running for', el('span', { 'data-since': j.started })], ['On', gpu]].map(([k, v]) => el('span', {}, el('span', { class: 'dim' }, k), ' ', v)));
    }
    const e = D?.estimate, f = D?.frames, left = f ? f.total - f.done : 0; once(plan, [on, c.group, e, f, j?.status, j?.error, S.settings.runpod], () => on || c.group !== 'making' || !f?.total || !left ? [] : el('div', { class: 'small stack tight' }, e ? el('span', { class: 'dim' }, `The full render takes about ${dur(Math.max(60, e.secPerFrame * left))} on this computer (${left} pictures, ${e.secPerFrame} s each${f.done ? `, ${f.done} are done` : ''}).`) : null, j?.status === 'failed' ? el('span', { class: 'bad' }, (j.error || '').split('\n')[0]) : null, S.settings.runpod && e ? el('div', {}, el('button', { onclick: () => cloud(slug) }, 'Use a rented graphics card')) : null));
  }

  // ---------- a finished video: files, posting, numbers ----------
  const go = async (name, b) => { const r = await api(name, { slug, ...b }); if (r) { form = false; edit = ''; paint(); } return r; };
  function actions() {
    once(acts, [c.group, c.final, c.thumb, c.posted, c.tube, form, c.pics > 0], () => {
      const stop = twice('Put on hold', 'Really put it on hold?', () => go('video/hold', { on: true })), thumb = c.pics || c.final ? el('button', { onclick: () => openThumb(slug, c.title) }, c.thumb ? 'Change the thumbnail' : 'Make the thumbnail') : null, folder = el('button', { class: 'quiet', 'data-folder': slug }, 'Open folder');
      const file = c.final ? el('a', { class: `btn ${c.group === 'finished' ? 'go' : ''}`, href: `/v/${slug}/${slug}.mp4`, download: `${slug}.mp4` }, 'Download video') : null; if (form) return postForm();
      if (c.group === 'hold') return el('div', { class: 'row' }, el('button', { class: 'go', onclick: () => go('video/hold', { on: false }) }, 'Go on with this video'), file, folder); if (c.group === 'making') return el('div', { class: 'row' }, file, thumb, stop, folder);
      if (c.group === 'finished') return el('div', { class: 'row' }, file, thumb, el('button', { onclick: () => { form = true; actions(); } }, 'I posted it'), stop, folder, out('https://studio.youtube.com', 'Upload it in YouTube Studio'));
      return el('div', { class: 'row' }, el('a', { class: 'btn', href: c.tube ? studio(c.tube) : c.posted.link, target: '_blank', rel: 'noreferrer' }, c.tube ? 'Open in YouTube Studio' : `Open on ${place(c.posted.link)}`), file, thumb, el('button', { class: 'quiet', onclick: () => { form = true; actions(); } }, 'Change link or date'), folder);
    });
  }
  function postForm() {
    const at = new Date(c.posted?.at || Date.now()), l = el('input', { type: 'text', value: c.posted?.link || '', placeholder: 'https://youtube.com/shorts/…', autocomplete: 'off' }), t = el('input', { type: 'datetime-local', value: new Date(at - at.getTimezoneOffset() * 6e4).toISOString().slice(0, 16) });
    return el('form', { class: 'panel stack', onsubmit: e => { e.preventDefault(); e.stopPropagation(); go('video/posted', { link: l.value, at: new Date(t.value).getTime() }); } }, el('label', {}, 'The link of the posted video', l), el('label', {}, 'When it went out, or will go out', t), el('div', { class: 'row' }, el('button', { class: 'go' }, 'Save'), el('button', { type: 'button', onclick: () => { form = false; actions(); } }, 'Cancel'), c.posted ? twice('It is not posted after all', 'Really remove the link?', () => go('video/posted', { undo: true })) : null), el('p', { class: 'dim small' }, 'You post it yourself. This only tells the studio where it is, so it can show comments and ask for the numbers.'));
  }
  function howDidItDo() {
    const L = c.learned, age = c.posted ? (Date.now() - c.posted.at) / 36e5 : 0; once(did, [c.group, c.posted, L, edit, AFTER.map(a => age >= a[2]), !!S.busy, c.tube, c.due], () => c.group !== 'posted' ? [] : sec('How did it do?', c.tube ? [out(studio(c.tube, NUMBERS), 'Open the numbers in YouTube Studio'), '. "Stayed to watch" is under Engagement.'] : 'Look up the numbers where you posted it.',
      el('div', { class: 'three' }, AFTER.map(([k, name, hours]) => {
        const x = L?.checks?.[k], due = age >= hours, box = (...kids) => el('div', { class: `panel ${k === c.due ? 'due' : ''}` }, el('h3', {}, `After ${name}`), ...kids);
        if (x && edit !== k) return box(el('dl', {}, [['Views', x.views?.toLocaleString('en-US')], ['Stayed to watch', x.stayed], ['Average watched', x.watched], ['Likes', x.likes?.toLocaleString('en-US')], ['Comments', x.comments?.toLocaleString('en-US')]].filter(([, b]) => b).flatMap(([a, b]) => [el('dt', {}, a), el('dd', {}, b)])), el('button', { class: 'quiet', onclick: () => { edit = k; howDidItDo(); } }, 'Change')); if (!due) return box(el('p', { class: 'dim' }, `Comes ${when(c.posted.at + hours * 36e5)}.`));
        const f = (n, l, ph, v) => el('label', {}, l, el('input', { name: n, type: 'text', autocomplete: 'off', placeholder: ph, value: v ?? '' }));
        return box(el('form', { class: 'stack', onsubmit: e => { e.preventDefault(); e.stopPropagation(); go('video/numbers', { after: k, ...Object.fromEntries(new FormData(e.target)) }); } }, f('views', 'Views', '1200', x?.views), f('stayed', 'Stayed to watch', '71%', x?.stayed), f('watched', 'Average watched', '82% or 0:41', x?.watched?.split(' ')[0]), el('div', { class: 'two' }, f('likes', 'Likes', '40', x?.likes), f('comments', 'Comments', '12', x?.comments)), el('div', { class: 'row' }, el('button', { class: k === c.due ? 'go' : '' }, 'Save'), edit === k ? el('button', { type: 'button', onclick: () => { edit = ''; howDidItDo(); } }, 'Cancel') : null)));
      })), L?.learned?.length ? [el('h3', {}, 'What we learned'), el('ul', {}, L.learned.map(x => el('li', {}, x)))] : null, lessonRow(L)));
    const f = did.querySelector('.due form'); if (f && c.stats && !f.dataset.filled) { f.dataset.filled = '1'; for (const n of ['views', 'likes', 'comments']) if (!f.elements[n].value && c.stats[n] != null) f.elements[n].value = c.stats[n]; }        // what YouTube already told us
  }
  function lessonRow(L) {
    const i = el('input', { type: 'text', autocomplete: 'off', placeholder: 'What did this video teach you? One sentence' }); return el('form', { class: 'row', onsubmit: async e => { e.preventDefault(); e.stopPropagation(); if (await go('video/lesson', { text: i.value })) i.value = ''; } }, el('span', { class: 'grow' }, i), el('button', {}, 'Write it down'),
      Object.keys(L?.checks || {}).length ? el('button', { type: 'button', disabled: !!S.busy, onclick: () => api('answer', { where: slug, text: 'The numbers are in. What do they teach us? Write the lesson down, and change nothing in this video.' }) }, 'Ask Claude what they mean') : null);
  }
  function texts() {
    once(words, [D.words, D.credits, D.checks, c.group === 'posted'], () => !D.words.length && !D.credits && !D.checks ? [] : sec('Words to post', D.words.length ? 'Copy them into YouTube Studio when you upload.' : '', el('div', { class: 'stack' }, D.words.map(w => el('div', { class: 'panel' }, el('div', { class: 'row' }, el('h3', { class: 'grow' }, w.h), w.copy ? copyButton(w.copy) : null), el('p', { class: 'text-block' }, w.x))),
      D.credits ? el('details', {}, el('summary', {}, 'Credits of the material we used'), el('p', { class: 'text-block' }, D.credits)) : null, D.checks ? el('details', { open: D.checks.some(x => !x.ok) }, el('summary', {}, D.checks.every(x => x.ok) ? 'All automatic checks passed' : 'Some automatic checks need a look'), el('ul', { class: 'plain' }, D.checks.map(x => el('li', { class: x.ok ? '' : 'bad' }, `${x.ok ? '✓' : '✕'} ${x.name}: ${x.value}`)))) : null)));
  }

  // ---------- scenes and pictures ----------
  function board() {
    const l = D.scenes, any = l.some(s => s.play || s.tests); scenes.hidden = !l.length; strip.hidden = key.hidden = grid.hidden = !any; scenes.querySelector('.sub').hidden = !any; script.hidden = any;
    if (!any) { once(script, l.map(s => s.text), () => el('ol', {}, l.map(s => el('li', {}, s.text)))); scenes.firstChild.textContent = 'The script'; } else {
      scenes.firstChild.textContent = 'Scenes'; if (strip.children.length !== l.length) strip.replaceChildren(...l.map((s, i) => el('button', { onclick: () => cards.get(D.scenes[i].id)?.show() })));
      l.forEach((s, i) => { const b = strip.children[i], tip = `Scene ${i + 1}, ${STATE[s.state].toLowerCase()}`; b.className = `st${s.state}`; b.style.flexGrow = Math.max(.5, s.b - s.a); if (b.title !== tip) { b.title = tip; b.setAttribute('aria-label', tip); } });
      once(key, l.map(s => s.state), () => [3, 2, 1, 0].map(k => [k, l.filter(s => s.state === k).length]).filter(x => x[1]).map(([k, n]) => el('span', { class: `st${k}` }, el('i'), el('b', {}, String(n)), ` ${KEY[k]}`)));
      const ids = l.map(s => s.id).join(); if (grid.dataset.ids !== ids) { grid.dataset.ids = ids; cards.clear(); grid.replaceChildren(...l.map(s => { const x = sceneCard(slug, get); cards.set(s.id, x); return x.node; })); } l.forEach((s, i) => cards.get(s.id).set(s, i));
    }
    const w = D.swipe; once(swipe, w || 0, () => !w ? [] : sec('Where people may swipe away', w.holds.length ? `Stretches of the ${w.from === 'rough' ? 'small version' : 'finished video'} where the picture hardly changes. Ask Claude to cut them or make something happen there.` : `The ${w.from === 'rough' ? 'small version' : 'finished video'} has no long stretch without a change. Good.`,
      w.holds.length ? el('ul', { class: 'holds' }, w.holds.map(x => { const s = l.find(y => y.id === x.line) || l.findLast(y => x.a >= y.a); return el('li', {}, el('b', {}, `${clock(x.a)} to ${clock(x.b)}`), s ? ` ${s.text}` : ''); })) : null, w.sheets.length ? el('p', {}, el('button', { onclick: () => openBig(w.sheets.map(f => ({ url: `/v/${slug}/sheets/${f}?t=${w.made}`, l: 'The whole video, one picture every half second' }))) }, 'See the video as rows of pictures')) : null));
    pictures.hidden = !D.pics.length; once(newest, D.pics.map(p => [p.u, p.t]), () => wall(slug, D.pics));
  }
  async function load() {
    if (loading || !c || got === c.rev) return; loading = true; const rev = c.rev;
    try { const r = await fetch(`/api/video/${slug}`); if (r.ok) { D = await r.json(); got = rev; D.pics = D.pics.map(p => ({ ...p, l: p.at === null ? 'Picture' : `At ${clock(p.at)}`, k: p.words ? 'With the words on top' : 'Test picture' })); paint(); } } catch {} finally { loading = false; }
  }
  let order = ''; function paint() {
    h.textContent = c.title; line.textContent = [lineOf(c), c.seconds ? `${Math.round(c.seconds)} seconds` : ''].filter(Boolean).join(' · '); send.disabled = !!S.busy; const rare = c.group === 'finished' || c.group === 'posted';
    if (order !== c.group) { order = c.group; right.replaceChildren(h, line, seen, whole, doing, meter, plan, ...(rare ? [acts, talks.node, did, words, sec('Talk to Claude about this video', '', talkBox)] : [talkBox, acts, words])); }
    once(whole, [c.group === 'making' && c.prog], () => c.group !== 'making' || !c.prog ? [] : el('div', { class: 'whole' }, el('div', { class: 'row' }, el('b', { class: 'num' }, `${c.prog.done}%`), el('div', { class: 'grow' }, el('span', {}, 'of this video is done'), gauge(c.prog.done, 'The whole video'))),
      el('ol', { class: 'steps' }, c.prog.steps.map(s => { const w = NOW(s); return el('li', { class: w === 'Done' ? 'ok' : s[2] ? 'on' : '' }, el('span', {}, s[0]), gauge(s[1], s[0]), el('b', {}, w)); }))));
    what(); put(chat, talk(slug, null, true), `chat-${slug}`); actions(); howDidItDo(); talks.set(S, c); once(seen, [c.group, c.stats], () => c.group === 'posted' && c.stats ? el('div', { class: 'seen' }, counts(c.stats).map(([n, w]) => el('span', {}, el('b', { class: 'num' }, n), ' ', w)), el('span', { class: 'dim small' }, time(c.stats.at))) : []); if (D) { play.set(D, S.job?.slug === slug ? S.job : null); texts(); board(); } rest.hidden = !D;
  }
  return { slug, node, set(s) { S = s; c = s.videos.find(v => v.slug === slug) || null; if (!c) return node.replaceChildren(el('p', { class: 'panel' }, 'This video is not here any more.')); paint(); load(); }, close: () => { play.stop(); stopAll(); } };
}
