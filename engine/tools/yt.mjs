// YouTube: read a channel's public page (no key), and count what already exists on a story (needs a free YouTube Data API key).
import { envFile } from '../../app/lib/core.mjs';
const dec = s => s.replace(/&#39;|&apos;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const get = async u => { const r = await fetch(u, { headers: { 'Accept-Language': 'en', Cookie: 'SOCS=CAI' }, signal: AbortSignal.timeout(15000) }); if (!r.ok) throw new Error(r.status === 404 ? 'YouTube has no channel at that link' : `YouTube answered ${r.status}`); return r.text(); };
export function channelURL(s) {
  s = String(s || '').trim(); if (/^UC[\w-]{22}$/.test(s)) return `https://www.youtube.com/channel/${s}`; if (/^@[\p{L}\p{N}._-]{2,60}$/u.test(s)) return `https://www.youtube.com/${encodeURI(s)}`;
  let u; try { u = new URL(/^https?:/i.test(s) ? s : 'https://' + s); } catch { throw new Error('paste the link of the channel, like youtube.com/@name'); } if (!/^(www\.|m\.|studio\.)?youtube\.com$/i.test(u.hostname)) throw new Error('that is not a YouTube link');
  const m = /^\/(@[^/]+|channel\/UC[\w-]{22}|c\/[^/]+|user\/[^/]+)/.exec(u.pathname); if (!m) throw new Error('use the channel link, like youtube.com/@name'); return 'https://www.youtube.com/' + m[1];
}
export async function channel(link) {
  const url = channelURL(link), h = await get(url), og = k => dec(new RegExp(`<meta property="og:${k}" content="([^"]*)`).exec(h)?.[1] || '');
  const id = /"externalId":"(UC[\w-]{22})"/.exec(h)?.[1] || /channel_id=(UC[\w-]{22})/.exec(h)?.[1]; if (!id) throw new Error('could not read that channel page');
  const handle = /"vanityChannelUrl":"[^"]*\/(@[^"]+)"/.exec(h)?.[1], subs = handle ? new RegExp(handle.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '[^\\w@]{1,12}([\\d.,]+[KMB]? subscribers?)', 'i').exec(h)?.[1] || null : null; let videos = [];
  try { const x = await get(`https://www.youtube.com/feeds/videos.xml?channel_id=${id}`); videos = x.split('<entry>').slice(1).map(e => ({ id: /<yt:videoId>([^<]+)/.exec(e)?.[1], title: dec(/<title>([^<]*)/.exec(e)?.[1] || ''), views: +(/views="(\d+)"/.exec(e)?.[1] || 0), date: /<published>([^<]{10})/.exec(e)?.[1] })); } catch {}   // a new channel has no feed yet
  return { id, name: og('title'), handle: handle ? decodeURIComponent(handle) : null, url, image: og('image'), about: og('description').slice(0, 600), subs, videos };
}
const api = async (path, q) => { const key = envFile().YOUTUBE_API_KEY; if (!key) throw Object.assign(new Error('NO_KEY'), { noKey: true }); const r = await fetch(`https://www.googleapis.com/youtube/v3/${path}?${new URLSearchParams({ ...q, key })}`); const j = await r.json(); if (!r.ok) throw new Error('YouTube API: ' + (j.error?.message || r.status).replace(key, '…')); return j; };
const dur = s => { const m = /PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?/.exec(s) || []; return (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0); };
const details = async ids => ids.length ? (await api('videos', { part: 'snippet,statistics,contentDetails', id: ids.join(',') })).items.map(v => ({ views: +v.statistics.viewCount || 0, comments: +v.statistics.commentCount || 0, sec: dur(v.contentDetails.duration), date: v.snippet.publishedAt.slice(0, 10), title: v.snippet.title, link: `https://youtube.com/shorts/${v.id}` })) : [];
export async function competition(q) {     // about 200 of the 10,000 free daily units
  const base = { part: 'id', q, type: 'video', videoDuration: 'short' }, ids = r => (r.items || []).map(i => i.id.videoId), shorts = v => v.filter(x => x.sec <= 180).sort((a, b) => b.views - a.views);
  const top = shorts(await details(ids(await api('search', { ...base, order: 'viewCount', maxResults: 25 })))), month = shorts(await details(ids(await api('search', { ...base, order: 'date', maxResults: 50, publishedAfter: new Date(Date.now() - 30 * 864e5).toISOString() }))));
  return { q, top: top.slice(0, 6), newIn30Days: month.length + (month.length >= 48 ? '+' : ''), bestNew: month.slice(0, 2) };
}
