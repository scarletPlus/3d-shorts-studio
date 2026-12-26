# Smoke, dust, steam and vapour that a moving thing leaves behind (or that rises from one place).
#
#   import trail as TR
#   way = lambda t: boat_pos(t) + V([-1.2, 0, 2.4])              # where it comes out, for any time
#   SMOKE = TR.Trail('smoke', way, 0., film.DUR, size=.8, wind=(-1.5, .4, 0))
#   DUST  = TR.Trail('dust', lambda t: car(t), S('02'), E('02'), size=1.2, floor=0.)
#   def apply(f, st): SMOKE.key(film, f); DUST.key(film, f)
#
# One drawing per frame, made when the scene is built (about 0.01 s each); only the one on screen costs render time. For a cloud of fire or a big bang use blast.py.
import bpy, math
import numpy as np
from sea import _points, cloud_mat

KINDS = dict(                                                         # start radius, how it widens, how it climbs (m/s), how restless, thickness, seconds until it is gone, colour, edges (narrow gap = hard billows)
    smoke=dict(r=.30, grow=.52, rise=1.2, wild=.45, dens=.75, life=6., color='#6a645e', lo=.42, hi=.58),
    steam=dict(r=.24, grow=.55, rise=1.6, wild=.40, dens=.75, life=2.6, color='#f5f7f8', lo=.41, hi=.60),
    dust=dict(r=.34, grow=.62, rise=.30, wild=.55, dens=.85, life=4.5, color='#dcc8aa', lo=.38, hi=.62),
    vapour=dict(r=.22, grow=.22, rise=0., wild=.12, dens=.8, life=14., color='#ffffff', lo=.38, hi=.60))

class Trail:
    """What a moving thing leaves behind. kind: smoke, steam, dust, vapour. way(t) -> (x, y, z), the place it comes out of; it comes out from t0 to t1 (seconds) and stays until it has thinned out.
    size: how thick the trail is at the start (1 = about 0.6 m). thick: density. color: '#rrggbb'. wind: (x, y, z) m/s. floor: height of the ground it spreads on instead of sinking in.
    life: seconds until a puff is gone. until: last second the trail is needed (default: until it is gone). k(t) -> 0..1: how much comes out, for a chimney that puffs. fine: 1.5 = finer and slower to draw."""
    def __init__(s, kind, way, t0, t1, size=1., thick=1., color=None, wind=(0., 0., 0.), floor=None, life=None, until=None, k=None, fine=1., seed=1, fps=30, c=None):
        Q = KINDS[kind]; r = np.random.default_rng(seed); c = c or bpy.context.scene.collection; life = life or Q['life']; until = until if until is not None else t1 + life; r0, grow = Q['r'] * size, Q['grow'] * size ** .7
        q = np.linspace(t0, t1, 40); P = np.array([list(way(float(t))) for t in q], float); sp = float(np.linalg.norm(np.diff(P, axis=0), axis=1).max() / max(1e-6, q[1] - q[0])); step = min(1 / 40., max(1 / 600., .45 * r0 / max(.1, sp)))       # close enough together that it never looks like beads
        T = np.arange(t0, t1, step); T = T + r.uniform(-.5, .5, len(T)) * step; P = np.array([list(way(float(t))) for t in T], float); n = len(T); J = r.normal(0, 1, (n, 3)); m = max(3, int(.25 / step)); W = np.stack([np.convolve(r.normal(0, 1, n + 2 * m), np.ones(m) / m ** .5, 'same')[m:-m] for _ in range(3)], 1)      # single puffs and whole stretches wander
        R = r.uniform(.6, 1.3, n) * (np.array([max(0., k(float(t))) for t in T]) ** .5 if k else 1.); wind = np.array(wind, float); voxel = round(max(.02, .20 * r0 + .035 * grow) / fine, 3); s.m = cloud_mat('trail_' + kind, color or Q['color'], thick * Q['dens'] / size, .85 / size ** .8, Q['lo'], Q['hi'], .35)
        s.f0 = int(math.floor(t0 * fps)); s.g = []
        for i in range(int(math.ceil(min(until, t1 + life) * fps)) - s.f0 + 1):
            a = (s.f0 + i) / fps - T; on = (a > .003) & (a < life) & (R > .05)
            if not on.any(): s.g.append(None); continue
            a = a[on][:, None]; g = np.sqrt(a); p = P[on] + wind * a * np.minimum(1., a / .6) + (J[on] * .35 + W[on] * Q['wild']) * grow * g; p[:, 2] += (Q['rise'] * size ** .5 * a[:, 0]) / (1 + .25 * a[:, 0]); rad = (r0 * np.minimum(1., .4 + a[:, 0] * 8) + grow * g[:, 0] * .8) * R[on] * np.minimum(1., (life - a[:, 0]) / (.35 * life))
            if floor is not None: low = floor + .45 * rad; p[:, 2] = np.where(p[:, 2] < low, low + (low - p[:, 2]) * .3, p[:, 2])
            L = []; u = a[:, 0] / life                                 # it thins out with age: three drawings on top of each other, each paler than the one before
            for lo, hi, th in ((0., .16, 1.), (.12, .48, .38), (.42, 1., .13)):
                w = (u >= lo) & (u < hi)
                if w.any(): o = _points('trail_%s_%03d' % (kind, i), p[w], np.maximum(rad[w], .01), s.m, voxel, th); o.hide_viewport = True; c.objects.link(o); L.append(o)
            s.g.append(L)
    def key(s, film, f, on=True):
        """on=False hides all of it (in a shot where the thing is not there)"""
        for i, o in enumerate(s.g):
            if o: film.hide(o, f, not (on and s.f0 + i - .5 <= f < s.f0 + i + .5))
