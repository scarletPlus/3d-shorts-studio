// channel/LESSONS.md: the numbers of every posted video after 24 h, 48 h and 7 days, and what we learned. Private, git-ignored, plain text a person can edit too.
import fs from 'node:fs';
import path from 'node:path';
import { P, getVideo, vdir, readJSON, writeText } from '../../app/lib/core.mjs';
export const FILE = P('channel/LESSONS.md'), AFTER = { '24h': '24 h', '48h': '48 h', '7d': '7 days' }, HOURS = { '24h': 24, '48h': 48, '7d': 168 };
const TEMPLATE = `# What our videos taught us

Private: this file stays on this computer. The app writes the numbers, you and Claude write the lessons.
One video proves little. Make something a rule only when two or three videos show the same.

<!-- One block per video, the newest first. It looks like this:

## Title of the video
\`folder-name\` · posted 2026-01-31

| After | Views | Stayed to watch | Average watched | Likes | Comments |
|---|---|---|---|---|---|
| 24 h | 1,200 | 71% | 0:41 (82%) | 85 | 12 |

- What we learned, in one sentence.
-->
`;
const HEAD = '| After | Views | Stayed to watch | Average watched | Likes | Comments |\n|---|---|---|---|---|---|', COLS = ['views', 'stayed', 'watched', 'likes', 'comments'], day = t => new Date(t).toLocaleDateString('sv'), clean = (s, n) => String(s ?? '').replace(/<!--|-->/g, '').replace(/\s+/g, ' ').trim().slice(0, n);
export function ensureLessons() { if (!fs.existsSync(FILE)) { fs.mkdirSync(path.dirname(FILE), { recursive: true }); fs.writeFileSync(FILE, TEMPLATE); } return FILE; }
const load = () => { const s = fs.readFileSync(ensureLessons(), 'utf8').replace(/\r\n/g, '\n'), hide = s.replace(/<!--[\s\S]*?-->/g, m => ' '.repeat(m.length)), at = [...hide.matchAll(/^## /gm)].map(m => m.index); return { top: s.slice(0, at[0] ?? s.length), blocks: at.map((a, i) => s.slice(a, at[i + 1] ?? s.length)) }; };
const store = ({ top, blocks }) => writeText(FILE, [top.trimEnd(), ...blocks.map(b => b.trim())].join('\n\n') + '\n');
const slugOf = b => /^`([a-z0-9-]+)`/m.exec(b)?.[1], row = (b, k) => new RegExp(`^\\| *${AFTER[k]} *\\|(.*)\\| *$`, 'm').exec(b)?.[1].split('|').map(x => x.trim());
function block(all, slug, title, posted) {          // the video's own part of the file; made if it is not there yet
  let i = all.blocks.findIndex(b => slugOf(b) === slug); if (i >= 0) return i;
  const v = getVideo(slug); all.blocks.unshift(`## ${clean(title || v.title, 100).replace(/^#+ */, '')}\n\`${slug}\` · ${posted || v.posted?.at ? `posted ${posted || day(v.posted.at)}` : 'not posted yet'}\n`); return 0;
}
export function readLessons() {
  return load().blocks.map(b => ({ slug: slugOf(b) || null, title: b.slice(3).split('\n')[0].trim(), posted: /posted (\d{4}-\d\d-\d\d)/.exec(b)?.[1] || null, learned: [...b.matchAll(/^- +(.+)$/gm)].map(m => m[1].trim()),
    checks: Object.fromEntries(Object.keys(AFTER).flatMap(k => { const m = row(b, k); if (!m) return []; return [[k, Object.fromEntries(COLS.map((c, i) => [c, !m[i] ? null : /stayed|watched/.test(c) ? m[i] : +m[i].replace(/\D/g, '')]))]]; })) }));
}
const num = s => +String(s).replace(',', '.');
function pct(s, max, name) { const m = /^(\d{1,3}(?:[.,]\d+)?) *%?$/.exec(s); if (!m || num(m[1]) > max) throw new Error(`${name}: type a percentage, like 71%`); return `${num(m[1])}%`; }
function count(s, name) { const m = /^([\d.,\s]+)([km])?$/i.exec(s), n = !m ? NaN : m[2] ? num(m[1].trim()) * (/k/i.test(m[2]) ? 1e3 : 1e6) : +m[1].replace(/[^\d]/g, ''); if (!Number.isFinite(n)) throw new Error(`${name}: type a number, like 1200`); return Math.round(n).toLocaleString('en-US'); }
function watched(s, slug) {                         // YouTube shows it as a time and as a percentage: both are fine
  const m = /^(?:(\d+):(\d\d)|(\d+(?:[.,]\d+)?) *s(?:ec(?:onds)?)?)$/i.exec(s); if (!m) return pct(s, 400, 'Average watched'); const sec = m[1] ? +m[1] * 60 + +m[2] : num(m[3]), D = readJSON(path.join(vdir(slug), 'timeline.json'))?.dur;
  return `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, '0')}${D ? ` (${Math.round(100 * sec / D)}%)` : ''}`;
}
export function saveNumbers(slug, title, o) {
  if (!AFTER[o.after]) throw new Error('After how long? 24h, 48h or 7d'); const has = k => o[k] != null && String(o[k]).trim() !== '', s = k => String(o[k]).trim(); if (!COLS.some(has)) throw new Error('Type at least one number'); if (o.posted && !/^\d{4}-\d\d-\d\d$/.test(o.posted)) throw new Error('The date looks like 2026-01-31');
  const got = [has('views') && count(s('views'), 'Views'), has('stayed') && pct(s('stayed'), 100, 'Stayed to watch'), has('watched') && watched(s('watched'), slug), has('likes') && count(s('likes'), 'Likes'), has('comments') && count(s('comments'), 'Comments')], at = getVideo(slug).posted?.at, all = load(), i = block(all, slug, title); let b = all.blocks[i];
  const old = row(b, o.after) || [], full = r => COLS.map((_, j) => r[j] || '').join(' | '), line = `| ${AFTER[o.after]} | ${full(got.map((x, j) => x || old[j]))} |`;
  if (o.posted || at || /not posted yet/.test(b)) b = b.replace(/not posted yet|posted \d{4}-\d\d-\d\d/, `posted ${o.posted || day(at || Date.now() - HOURS[o.after] * 36e5)}`);   // the day it went up: from the app, or counted back from now
  const rows = Object.keys(AFTER).map(k => k === o.after ? line : row(b, k) && `| ${AFTER[k]} | ${full(row(b, k))} |`).filter(Boolean).join('\n'), table = /^\| *After *\|.*(?:\n\|.*)*/m;
  all.blocks[i] = table.test(b) ? b.replace(table, () => `${HEAD}\n${rows}`) : b.replace(/^(## .*\n.*)\n*/, (_, h) => `${h}\n\n${HEAD}\n${rows}\n\n`); store(all); return line;
}
export function addLesson(slug, title, text) {
  const t = clean(text, 900).replace(/^- */, ''); if (t.length < 8) throw new Error('Say what we learned, in one sentence'); const all = load(), i = block(all, slug, title); all.blocks[i] = `${all.blocks[i].trimEnd()}\n${/^- /m.test(all.blocks[i]) ? '' : '\n'}- ${t}`; store(all); return t;
}
