// Download CC0 assets into assets/ and log each one in assets/LICENSES-added.md.
//   node studio.mjs assets hdri <polyhaven_id> [2k]                 -> assets/hdri/<id>_2k.hdr
//   node studio.mjs assets ph-tex <polyhaven_id> [1k] [name]        -> assets/textures/<name>/{color,rough,normal}.jpg
//   node studio.mjs assets acg <ambientcg_id> [1K] [name]           -> same layout, from ambientCG
//   node studio.mjs assets ph-model <polyhaven_id> [2k]                 -> a photoscanned model: trees, grass, rocks, props (https://polyhaven.com/models)
//   node studio.mjs assets zip <url> <dest-folder> "<source, licence>"   -> unzipped into assets/<dest-folder>
//   node studio.mjs assets polypizza <list.tsv> <dest-folder>       -> each CC0 row (name, uuid, id, licence) as assets/<dest>/<Name>-<id>.glb
//   node studio.mjs assets freesound "<query>" [n] [folder]         -> CC0 sounds only, HQ previews, into assets/sfx/<folder>/ (needs a free Freesound key)
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const plain = e => { console.error(e.message === 'fetch failed' ? 'the site could not be reached: check the internet connection' : e instanceof TypeError ? `"${a[0] ?? ''}" was not found there in this size or as this kind of thing (names: polyhaven.com, ambientcg.com)` : e.message); process.exit(1); }; process.on('uncaughtException', plain);
const A = p => { const f = path.join(ROOT, 'assets', p); if (path.relative(path.join(ROOT, 'assets'), f).startsWith('..')) throw new Error('downloads go into assets/ only'); return f; };
const PY = [path.join(ROOT, '.venv/Scripts/python.exe'), path.join(ROOT, '.venv/bin/python')].find(p => fs.existsSync(p));
const UA = { 'User-Agent': 'shorts3d-studio-assets/1.0' };
const log = (what, src, url, lic = 'CC0 1.0') => fs.appendFileSync(A('LICENSES-added.md'), `| ${what} | ${src} | ${url} | ${lic} | ${new Date().toISOString().slice(0, 10)} |\n`);
if (!fs.existsSync(A('LICENSES-added.md'))) { fs.mkdirSync(A(''), { recursive: true }); fs.writeFileSync(A('LICENSES-added.md'), '# Downloaded assets: where each one came from\n\n| asset | source | url | licence | fetched |\n|---|---|---|---|---|\n'); }

async function get(url, out) {
  const r = await fetch(url, { headers: UA, redirect: 'follow' }); if (!r.ok) throw new Error(r.status === 404 ? `there is nothing at ${url}` : `the site answered ${r.status}: ${url}`);
  const buf = Buffer.from(await r.arrayBuffer()); if (out) { fs.mkdirSync(path.dirname(out), { recursive: true }); fs.writeFileSync(out, buf); } return buf;
}
const json = async url => JSON.parse((await get(url)).toString());
const unzip = (zip, dest) => { const r = spawnSync(PY, ['-I', '-c', 'import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])', zip, dest], { stdio: 'inherit' }); if (r.status) throw new Error('unzip failed ' + zip); };
const env = () => process.env;   // studio.mjs loads .env

const [what, ...a] = process.argv.slice(2), cmd = a[0] && what;   // without a name: only the list of commands
if (cmd === 'hdri') {
  const [id, res = '2k'] = a, f = await json(`https://api.polyhaven.com/files/${id}`), u = f.hdri[res].hdr.url, out = A(`hdri/${id}_${res}.hdr`);
  await get(u, out); log(`hdri/${id}_${res}.hdr`, 'Poly Haven', `https://polyhaven.com/a/${id}`); console.log(out, (fs.statSync(out).size / 1e6).toFixed(1), 'MB');
} else if (cmd === 'ph-tex') {
  const [id, res = '1k', name = id] = a, f = await json(`https://api.polyhaven.com/files/${id}`), dir = A(`textures/${name}`);
  const pick = (...keys) => { for (const k of keys) if (f[k]?.[res]?.jpg) return f[k][res].jpg.url; };
  for (const [k, u] of [['color', pick('Diffuse', 'diff')], ['rough', pick('Rough', 'rough')], ['normal', pick('nor_gl', 'Normal')]]) if (u) await get(u, path.join(dir, `${k}.jpg`));
  log(`textures/${name}`, 'Poly Haven', `https://polyhaven.com/a/${id}`); console.log(dir, fs.readdirSync(dir));
} else if (cmd === 'ph-model') {
  // node studio.mjs assets ph-model <polyhaven_id> [2k]  -> assets/models/polyhaven/<id>/<id>.gltf (+ bin + textures)
  const [id, res = '2k'] = a, f = await json(`https://api.polyhaven.com/files/${id}`), g = f.gltf[res].gltf, dir = A(`models/polyhaven/${id}`);
  await get(g.url, path.join(dir, `${id}.gltf`));
  for (const [rel, v] of Object.entries(g.include || {})) await get(v.url, path.join(dir, rel));
  log(`models/polyhaven/${id}`, 'Poly Haven', `https://polyhaven.com/a/${id}`); console.log(dir, fs.readdirSync(dir));
} else if (cmd === 'acg') {
  const [id, res = '1K', name = id.toLowerCase()] = a, tmp = A(`_tmp/${id}`), zip = tmp + '.zip', dir = A(`textures/${name}`);
  await get(`https://ambientcg.com/get?file=${id}_${res}-JPG.zip`, zip); unzip(zip, tmp); fs.mkdirSync(dir, { recursive: true });
  for (const f of fs.readdirSync(tmp)) { const m = f.match(/_(Color|Roughness|NormalGL)\.jpg$/); if (m) fs.copyFileSync(path.join(tmp, f), path.join(dir, { Color: 'color', Roughness: 'rough', NormalGL: 'normal' }[m[1]] + '.jpg')); }
  fs.rmSync(A('_tmp'), { recursive: true, force: true }); log(`textures/${name}`, 'ambientCG', `https://ambientcg.com/view?id=${id}`); console.log(dir, fs.readdirSync(dir));
} else if (cmd === 'zip') {
  const [url, dest = '', lic = 'CC0 1.0'] = a, to = A(dest), tmp = A(`_tmp/${path.basename(dest)}.zip`);
  await get(url, tmp); unzip(tmp, to); fs.rmSync(A('_tmp'), { recursive: true, force: true }); log(dest, lic.split(',')[0], url, lic.split(',').slice(1).join(',').trim() || 'CC0 1.0');
  console.log(to);
} else if (cmd === 'polypizza') {
  const [list, dest] = a; let n = 0, skip = 0;
  for (const row of fs.readFileSync(list, 'utf8').split(/\r?\n/).filter(Boolean)) {
    const [name, uuid, id, lic] = row.split('\t');
    if (!/^CC0/.test(lic || '')) { skip++; continue; }
    const out = A(`${dest}/${name.replace(/[^\w]+/g, '-')}-${id}.glb`); if (fs.existsSync(out)) continue;
    await get(`https://static.poly.pizza/${uuid}.glb`, out); log(path.relative(A(''), out).replaceAll('\\', '/'), 'Quaternius via Poly Pizza', `https://poly.pizza/m/${id}`); n++;
  }
  console.log(dest, n, 'downloaded,', skip, 'skipped (not CC0)');
} else if (cmd === 'freesound') {
  const key = env().FREESOUND_API_KEY; if (!key) { console.error('FREESOUND_API_KEY is not set in the project .env (free key: https://freesound.org/apiv2/apply, then the app: Setup, step 5)'); process.exit(2); }
  const [q, n = '5', folder = 'freesound'] = a;
  const u = `https://freesound.org/apiv2/search/text/?query=${encodeURIComponent(q)}&filter=${encodeURIComponent('license:"Creative Commons 0"')}&fields=id,name,username,previews,duration,license&page_size=${n}&sort=score`;
  const r = await fetch(u, { headers: { Authorization: `Token ${key}` } }); if (!r.ok) throw new Error(`freesound ${r.status}`);
  for (const s of (await r.json()).results) {
    const out = A(`sfx/${folder}/${s.id}-${s.name.replace(/[^\w.-]+/g, '_').slice(0, 40)}.mp3`);
    await get(s.previews['preview-hq-mp3'], out); log(path.relative(A(''), out), `Freesound (${s.username})`, `https://freesound.org/s/${s.id}/`); console.log(out, s.duration.toFixed(1) + 's');
  }
} else { console.log(fs.readFileSync(new URL(import.meta.url)).toString().split('\n')  .slice(0, 9).join('\n')); }
