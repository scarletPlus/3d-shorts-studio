# TITLE. One shotNN(t, st) per voice line; the kit bakes, renders and writes anchors + events.
#   node studio.mjs still SLUGNAME 0,1.5,3      test stills        node studio.mjs render SLUGNAME      all frames
import bpy, sys, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, '..', '..', '..', 'engine', 'kit', 'blender'))]
import core as K, cast as CA, stage as SG, fx as FX
from core import V, seg, ss, lerp, eout, ein, back, camd, ev, glide, orbit

film = K.Film(__file__); S, E, W = film.S, film.E, film.W; FPS = film.FPS; CA.FPS = FPS

# ---------------- the scene ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; film.make_camera(sc)
SG.world(sc, 'day'); SUN = SG.sun(sc)
c = SG.coll('set'); GROUND = SG.ground('concrete', 300, c=c)
YOU = CA.Actor('you', 'man', outfit=dict(shirt='#c8352b', pants='#2c3e5c', shoes='#1d1d1f'), hair='parted', coll=SG.coll('cast'))
YOU.play([(0, 'Idle_Talking_Loop'), (S('02'), 'Walk_Loop'), (S('03'), 'Idle_Loop')])
walk, _ = CA.walk_path([(-1.5, 0, 0), (1.5, 0, 0)], S('02'))

# ---------------- one function per line ----------------
def you_pos(t): return walk(t) if t >= S('02') else (V([-1.5, 0, 0]), math.pi / 2)

def shot01(t, st):         # the hook
    st['cam'] = glide(t, [(0, orbit((-1.5, 0, 1.2), 3.2, -.3, .08, 35)), (E('01'), orbit((-1.5, 0, 1.2), 2.6, -.1, .05, 38))])
    st['anch']['head'] = YOU_HEAD(t); return st
def shot_default(t, st):   # every other line: follow the character
    p, _ = you_pos(t)
    st['cam'] = orbit(p + V([0, 0, 1.1]), 3.4, -.25, .1, 32); st['anch']['head'] = YOU_HEAD(t); return st
def YOU_HEAD(t): p, _ = you_pos(t); return p + V([0, 0, 1.85])

def apply(f, st):
    p, yaw = you_pos(f / FPS); YOU.place(film.B, f, p, yaw)

def render_setup(samples, res): SG.eevee(sc, samples=samples, res=res)
film.run(shots=globals(), apply=apply, render_setup=render_setup)
