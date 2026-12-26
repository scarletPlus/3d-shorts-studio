# The Blender engine, shared by every video.
# A video's blender/build.py builds its scene, writes one shotNN(t, st) per voice line, and calls film.run().
#
#   import sys; sys.path.insert(0, KIT_BLENDER)
#   import core as K
#   film = K.Film(__file__)                 # reads ../timeline.json; argv flags: --still 0,1.5 --frames 0-99999 --events --samples 32 --res .5
#   S, E, W = film.S, film.E, film.W        # line start / end, word time: W('03', 'layers,')
#   film.CUTS['05'] = [W('05', 'So') - .05] # extra hard cuts inside a line (st['sub'] counts them)
#   def shot01(t, st): st['cam'] = K.camd(pos, tgt, lens=28); K.ev(st, 'whoosh', t0); st['anch']['egg'] = p; return st
#   def apply(f, st): ...                   # key everything that is not the camera (film.B.key / film.kloc / film.hide...)
#   film.run(shots=globals(), apply=apply, curves=lambda sts: {...}, defaults=lambda: {...})
#
# state dict: sid, sub, cam {pos,tgt,up,lens,fstop,focus,roll}, shake (0..1), shutter, evs [{t,type,...}], anch {name: 3D point}, + the video's own keys.
#
# Camera moves (all return a camera for st['cam']):
#   glide(t, [(t0, camd(..)), ...])        eases to a stop at every key: "look here, now look there"
#   fly(t, [(t0, camd(..)), ...])          flows through every key without stopping: one long take
#   orbit(target, distance, az, el)        a place on a sphere round the target
#   ride(cam, place, yaw)                  the camera travels with a moving thing; write its keys as if the thing stood still at (0, 0, 0)
#   lag(way, t, .3)                        a place that comes a little behind way(t): give this to ride() and the thing moves inside the picture
#   hand(cam, t, 1.)                       held by a person: a slow float, never a shake
#   st['shake'] = jolt(t, t0)              a hard knock at t0 that dies away (blast, crash, heavy step)
#   st['cam']['focus'] = V(point)          what is sharp (a 3D point or metres). Without it: the target. fly() moves it softly between keys that have one
import bpy, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Quaternion

FPS = 30
cl = lambda x, a=0., b=1.: max(a, min(b, x))
def seg(t, a, b): return cl((t - a) / (b - a)) if b > a else float(t >= a)
def ss(x): x = cl(x); return x * x * (3 - 2 * x)
def sss(x): x = cl(x); return x * x * x * (x * (x * 6 - 15) + 10)
def lerp(a, b, k): return a + (b - a) * k
def V(a): return np.array(a, float)
def eout(x): x = cl(x); return 1 - (1 - x) ** 3
def ein(x): x = cl(x); return x ** 3
def back(x, s=1.7): x = cl(x); return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2
def nrm(w): return ''.join(ch for ch in w.lower() if ch.isalnum() or ch == "'")

def look_up(pos, tgt, up=(0, 0, 1), roll=0.):
    """Rotation of a camera at pos that looks at tgt. roll tilts the horizon (radians)."""
    f = (Vector(tgt) - Vector(pos)).normalized(); r = f.cross(Vector(up))
    if r.length < 1e-4: r = f.cross(Vector((0, 1, 0)))                # straight up or down
    r.normalize(); u = r.cross(f)
    if roll: q = Quaternion(f, roll); r = q @ r; u = q @ u
    return Matrix((r, u, -f)).transposed().to_quaternion()
def camd(pos, tgt, lens=30, fstop=16, up=(0, 0, 1), focus=None, roll=0.):
    """One camera: where it stands, what it looks at, lens in mm (vertical 36 mm film). focus: None = sharp at tgt, or a 3D point, or metres."""
    return dict(pos=V(pos), tgt=V(tgt), lens=lens, fstop=fstop, up=V(up), focus=focus, roll=float(roll))
def ev(st, typ, t, **kw): st['evs'].append(dict(t=round(float(t), 3), type=typ, **kw))

class Bake:
    """Collects keyframes for any property and writes them in one go (linear, or constant for switches)."""
    def __init__(s): s.d = {}
    def key(s, idb, path, idx, f, v, const=False):
        if not isinstance(idb, bpy.types.ID): path = idb.path_from_id(path); idb = idb.id_data      # a modifier or a node: the curve can only live on its owner
        k = (id(idb), path, idx)
        if k not in s.d: s.d[k] = (idb, path, idx, [], const)
        s.d[k][3].append((f, float(v)))
    def flush(s):
        for idb, path, idx, kv, const in s.d.values():
            ad = idb.animation_data or idb.animation_data_create()
            if ad.action is None: ad.action = bpy.data.actions.new(idb.name + 'Act')
            try: fc = ad.action.fcurve_ensure_for_datablock(idb, path, index=idx if idx is not None else 0)
            except AttributeError: fc = ad.action.fcurves.new(path, index=idx if idx is not None else 0)
            kv.sort(); fc.keyframe_points.add(len(kv))
            fc.keyframe_points.foreach_set('co', [x for p in kv for x in p])
            fc.keyframe_points.foreach_set('interpolation', [0 if const else 1] * len(kv))
            fc.update()

class Film:
    def __init__(s, build_py, fps=FPS):
        s.HERE = os.path.dirname(os.path.abspath(build_py)); s.DIR = os.path.dirname(s.HERE); s.FPS = fps
        s.argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
        tl = json.load(open(os.path.join(s.DIR, 'timeline.json')))
        s.LN = {l['id']: l for l in tl['lines']}; s.ids = [l['id'] for l in tl['lines']]
        s.DUR = tl['dur']; s.NF = int(round(s.DUR * fps)) + 1; s.TLAST = (s.NF - 1) / fps
        s.SHOTS = [(i, 0 if k == 0 else s.S(i), s.S(s.ids[k + 1]) if k + 1 < len(s.ids) else s.DUR + 1) for k, i in enumerate(s.ids)]
        s.CUTS = {}; s.B = Bake(); s.ANCH = {}; s.cam = None; s.extra_cam = []; s.FR = None
    def arg(s, name, default=None): return s.argv[s.argv.index(name) + 1] if name in s.argv else default
    def S(s, i): return s.LN[i]['t0']
    def E(s, i): return s.LN[i]['t1']
    def W(s, i, w, n=0, end=False):
        hits = [x for x in s.LN[i]['words'] if nrm(x[0]) == nrm(w)]
        if not hits: raise KeyError((i, w))
        return hits[n][2 if end else 1]
    def shot_at(s, t):
        for sid, a, b in s.SHOTS:
            if t < b: return sid
        return s.SHOTS[-1][0]
    def cut_index(s, sid, t): return sum(1 for c in s.CUTS.get(sid, []) if t >= c)
    # keyframe helpers
    def hide(s, obs, f, h):
        for o in obs: s.B.key(o, 'hide_render', None, f, bool(h), const=True)
    def kloc(s, o, f, p):
        for i in range(3): s.B.key(o, 'location', i, f, p[i])
    def kquat(s, o, f, q):
        o.rotation_mode = 'QUATERNION'
        for i in range(4): s.B.key(o, 'rotation_quaternion', i, f, q[i])
    def keul(s, o, f, e):
        for i in range(3): s.B.key(o, 'rotation_euler', i, f, e[i])
    def kscale(s, o, f, k):
        k = k if hasattr(k, '__len__') else (k, k, k)
        for i in range(3): s.B.key(o, 'scale', i, f, max(1e-4, k[i]))
    def nval(s, mat, node, f, v): s.B.key(mat.node_tree, 'nodes["%s"].outputs[0].default_value' % node, None, f, v)
    def project(s, p, cs):
        q = cs['q']; d = q.conjugated() @ (Vector(p) - Vector(cs['pos']))
        if d.z > -.001: return None
        k = cs['lens'] / 18.
        return [540 + d.x / -d.z * k * 960, 960 - d.y / -d.z * k * 960]
    def make_camera(s, sc):
        cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
        cam.rotation_mode = 'QUATERNION'; cam.data.sensor_fit = 'VERTICAL'; cam.data.sensor_height = 36
        cam.data.clip_start = .01; cam.data.clip_end = 5000; cam.data.dof.use_dof = True
        s.cam = cam; s.sc = sc; return cam
    def key_camera(s, f, st):
        cs = st['cam']; pos = cs['pos'].copy(); tgt = cs['tgt'].copy()
        if st.get('shake'):
            tt = f / s.FPS; a = st['shake']
            off = V([math.sin(tt * 37) + .6 * math.sin(tt * 53), math.sin(tt * 41 + 1) + .5 * math.sin(tt * 61), math.sin(tt * 47 + 2)]) * .03 * a * np.linalg.norm(pos - tgt) / 10
            pos = pos + off; tgt = tgt + off * .6
        if st.get('drift'):                                         # slow hand-held float (single-take shots)
            tt = f / s.FPS; a = st['drift']
            off = V([math.sin(tt * .9) + .5 * math.sin(tt * 1.7 + 2), math.sin(tt * .7 + 1), .6 * math.sin(tt * 1.1 + 4)]) * .012 * a * np.linalg.norm(pos - tgt)
            pos = pos + off
        q = look_up(pos, tgt, cs.get('up', (0, 0, 1)), cs.get('roll', 0.)); cs['q'] = q; cs['pos'] = pos; fo = cs.get('focus')
        if fo is None: fo = float(np.linalg.norm(tgt - pos))
        elif hasattr(fo, '__len__'): fo = max(.02, float(np.dot(V(fo) - pos, V(q @ Vector((0, 0, -1))))))     # a point: its depth along the view
        s.kloc(s.cam, f, pos); s.kquat(s.cam, f, q)
        s.B.key(s.cam.data, 'lens', None, f, cs['lens']); s.B.key(s.cam.data, 'dof.focus_distance', None, f, float(fo))
        s.B.key(s.cam.data, 'dof.aperture_fstop', None, f, cs.get('fstop', 16)); s.B.key(s.sc, 'render.motion_blur_shutter', None, f, st.get('shutter', .5))

    # ---- the run ----
    def state(s, t, sid=None):
        sid = sid or s.shot_at(t); st = s.defaults(); st.update(sid=sid, sub=s.cut_index(sid, t))
        st.setdefault('evs', []); st.setdefault('anch', {}); st.setdefault('shake', 0.); st.setdefault('shutter', .5)
        fn = s.shots.get('shot' + sid) or s.shots.get('shot_default')
        return fn(t, st)
    def _apply(s, f, st):
        s.key_camera(f, st); s.apply(f, st)
        st['_anch'] = {n: s.project(p, st['cam']) for n, p in st['anch'].items()}
    def own(s, f): return s.FR is None or f in s.FR
    def bake(s):
        frames = list(range(s.NF)) if s.FR is None else sorted(s.FR)
        sts = {f: s.state(f / s.FPS) for f in frames}
        for f in frames:
            st = sts[f]
            s._apply(f, st)
            for n, xy in st['_anch'].items():
                if xy is not None: s.ANCH.setdefault(n, {})[f] = [round(xy[0], 1), round(xy[1], 1)]
            # span edges (another set renders the next/previous frame): key half a frame outside so motion blur never reaches across
            if s.FR is not None and f + 1 < s.NF and not s.own(f + 1): s._apply(f + .45, s.state(f / s.FPS, st['sid'])); continue
            if s.FR is not None and f > 0 and not s.own(f - 1): s._apply(f - .45, s.state(f / s.FPS, st['sid']))
            if f + 1 < s.NF:                                        # a cut between f and f+1: key both sides half a frame apart
                t1 = (f + 1) / s.FPS; s2 = s.shot_at(t1); sub2 = s.cut_index(s2, t1)
                if (s2, sub2) != (st['sid'], st['sub']):
                    tc = s.S(s2) if s2 != st['sid'] else s.CUTS[s2][sub2 - 1]
                    s._apply(f + .45, s.state(min((f + .45) / s.FPS, tc - 1e-3), st['sid']))
                    s._apply(f + .55, s.state(max((f + .55) / s.FPS, tc + 1e-3), s2))
        s.B.flush(); return [sts[f] for f in frames]
    def sound_events(s, sts):
        seen = set(); out = []; SB = {sid: (a, b) for sid, a, b in s.SHOTS}
        for st in sts:
            a, b = SB[st['sid']]
            for e in st['evs']:
                k = (e['type'], e['t'])
                if a - .05 <= e['t'] < b and k not in seen: seen.add(k); out.append(e)
        out.sort(key=lambda e: e['t'])
        cv = dict(s.curves(sts)) if s.curves else {}; own = sorted(s.FR) if s.FR is not None else None
        if own is not None: cv = {k: {str(f): x for f, x in zip(own, v)} if isinstance(v, (list, tuple)) and len(v) == len(own) and not hasattr(v[0], '__len__') else v for k, v in cv.items()}      # one set of several: say which frame each value belongs to
        cv.setdefault('cuts', sorted(float(c) for L in s.CUTS.values() for c in L))                       # the mix ends a sound where the picture cuts
        return dict(ev=out, curves=dict(fps=s.FPS, **cv))
    def run(s, shots, apply, defaults=dict, curves=None, render_setup=None, spans=None, tag=None):
        """spans=[(t0, t1), ...]: this script owns only those times (a video split into sets, one Blender scene each); it bakes,
        renders and writes anchors/events only for them, to anchors_<tag>.json / bl_events_<tag>.json (merge: node studio.mjs merge <slug>)."""
        s.shots = shots; s.apply = apply; s.defaults = defaults; s.curves = curves
        s.FR = None if spans is None else {f for f in range(s.NF) if any(a <= f / s.FPS < b for a, b in spans)}
        sfx = '_' + tag if tag else ''
        t0 = time.time(); sts = s.bake(); print('baked %d frames in %.1fs' % (s.NF if s.FR is None else len(s.FR), time.time() - t0))
        json.dump(dict(fps=s.FPS, n=s.NF, a=s.ANCH, shots=s.SHOTS, own=None if s.FR is None else sorted(s.FR)), open(os.path.join(s.DIR, 'anchors%s.json' % sfx), 'w'))
        if '--events' in s.argv: json.dump(s.sound_events(sts), open(os.path.join(s.DIR, 'bl_events%s.json' % sfx), 'w'))
        if render_setup: render_setup(int(s.arg('--samples', 32)), float(s.arg('--res', 1)))
        sc = s.sc; sc.frame_start = 0; sc.frame_end = s.NF - 1
        if '--still' in s.argv:
            os.makedirs(os.path.join(s.DIR, 'stills'), exist_ok=True)
            for ts in s.arg('--still').split(','):
                f = int(round(float(ts) * s.FPS))
                if not s.own(f): print('still', ts, 'not in this set'); continue
                sc.frame_set(f)
                sc.render.filepath = os.path.join(s.DIR, 'stills', 'bl_%05.2f.jpg' % float(ts))
                t1 = time.time(); bpy.ops.render.render(write_still=True); print('still', ts, 'frame', f, '%.1fs' % (time.time() - t1))
        if '--frames' in s.argv:
            a_, b_ = (int(x) for x in s.arg('--frames').split('-'))
            os.makedirs(os.path.join(s.DIR, 'frames'), exist_ok=True)
            sc.render.filepath = os.path.join(s.DIR, 'frames', 'f_####')
            sc.render.use_overwrite = False; sc.render.use_placeholder = True
            want = [f for f in range(a_, min(b_, s.NF - 1) + 1) if s.own(f)]; runs = []
            for f in want:
                if runs and f == runs[-1][1] + 1: runs[-1][1] = f
                else: runs.append([f, f])
            for ra, rb in runs:
                sc.frame_start, sc.frame_end = ra, rb
                t1 = time.time(); bpy.ops.render.render(animation=True); print('rendered %d-%d in %.0fs' % (ra, rb, time.time() - t1))
        return sts

# ---- camera moves for shot functions ----
def _fpoint(c):
    """the point a camera is sharp at"""
    fo = c.get('focus'); d = c['tgt'] - c['pos']
    return c['tgt'] if fo is None else V(fo) if hasattr(fo, '__len__') else c['pos'] + d / max(1e-9, np.linalg.norm(d)) * fo
def _same(*cams):
    """if one key says what is sharp, every key gets a point, so the focus can travel from one to the next"""
    if all(c.get('focus') is None for c in cams): return cams
    return tuple(dict(c, focus=_fpoint(c)) for c in cams)

def fly(t, keys, start=.3, end=1.):
    """One long take: the camera passes through every key without stopping and never swings past one (Catmull-Rom).
    keys = [(t, camd(...)), ...], at least two. start / end: how fast it already moves at the first and last key (0 = from rest, to rest; 1 = cut in while it moves)."""
    T = [k[0] for k in keys]; C = _same(*[k[1] for k in keys]); n = len(T); t = min(max(t, T[0]), T[-1])
    i = min(max(j for j in range(n) if T[j] <= t), n - 2); h = T[i + 1] - T[i]; u = (t - T[i]) / h
    def curve(X):
        def m(j):                                                     # speed at key j
            if j == 0: return (X[1] - X[0]) / (T[1] - T[0]) * start
            if j == n - 1: return (X[-1] - X[-2]) / (T[-1] - T[-2]) * end
            a = (X[j] - X[j - 1]) / (T[j] - T[j - 1]); b = (X[j + 1] - X[j]) / (T[j + 1] - T[j])
            return np.where(a * b > 0, 2 * a * b / np.where(np.abs(a + b) < 1e-9, 1., a + b), 0.)
        return (2 * u ** 3 - 3 * u * u + 1) * X[i] + (u ** 3 - 2 * u * u + u) * h * m(i) + (3 * u * u - 2 * u ** 3) * X[i + 1] + (u ** 3 - u * u) * h * m(i + 1)
    out = {k: curve([V(c[k]) for c in C]) for k in ('pos', 'tgt', 'up')}
    out['lens'] = math.exp(curve([V(math.log(c['lens'])) for c in C])); out['fstop'] = math.exp(curve([V(math.log(c['fstop'])) for c in C]))
    out['roll'] = float(curve([V(c.get('roll', 0.)) for c in C])); out['focus'] = None if C[0].get('focus') is None else curve([V(c['focus']) for c in C])
    return out

def lag(way, t, behind=.3, n=7):
    """Where a moving thing was on average during the last `behind` seconds: a cameraman who reacts a moment late. way(t) -> (x, y, z)."""
    return sum(V(way(t - behind * i / (n - 1))) for i in range(n)) / n

def ride(cam, place, yaw=0.):
    """The camera travels with a moving thing: cam is written as if the thing stood at (0, 0, 0) unturned; place and yaw (radians) say where it is now.
    st['cam'] = ride(fly(t, KEYS), lag(boat, t), boat_yaw(t))"""
    c, n = math.cos(yaw), math.sin(yaw); R = V([[c, -n, 0], [n, c, 0], [0, 0, 1]]); out = dict(cam); place = V(place)
    for k in ('pos', 'tgt', 'focus'):
        if hasattr(cam.get(k), '__len__'): out[k] = R @ V(cam[k]) + place
    out['up'] = R @ V(cam.get('up', (0, 0, 1))); return out

def hand(cam, t, a=1., seed=0.):
    """A camera held by a person: a slow float of a few centimetres and a fraction of a degree. a = how much (0.5 calm, 2 nervous)."""
    w = lambda *q: sum(math.sin(t * f + p + seed) * k for f, p, k in q); d = float(np.linalg.norm(cam['tgt'] - cam['pos'])); out = dict(cam)
    out['pos'] = cam['pos'] + V([w((.9, 0, 1), (1.7, 2, .5), (3.1, 1, .16)), w((.7, 1, 1), (1.3, 0, .4)), w((1.1, 4, .6), (2.3, 1, .25))]) * .008 * a * min(d, 6.)
    out['tgt'] = cam['tgt'] + V([w((.8, 3, 1), (2.1, 1, .35)), w((.6, 5, 1), (1.9, 2, .35)), w((1., 2, .8), (2.6, 4, .3))]) * .0035 * a * d * min(1., 35. / cam['lens'])
    out['roll'] = cam.get('roll', 0.) + .004 * a * w((.7, 1, 1), (1.6, 3, .4)); return out

def jolt(t, t0, k=1., fall=.35):
    """A hard knock at t0 for st['shake']: full strength at once, gone after about three times `fall` seconds."""
    return k * math.exp(-(t - t0) / fall) if t >= t0 else 0.

def glide(t, keys):
    """One continuous camera (the single-take look): keys = [(t, camd(...)), ...]; eased between keys, never cuts."""
    if t <= keys[0][0]: return dict(keys[0][1])
    for (ta, A), (tb, Bk) in zip(keys, keys[1:]):
        if t < tb:
            k = sss(seg(t, ta, tb)); A, Bk = _same(A, Bk); out = {n: None if A[n] is None else lerp(A[n], Bk[n], k) for n in A}
            out['lens'] = math.exp(lerp(math.log(A['lens']), math.log(Bk['lens']), k))
            return out
    return dict(keys[-1][1])

def orbit(tgt, dist, az, el, lens=30, fstop=16):
    """Camera on a sphere around tgt: az 0 = looking along +Y (from -Y, the characters' front), el up from the horizon (radians)."""
    tgt = V(tgt); p = tgt + dist * V([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    return camd(p, tgt, lens, fstop)
