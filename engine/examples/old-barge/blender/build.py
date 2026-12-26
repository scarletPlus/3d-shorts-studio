# Worked example: an old barge, 7 seconds. Not for publishing: it shows open water with a boat that floats and leaves a wake, smoke that
# follows it, a camera that travels with it, and one explosion with flying pieces, splashes and a shaking camera.
#   node studio.mjs new demo2 "Old barge" --from old-barge
# The first time, the explosion is worked out on this computer (2 to 4 minutes, once): see engine/kit/blender/blast.py.
import bpy, bmesh, sys, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, '..', '..', '..', 'engine', 'kit', 'blender'))]
import core as K, cast as CA, stage as SG, sky as SK, sea as SEA, trail as TR, blast as BL
from core import V, seg, ss, lerp, camd, ev, fly
from mathutils import Vector

film = K.Film(__file__); S, E, W = film.S, film.E, film.W; FPS = film.FPS; CA.FPS = FPS
T_BANG = S('03') + .45

# ---------------- the scene ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; film.make_camera(sc); c = SG.coll('set')
SK.world(sc, 'industrial_sunset_puresky_2k.hdr', sun_az=-150., sun_energy=2.6); sc.view_settings.exposure = -.3
WATER = SEA.Sea(center=(14, -8), waves=.55, wind=6., deep='#0d2a30', shallow='#2b5f5c', c=c)
PAINT = {n: SG.principled('paint_' + n, col, r, m) for n, col, r, m in (('blue', '#1f5674', .4, 0.), ('red', '#8f2f24', .5, 0.), ('white', '#e9e4d8', .5, 0.), ('deck', '#8a6a48', .8, 0.), ('glass', '#10181c', .08, 0.), ('dark', '#26282a', .7, 0.), ('drum', '#b5532a', .5, .3), ('drum2', '#2e6a78', .5, .3))}
RUST = SG.textured('rust', 'rusty-metal', .35)

def solid(name, verts, faces, mats, idx=None, parent=None, bevel=0.):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); [me.materials.append(m) for m in mats]
    if idx: me.polygons.foreach_set('material_index', idx)
    o = bpy.data.objects.new(name, me); c.objects.link(o); o.parent = parent
    if bevel: b = o.modifiers.new('bevel', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'
    return o
def box(name, at, size, mat, parent=None, bevel=.03):
    x, y, z = (q / 2 for q in size); v = [(at[0] + i * x, at[1] + j * y, at[2] + k * z) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    return solid(name, v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], [mat], None, parent, bevel)
def tube(name, a, b, r, mat, parent=None, n=20):
    d = Vector(b) - Vector(a); bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, vertices=n, location=(Vector(a) + Vector(b)) / 2); o = bpy.context.object; o.name = name; o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); o.data.materials.append(mat)
    [q.objects.unlink(o) for q in list(o.users_collection)]; c.objects.link(o); o.parent = parent; o.data.polygons.foreach_set('use_smooth', [len(p.vertices) == 4 for p in o.data.polygons]); return o
def hull(name, L, B, side, keel, mats, bluff=.55, parent=None):
    """a hull from cross-sections, bow towards +X: outside, red below the waterline, a deck inside a low rail. side = height of the rail, keel = depth"""
    V_, F_, I_ = [], [], []; U = np.linspace(-.5, .5, 25)
    for u in U:
        w = B / 2 * min(1., max(.012, (.5 - u) / .42) ** bluff) * (1 - .10 * max(0., -u - .3) / .2); z = side * (1 + .75 * max(0., u + .05) ** 2 * 2.6); k = -keel * (1 - max(0., (u - .3) / .2) ** 2 * .9); r = .05 * B ** .5; d = z - .28 * min(1., B / 2.4)
        P = [(w * .10, k), (w * .72, k * .72), (w * .94, .06), (w, z), (max(.006, w - r), z), (max(.005, w - r), d), (0., d + .03)]; V_ += [(u * L, -y, h) for y, h in P] + [(u * L, y, h) for y, h in P[::-1]]
    m = 14
    for i in range(len(U) - 1):
        for j in range(m): F_.append((i * m + j, i * m + m + j, i * m + m + (j + 1) % m, i * m + (j + 1) % m)); I_.append(1 if j in (0, 1, 11, 12, 13) else 2 if j in (5, 6, 7) else 0)
    F_ += [tuple(range(m))[::-1], tuple((len(U) - 1) * m + j for j in range(m))]; I_ += [0, 0]; o = solid(name, V_, F_, mats, I_, parent); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free(); return o

BOAT = hull('boat', 8., 2.8, .85, .55, [PAINT['blue'], PAINT['red'], PAINT['deck']]); CAB = box('cabin', (.9, 0, 1.55), (2.2, 1.7, 1.9), PAINT['white'], BOAT, .10); box('roof', (.85, 0, 2.56), (2.7, 2.05, .10), PAINT['blue'], BOAT)
for x, y, sx, sy in ((2.0, 0, .03, 1.35), (.35, .855, .72, .03), (1.35, .855, .72, .03), (.35, -.855, .72, .03), (1.35, -.855, .72, .03)): box('window', (x, y, 1.95), (sx, sy, .62), PAINT['glass'], BOAT, .01)
tube('funnel', (-.75, .45, .6), (-.95, .45, 3.0), .13, PAINT['dark'], BOAT); tube('mast', (.6, 0, 2.6), (.6, 0, 4.3), .035, PAINT['dark'], BOAT); tube('yard', (.6, -.55, 3.7), (.6, .55, 3.7), .02, PAINT['dark'], BOAT); box('winch', (-2.6, .5, .85), (.7, .7, .5), PAINT['dark'], BOAT, .06)
for x in (-2.4, -.6, 1.2):
    for y in (-1, 1): bpy.ops.mesh.primitive_torus_add(major_radius=.24, minor_radius=.09, location=(x, y * 1.45, .55), rotation=(math.pi / 2, 0, 0)); o = bpy.context.object; o.data.materials.append(PAINT['dark']); o.parent = BOAT
BARGE = hull('barge', 26., 8., 1.9, 1., [RUST, PAINT['dark'], RUST], .35); box('hatch', (2., 0, 2.05), (11., 5., .9), RUST, BARGE, .08); box('hut', (-9.6, 0, 2.9), (3.4, 4.2, 2.6), RUST, BARGE, .08); box('hut_window', (-7.88, 0, 3.4), (.05, 2.6, .7), PAINT['glass'], BARGE, .01); r_ = np.random.default_rng(2)
for i in range(16): x, y = -2.6 + (i % 8) * .78 + r_.uniform(-.05, .05), (-1.4, -.7)[i // 8] + r_.uniform(-.05, .05); tube('drum%d' % i, (x, y, 2.5), (x, y, 3.38), .29, PAINT['drum' if r_.random() < .6 else 'drum2'], BARGE)
CANDLE = V([4.3, -1.9, 2.5]); tube('candle', CANDLE, CANDLE + V([0, 0, .32]), .06, PAINT['white'], BARGE); FL = SG.principled('flame', '#ffb23e', emit='#ff9a2e', estr=30.); bpy.ops.mesh.primitive_uv_sphere_add(radius=.05, location=CANDLE + V([0, 0, .42])); FLAME = bpy.context.object; FLAME.scale = (1, 1, 2.2); FLAME.data.materials.append(FL); FLAME.parent = BARGE

# ---------------- what moves ----------------
def boat_xy(t): return (-7. + 7. * t, -12. - .55 * t)
YAW = math.atan2(-.55, 7.)
def boat_at(t): x, y = boat_xy(t); z, p, r = WATER.lift(t, (x, y), YAW, 8., 2.8); return V([x, y, z]), SEA.lift_quat(YAW, p, r)
def on_boat(t, p): at, q = boat_at(t); return at + V(q @ Vector(p))
WATER.wake(BOAT, 8., 2.8, 7.)
SMOKE = TR.Trail('smoke', lambda t: (*(V(boat_xy(t)) + V([-.95, .45])), 3.15), -1.5, film.DUR, size=.45, wind=(-.8, .5, 0), until=film.DUR, c=c)
MAN = CA.Actor('man', 'man', outfit=dict(shirt='#d9a326', pants='#2b3446', shoes='#1d1d1f'), sleeves=True, hair='parted', hair_color='#4a3222', coll=SG.coll('cast'))
MAN.play([(0, 'Idle_TalkingPhone_Loop'), (T_BANG + .55, 'Hit_Head', dict(blend=.12)), (T_BANG + 1.0, 'Crouch_Idle_Loop', dict(blend=.25))])
BANG = BL.Burst('fuel', (0, 0, 1.6), T_BANG, size=19., thick=1.6, glow=.5, c=c)
BITS = BL.Shards((0, 0, 2.5), T_BANG, n=150, size=(.2, 2.6), mix=(.75, .25, 0), speed=(9., 32.), up=(12, 75), ground=None, spread=4., colors=('#3b2a22', '#5a3f28', '#77716a'), c=c)
FALL = SEA.Splash('fall', speed=9., open=20., amount=.35, frames=24, drops=60000, mist=.6, c=c); SPOTS = []
for i, (a, dx, dy, k) in enumerate(((1.00, -7., 2.5, .8), (1.22, -4., -5., .6), (1.40, 2.5, 5., 1.), (1.62, -9., -1., .9), (1.85, -5.5, 4., .7))):
    x, y = boat_xy(T_BANG + a); SPOTS.append((T_BANG + a, k)); FALL.put((x + dx, y + dy, 0), (T_BANG + a) * FPS, i * 1.3, k)

# ---------------- one function per line ----------------
def shot01(t, st):         # the barge fills the picture, the boat crosses in front
    st['cam'] = K.hand(fly(t, [(0, camd((-1.5, -25., 3.4), (-1., 0, 2.6), 30)), (S('02'), camd((5.5, -17.5, 2.6), (2., 0, 2.6), 30))], start=1.), t); return st
def shot02(t, st):         # in to the candle
    st['cam'] = K.hand(fly(t, [(S('02'), camd((8.5, -9.5, 4.2), (2., -1., 2.8), 32)), (W('02', 'candle'), camd(CANDLE + V([.5, -1.5, .55]), CANDLE + V([-.1, .2, .3]), 38, 4.)), (S('03'), camd(CANDLE + V([.3, -1.1, .42]), CANDLE + V([-.1, .2, .34]), 38, 4.))], start=1., end=.3), t, .6); return st
def shot03(t, st):         # we travel with the boat and look back; he notices last
    rel = fly(t, [(S('03'), camd((7.2, -4.4, 1.5), (-2.0, -.3, 2.1), 30)), (T_BANG, camd((6.4, -4.2, 1.5), (-2.4, -.6, 2.5), 30)), (T_BANG + .8, camd((7.4, -4.6, 1.6), (-3.7, -.1, 4.2), 27)), (film.DUR, camd((5.2, -4.2, 2.1), (-2.5, -.3, 1.8), 30))], start=.6, end=1.)
    st['cam'] = K.hand(K.ride(rel, K.lag(lambda q: (*boat_xy(q), .15), t), YAW), t, 1.2); st['shake'] = K.jolt(t, T_BANG + .10, 2., .45)
    ev(st, 'blast', T_BANG, v=1.15); [ev(st, 'splash', q, size=k * 1.5, v=.6) for q, k in SPOTS]; return st

def apply(f, st):
    t = f / FPS; WATER.key(film, f, t); p, q = boat_at(t); film.kloc(BOAT, f, p); film.kquat(BOAT, f, q); MAN.place(film.B, f, on_boat(t, (-1.75, -.25, .57)), YAW + math.pi)
    SMOKE.key(film, f, t < S('03')); BANG.key(film, f, t);                                    # no engine smoke in the last shot: it would hide the explosion
    BITS.key(film, f); FALL.key(film, f); film.kscale(FLAME, f, (1, 1, 2.2 + .4 * math.sin(t * 19) + .3 * math.sin(t * 31)))
    a = max(0., t - T_BANG); film.kloc(BARGE, f, (0, 0, -.9 * ss(a / 1.6))); film.keul(BARGE, f, (.10 * ss(a / 1.2), .16 * ss(a / 1.6), 0))
def render_setup(samples, res): SG.eevee(sc, samples=samples, res=res)
film.run(shots=globals(), apply=apply, render_setup=render_setup)
