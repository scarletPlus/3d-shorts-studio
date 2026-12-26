# Worked example: a snow cave, 9 seconds. Not for publishing: it shows how a scene, a character, a cutaway and sound cues fit together.
# One continuous camera (the single-take look), a dressed rigged character with library clips, frost, a cut-open block of snow
# with a cave dug by a boolean, cold arrows, a warm light. The ending has a turn: he celebrates, and the roof lands on his head.
#   node studio.mjs new demo "Snow cave" --from snow-cave
import bpy, sys, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, '..', '..', '..', 'engine', 'kit', 'blender'))]
import core as K, cast as CA, stage as SG, fx as FX, lib as L, blast as BL
from core import V, seg, ss, sss, lerp, eout, ein, back, camd, ev, fly, orbit

film = K.Film(__file__); S, E, W = film.S, film.E, film.W; FPS = film.FPS; CA.FPS = FPS

# ---------------- the scene ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; film.make_camera(sc)
SG.world(sc, 'day', strength=.85, rot=-60, tint='#dfe8ff'); SUN = SG.sun(sc, d=(-.6, -.4, .32), energy=3.6, color=(1, .9, .78))
c = SG.coll('set')
SNOW = SG.cutaway('snow', (-40, 40, 0, 80, -9, 0), c=c, name='snow')
CAVE_C = V([0, 0, -1.35])
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.); CUT = bpy.context.active_object; CUT.name = 'cave_cut'
CUT.location = CAVE_C; CUT.scale = (1.6, 1.4, 1.)
for col in list(CUT.users_collection): col.objects.unlink(CUT)
c.objects.link(CUT); SG.dig(SNOW, CUT)
# the end: a piece of the roof comes down. A second cutter opens the hole, a lump follows gravity, smaller pieces and powder fly from where it hits him
T_FALL = W('03', 'snow') - .1; FALL = V([.35, .5, 0.]); LUMP_Z = (-.22, -.50); T_LAND = T_FALL + math.sqrt(2 * (LUMP_Z[0] - LUMP_Z[1]) / 9.81)
def lump(name, r, seed):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=r); o = bpy.context.active_object; o.name = name; q = np.random.default_rng(seed); D = q.normal(size=(40, 3)); D /= np.linalg.norm(D, axis=1)[:, None]; H = q.uniform(-.10, .16, 40)
    for v in o.data.vertices: n = np.array(v.co) / r; v.co = V(v.co) * (1 + float((H * np.exp(-9 * (1 - D @ n))).sum())) * V([1, 1, .72])
    for col in list(o.users_collection): col.objects.unlink(o)
    c.objects.link(o); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); return o
HOLE = lump('hole_cut', .62, 3); SG.dig(SNOW, HOLE); LUMP = lump('roof_lump', .46, 5); LUMP.data.materials.append(SNOW.data.materials[1]); HAT = LUMP.copy(); c.objects.link(HAT)          # the same lump once more: from the hit on it hangs on his head
BITS = BL.Shards(tuple(FALL + V([0, 0, LUMP_Z[1] + .15])), T_LAND, n=70, size=(.12, .55), mix=(0, 0, 1), speed=(1.2, 4.5), up=(-15, 70), ground=None, colors=('#ffffff', '#ffffff', '#eef3fa'), c=c)
POWDER, POWDER_M = L.puffs('powder', [(*FALL[:2], LUMP_Z[1], 1., 1.)], color='#f4f8ff', density=1.6, c=c)
# warm light in the cave, cold arrows above
WARM = bpy.data.objects.new('warm', bpy.data.lights.new('warm', 'POINT')); c.objects.link(WARM)
WARM.location = CAVE_C + V([-.75, .7, .45]); WARM.data.color = (1., .62, .3); WARM.data.shadow_soft_size = .4; WARM.data.energy = 0.
ARROWS = []
for i, x in enumerate((-1.6, -.4, .8, 2.0)):
    a = FX.arrow('cold%d' % i, '#4fb8ff', length=1., r=.05, c=c); FX.aim(a, (x, .35, 2.9), (x, .35, .15)); ARROWS.append(a)
ARR_L = 2.75

YOU = CA.Actor('you', 'man', outfit=dict(shirt='#d8432f', pants='#2b3446', shoes='#1d1d1f'), sleeves=True, hair='parted', hair_color='#4a3222', coll=SG.coll('cast'))
FRM = [FX.frost(m, coord='UV', scale=2.2) for m in YOU.body.data.materials if m is not None]
T_DIG, T_SNOW, T_AIR, T_HEAT = W('02', 'dig'), W('02', 'Snow'), W('02', 'trapped'), W('02', 'heat.')
T_IN = T_SNOW - .15                              # the character moves into the cave while the camera is travelling
YOU.play([(0, 'Walk_Loop'), (E('01') - .35, 'Idle_FoldArms_Loop', dict(blend=.3)), (S('02') + .05, 'Fixing_Kneeling', dict(blend=.25, offset=.3)),
          (T_IN, 'Crouch_Idle_Loop', dict(blend=.05)), (S('03') - .1, 'Dance_Loop', dict(blend=.3)), (T_LAND - .12, 'Hit_Head', dict(blend=.12)), (T_LAND + .3, 'Crouch_Idle_Loop', dict(blend=.25))])
YOU.attach(HAT, 'Head', offset=(0, .24, 0))
walk, _ = CA.walk_path([(-1.4, 3.9, 0), (-.25, 1.4, 0)], 0, speed=1.4)

def you_pos(t):
    if t < T_IN:
        p, yaw = walk(t)
        if t > E('01') - .4: yaw = lerp(yaw, -.35, ss(seg(t, E('01') - .4, E('01') + .1)))      # turns to the camera, arms folded
        return p, yaw
    return V([.35, .5, -2.32]), lerp(-.25, -.05, ss(seg(t, S('03') - .1, S('03') + .3)))         # in the cave
def head(t): p, _ = you_pos(t); return p + V([0, 0, 1.8 if t < T_IN else 1.15])

# ---------------- the single take ----------------
KEYS = [
    (0., orbit((-1.2, 3.5, 1.2), 3.6, -.3, .1, 34)),
    (E('01') - .1, orbit((-.25, 1.3, 1.3), 2.25, -.2, .06, 40)),
    (T_DIG + .1, orbit((-.1, 1.3, .7), 3.4, -.12, .18, 32)),
    (T_SNOW + .25, camd((.9, -4.6, -1.0), (.1, 0, -1.45), 30)),
    (T_HEAT - .2, camd((.6, -4.0, -.6), (.15, 0, -1.2), 30)),
    (S('03') + .3, camd((2.2, -7.4, .9), (.2, 0, -1.0), 28)),                      # wide: this is what you built
    (T_FALL, camd((1.35, -3.1, -1.5), (.3, .4, -1.2), 28)),                         # in, for the celebration
    (T_LAND + .1, camd((1.2, -2.9, -1.55), (.3, .4, -1.25), 28)),
    (film.DUR, camd((-1.9, -6.0, 1.9), (.3, .3, -1.15), 28)),                       # thrown back and up: the hole in the roof
]
def shot_default(t, st):
    st['cam'] = K.hand(fly(t, KEYS), t); st['cam']['fstop'] = 8; st['shake'] = K.jolt(t, T_LAND, .9)
    st['anch'].update(head=head(t), wall=V([1.75, 0, -.75]), cave=CAVE_C, roof=V([-.6, 0, -.15]))
    if 0 <= t - T_DIG < 1.2:
        for k in range(3): ev(st, 'dig', T_DIG + .05 + k * .32)
    ev(st, 'crack', T_FALL); ev(st, 'whump', T_LAND); ev(st, 'whoosh', T_DIG + .2); ev(st, 'warm', T_HEAT - .35)
    for i in range(len(ARROWS)): ev(st, 'cold', T_AIR + .1 + i * .12)
    ev(st, 'step', .25); ev(st, 'step', .62); ev(st, 'step', 1.0); ev(st, 'step', 1.38)
    return st

def apply(f, st):
    t = f / FPS; p, yaw = you_pos(t); YOU.place(film.B, f, p, yaw)
    k = ss(seg(t, T_DIG, T_SNOW + .2)); film.kscale(CUT, f, V([1.6, 1.4, 1.]) * max(.001, k))
    for m in FRM: film.nval(m, 'frost', f, .85 * ss(seg(t, .3, E('01'))) * (1 - ss(seg(t, T_HEAT - .4, T_HEAT + .4))) + .8 * ss(seg(t, T_LAND, T_LAND + .12)))
    film.B.key(WARM.data, 'energy', None, f, 70. * ss(seg(t, T_HEAT - .45, T_HEAT + .2)))
    a = max(0., t - T_FALL); z = max(LUMP_Z[1], LUMP_Z[0] - 4.905 * a * a); film.kloc(LUMP, f, FALL + V([0, 0, z])); film.hide([LUMP], f, not T_FALL <= t < T_LAND); film.hide([HAT], f, t < T_LAND)
    film.kloc(HOLE, f, FALL + V([0, 0, -.18 if t >= T_FALL else 3.])); film.kscale(HOLE, f, (1., 1., 1.5)); BITS.key(film, f)
    a = t - T_LAND; film.hide(POWDER, f, a < 0); film.kscale(POWDER[0], f, .35 + 1.25 * (1 - math.exp(-max(0., a) / .28))); film.nval(POWDER_M, 'k', f, math.exp(-max(0., a) / .5))
    for i, a in enumerate(ARROWS):
        u = seg(t, T_AIR + .1 + i * .12, T_AIR + .55 + i * .12); film.kscale(a, f, (max(.001, u), max(.001, u), max(.001, ARR_L * eout(u))))

def render_setup(samples, res): SG.eevee(sc, samples=samples, res=res, bloom=.35)
film.run(shots=globals(), apply=apply, render_setup=render_setup)
