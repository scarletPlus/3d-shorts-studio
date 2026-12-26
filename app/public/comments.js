// The comments under one posted video: read them, get drafts from Claude, copy the one you like and post it yourself in YouTube Studio. Nothing here can post anything. Comments are shown as plain text only.
import { el, once, ask, many, time, copyButton } from './ui.js';

export const studio = (id, part = 'edit') => `https://studio.youtube.com/video/${encodeURIComponent(id)}/${part}`, NUMBERS = 'analytics/tab-overview/period-default';
export const out = (href, ...kids) => el('a', { href, target: '_blank', rel: 'noreferrer' }, ...kids);
export function commentsBox(slug) {
  let S = null, V = null, data = null, hide = false, writing = null, started = false, more = 3, looking = false;
  const ready = () => S?.doctor?.claude.signedIn !== false, lock = () => { for (const b of node.querySelectorAll('[data-ai]')) b.disabled = !!writing || !ready(); look.disabled = looking || !!writing; look.textContent = looking ? 'Looking on YouTube…' : 'Look for new comments'; };
  const ai = (props, ...kids) => el('button', { ...props, 'data-ai': true }, ...kids), bad = () => el('p', { class: 'bad', role: 'alert' });

  function drafts(what, first) {              // the buttons and the drafts under one comment
    let d = first; const box = el('div', { class: 'drafts' }), msg = bad();
    async function go(how) {
      if (writing) return; msg.textContent = ''; const b = { slug, ...what(), how, drafts: d?.options || [] }; if (!b.comment.trim()) { msg.textContent = 'Paste the comment into the box first.'; return; }
      writing = box; lock(); box.replaceChildren(el('div', { class: 'row' }, el('div', { class: 'busy' }, el('i'), el('span', {}, 'Claude is writing · ', el('span', { 'data-since': Date.now() }))), el('button', { onclick: () => ask('comments/stop').catch(() => {}) }, 'Stop')));
      try { const r = await ask('comments/draft', b); if (r.draft) d = r.draft; } catch (e) { msg.textContent = e.message; } writing = null; draw(); lock();
    }
    function draw() {
      if (!d) return box.replaceChildren(ai({ onclick: () => go('new') }, 'Draft a reply'), msg); if (d.none) return box.replaceChildren(el('p', { class: 'dim' }, `Claude would leave this one without a reply. ${d.none[0].toUpperCase()}${d.none.slice(1)}`), msg);
      box.replaceChildren(...d.options.map(t => el('div', { class: 'draft' }, el('p', { dir: 'auto' }, t), copyButton(t))), el('p', { class: 'dim small' }, d.facts ? 'Written with the checked facts of this video. Read it once before you post it.' : 'No checked fact fits this comment, so the drafts should not state any.'),
        el('div', { class: 'row' }, ai({ onclick: () => go('shorter') }, 'Shorter'), ai({ onclick: () => go('friendlier') }, 'Friendlier'), ai({ onclick: () => go('question') }, 'Ask a question back'), ai({ onclick: () => go('other') }, 'Other drafts')), msg);
    }
    draw(); return box;
  }
  async function read(how) {
    msg.textContent = ''; looking = how === 'comments/look'; lock(); try { data = await ask(how, { slug }); msg.textContent = data.note || ''; } catch (e) { msg.textContent = e.message; } looking = false; show(); lock();
  }

  const msg = bad(), groups = el('div'), help = el('div'), when = el('span', { class: 'dim' }), look = el('button', { onclick: () => read('comments/look') }), link = el('span'), chk = el('input', { type: 'checkbox', onchange: () => { hide = chk.checked; show(); } }), answered = el('label', { class: 'switch small' }, chk, 'Hide the ones you answered');
  const text = el('textarea', { id: 'pasted', rows: 3, maxLength: 5000 }), paste = el('div', { class: 'panel stack', hidden: true }), open = el('button', { 'aria-expanded': 'false', onclick: () => { paste.hidden = !paste.hidden; open.setAttribute('aria-expanded', String(!paste.hidden)); if (!paste.hidden) text.focus(); } }, 'Paste a comment');
  let own = null; const fresh = () => { const n = drafts(() => ({ comment: text.value })); own?.replaceWith(n); own = n; return n; };
  text.addEventListener('input', () => { if (writing !== own && own.querySelector('.draft, .dim')) { fresh(); lock(); } }); paste.append(el('label', { htmlFor: 'pasted' }, 'The comment'), text, fresh());
  const node = el('section', { class: 'comments', hidden: true }, el('h2', {}, 'Comments'), el('p', { class: 'dim sub' }, 'Claude writes drafts, you copy the one you like and post it yourself. Nothing here can post, like or delete anything.'), help, el('div', { class: 'row' }, look, open, link), el('div', { class: 'row small' }, when, el('span', { class: 'grow' }), answered), msg, paste, groups);

  const row = c => el('article', { class: 'panel comment' }, el('p', { class: 'said-by', dir: 'auto' }, c.text), el('p', { class: 'dim small' }, time(c.at), ` · ${many(c.likes, 'like')} · ${c.replies === 1 ? '1 reply' : `${c.replies} replies`}`, c.answered ? el('b', { class: 'ok' }, ' · You answered') : ''), drafts(() => ({ comment: c.text, id: c.id }), c.draft));
  function show() {
    const x = data; when.replaceChildren(...(x?.at ? ['Last looked ', time(x.at), x.more ? ', the newest 50 comments' : ''] : [])); if (!x) return groups.replaceChildren(); const l = x.items.filter(c => !hide || !c.answered); answered.hidden = !x.items.some(c => c.answered);
    groups.replaceChildren(...l.slice(0, more).map(row), l.length > more ? el('button', { class: 'more', onclick: () => { more += 10; show(); lock(); } }, `Show ${Math.min(10, l.length - more)} more`) : '', x.at && !l.length ? el('p', { class: 'dim' }, x.off || (x.items.length ? 'You have answered all of them.' : 'No comments yet.')) : '');
  }
  return { node, async set(s, v) {
    S = s; V = v; const on = v.group === 'posted' && v.tube && v.posted.at <= Date.now(), key = s.keys.YOUTUBE_API_KEY; node.hidden = !on; if (!on) return; look.hidden = !key; lock();
    once(link, V.tube, () => out(studio(V.tube, 'comments'), 'Open the comments in YouTube Studio'));
    once(help, [key, ready()], () => [!key ? el('p', { class: 'panel' }, 'To read the comments here, the studio needs your free YouTube key. ', el('a', { href: '#/setup/extras' }, 'Add it in Setup'), '. Without it you can still paste a comment and get drafts.') : null, !ready() ? el('p', { class: 'panel' }, 'Claude is signed out, so there are no drafts right now. ', el('a', { href: '#/setup/claude' }, 'Sign in again in Setup'), '.') : null]);
    if (!started) { started = true; await read('comments'); if (key && Date.now() - (data?.at || 0) > 6e5) await read('comments/look'); }        // opening the video looks by itself, at most every 10 minutes
  } };
}
