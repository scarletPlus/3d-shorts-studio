// OPTIONAL: render on a GPU the owner rents (RunPod or any Linux GPU machine with SSH). The owner rents and pays for it, pastes its SSH line and sets a
// spending cap in the app; nothing here can rent, buy or start a machine. Everything finished comes back into frames/ as it is made.
import fs from 'node:fs';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { ROOT, P, vdir, getVideo, readJSON, findBlender, frameStats } from '../../app/lib/core.mjs';
export function parseSSH(s) {
  const t = String(s || '').trim().split(/\s+/); if (t[0] === 'ssh') t.shift(); const o = { port: 22, key: null };
  while (t.length) { const x = t.shift(); if (x === '-p') o.port = +t.shift(); else if (x === '-i') o.key = t.shift().replace(/^~/, process.env.USERPROFILE || process.env.HOME); else if (/^[\w.-]+@[\w.:-]+$/.test(x) && !x.startsWith('-')) o.at = x; else throw new Error('paste the line exactly as RunPod shows it under “SSH over exposed TCP”: ssh root@… -p … -i …'); }
  if (!o.at || !(o.port > 0 && o.port < 65536)) throw new Error('that SSH line has no address'); return o;
}
export async function cloudRender(slug, { ssh, capUsd, rate, workers = 3 }, { save, say, run, must, blenderArgs }) {
  const S = parseSSH(ssh), dir = vdir(slug), sets = getVideo(slug).sets || ['build'], base = ['-p', S.port, ...(S.key ? ['-i', S.key] : []), '-o', 'StrictHostKeyChecking=accept-new', '-o', 'ServerAliveInterval=20', '-o', 'BatchMode=yes', S.at].map(String), t0 = Date.now(), spent = () => (Date.now() - t0) / 36e5 * rate;
  const sh = (cmd, input) => { const r = spawnSync('ssh', [...base, cmd], { encoding: 'utf8', input, windowsHide: true, maxBuffer: 1 << 26 }); if (r.status !== 0) throw new Error('the rented GPU did not answer: ' + (r.stderr || '').slice(-400)); return r.stdout; };
  const pipe = (a, b) => new Promise((res, rej) => { const x = spawn(...a), y = spawn(...b); x.stdout.pipe(y.stdin); let e = ''; x.stderr.on('data', d => e += d); y.stderr.on('data', d => e += d); y.on('error', rej); x.on('error', rej); y.stdin.on('error', () => {}); y.on('close', c => c === 0 ? res() : rej(new Error('copying failed: ' + e.slice(-400)))); });
  save({ step: 'Preparing the shots', pct: 1 }); for (const s of sets) await must(`preparing ${s}`, run(findBlender(), blenderArgs(path.join('blender', `${s}.py`), '--events'), { cwd: dir }));
  const ver = /Blender (\d+\.\d+\.\d+)/.exec(spawnSync(findBlender(), ['--version'], { encoding: 'utf8', windowsHide: true }).stdout)[1], mm = ver.split('.').slice(0, 2).join('.');
  save({ step: `Installing Blender ${ver} on the rented GPU`, pct: 2 });
  sh(`set -e; mkdir -p /workspace/s3d/q; cd /workspace; [ -x bl/blender ] || { apt-get update -qq; apt-get install -y -qq xz-utils curl libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 libsm6 libxext6 >/dev/null; mkdir -p bl; curl -fsSL https://download.blender.org/release/Blender${mm}/blender-${ver}-linux-x64.tar.xz | tar -xJ --strip-components=1 --no-same-owner -C bl; }; bl/blender --version | head -1`);
  save({ step: 'Sending the scene', pct: 3 }); const v = `videos/${slug}`, items = ['engine/kit', 'assets/characters', 'assets/models', 'assets/hdri', 'assets/textures', `${v}/blender`, `${v}/timeline.json`, ...(fs.existsSync(path.join(dir, 'assets')) ? [`${v}/assets`] : [])].filter(f => fs.existsSync(P(f)));
  await pipe(['tar', ['-cf', '-', '--exclude=__pycache__', ...items], { cwd: ROOT, windowsHide: true }], ['ssh', [...base, 'tar --no-same-owner -xf - -C /workspace/s3d'], { windowsHide: true }]);
  const have = new Set(fs.existsSync(path.join(dir, 'frames')) ? fs.readdirSync(path.join(dir, 'frames')) : []), total = frameStats(slug).total, jobs = [];
  for (const s of sets) { const own = readJSON(path.join(dir, `anchors_${s}.json`))?.own || [...Array(total).keys()], need = own.filter(f => !have.has(`f_${String(f).padStart(4, '0')}.jpg`)); for (let i = 0; i < need.length; i += 60) jobs.push(`${s} ${need[i]}-${need[Math.min(i + 59, need.length - 1)]}`); }
  sh(`cd /workspace/s3d && rm -rf q && mkdir q && i=0 && while read -r l; do [ -n "$l" ] && i=$((i+1)) && echo "$l" > q/$(printf %04d $i).todo; done`, jobs.join('\n') + '\n');
  sh(`cat > /workspace/s3d/w.sh`, `#!/bin/bash\ncd /workspace/s3d/${v}\nwhile :; do j=$(ls ../../q/*.todo 2>/dev/null | head -1); [ -z "$j" ] && break; mv "$j" "$j.run$1" 2>/dev/null || continue; [ -s "$j.run$1" ] || continue; read -r s r < "$j.run$1"\n/workspace/bl/blender -b --factory-startup --python-exit-code 1 --python blender/$s.py -- --frames $r --samples 32 > ../../q/log$1 2>&1 && mv "$j.run$1" "$j.done" || mv "$j.run$1" "$j.failed"; done\n`);
  sh(`cd /workspace/s3d && for i in $(seq ${workers}); do nohup bash w.sh $i >/dev/null 2>&1 & sleep 1; done; true`);
  fs.mkdirSync(path.join(dir, 'frames'), { recursive: true }); const s0 = frameStats(slug).done, r0 = Date.now();
  for (;;) {
    await new Promise(r => setTimeout(r, 20000));
    const there = sh(`cd /workspace/s3d/${v}/frames 2>/dev/null && find . -name 'f_*.jpg' -size +1k -mmin +0.2 | sed 's#.*/##'; true`).split('\n').filter(Boolean), want = there.filter(f => !fs.existsSync(path.join(dir, 'frames', f)));
    if (want.length) { fs.writeFileSync(P('data/want.txt'), want.join('\n') + '\n'); sh(`cat > /tmp/want`, want.join('\n') + '\n'); await pipe(['ssh', [...base, `cd /workspace/s3d/${v}/frames && tar -cf - -T /tmp/want`], { windowsHide: true }], ['tar', ['-xf', '-', '-C', path.join(dir, 'frames')], { windowsHide: true }]); }
    const st = frameStats(slug), spf = st.done > s0 ? (Date.now() - r0) / 1000 / (st.done - s0) : null; save({ step: `Rendering on the rented GPU · about $${spent().toFixed(2)} so far`, done: st.done, total: st.total, pct: Math.floor(1000 * st.done / st.total) / 10, secPerFrame: spf && +spf.toFixed(2), etaSec: spf && Math.round(spf * (st.total - st.done)), last: st.last, lastT: st.lastT });
    const left = sh(`ls /workspace/s3d/q | grep -cE 'todo$|run[0-9]+$' || true`).trim(); if (left === '0' && !want.length) break;
    if (spent() >= capUsd) { sh(`pkill -f w.sh; pkill blender; true`); throw new Error(`stopped at the spending cap ($${capUsd}). Finished frames are kept. STOP THE POD in RunPod now.`); }
  }
  const st = frameStats(slug); if (st.done < st.total) throw new Error(`${st.total - st.done} frames did not come back: render those here. STOP THE POD in RunPod now, it is still charging.`);
  return `All ${st.total} frames are home, about $${spent().toFixed(2)}. STOP THE POD in RunPod now, it is still charging.`;
}
