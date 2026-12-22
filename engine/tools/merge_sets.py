"""Merge the per-set outputs of a video split into Blender sets (core.Film.run(spans=..., tag=...)):
    anchors_<tag>.json -> anchors.json,  bl_events_<tag>.json -> bl_events.json.   node studio.mjs merge <slug>
Reports frames no set owns, and frames two sets both claim."""
import sys, os, json, glob
D = os.path.abspath(sys.argv[1])
A = sorted(glob.glob(os.path.join(D, 'anchors_*.json')))
if not A: sys.exit('no anchors_<tag>.json in ' + D)
out = None; owner = {}
for p in A:
    tag = os.path.basename(p)[8:-5]; j = json.load(open(p))
    if out is None: out = dict(fps=j['fps'], n=j['n'], a={}, shots=j['shots'])
    for f in j.get('own') or range(j['n']):
        if f in owner: print('frame %d claimed by %s and %s' % (f, owner[f], tag))
        owner[f] = tag
    for name, d in j['a'].items(): out['a'].setdefault(name, {}).update(d)
missing = [f for f in range(out['n']) if f not in owner]
if missing:
    runs = []
    for f in missing:
        if runs and f == runs[-1][1] + 1: runs[-1][1] = f
        else: runs.append([f, f])
    print('frames no set owns yet:', ', '.join('%d-%d' % tuple(r) for r in runs))
json.dump(out, open(os.path.join(D, 'anchors.json'), 'w'))
ev, curves = [], {}
for p in sorted(glob.glob(os.path.join(D, 'bl_events_*.json'))):
    j = json.load(open(p)); ev += j.get('ev', [])
    for k, v in (j.get('curves') or {}).items():
        if isinstance(v, list): curves.setdefault(k, []).extend(v)
        elif isinstance(v, dict): curves.setdefault(k, {}).update(v)
        else: curves[k] = v
for k, v in curves.items():
    if isinstance(v, list): v.sort(key=lambda x: x[0] if isinstance(x, (list, tuple)) else x)
ev.sort(key=lambda e: e['t'])
json.dump(dict(ev=ev, curves=curves), open(os.path.join(D, 'bl_events.json'), 'w'))
print('sets:', ', '.join(os.path.basename(p)[8:-5] for p in A), '| frames %d, owned %d | events %d' % (out['n'], len(owner), len(ev)))
