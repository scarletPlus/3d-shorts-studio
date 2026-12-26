# Explosions, burning things and thrown dust from real smoke simulations. Blender works each kind out once on this computer and keeps it in
# data/fx-cache/ (not part of the repo, safe to delete: it is made again when it is needed). After that it costs nothing to use it again.
# Measured on 3 processor threads of a busy computer: dust 2:15, charge 2:20, fire 2:30, fuel 3:40 minutes, 25 to 70 MB each. STUDIO_THREADS=3 limits the threads.
#
#   import blast as BL
#   B1 = BL.Burst('fuel', (12, 40, 0), W('02', 'explodes'), size=9.)          # size = how wide the ball of fire gets, in metres
#   FIRE = BL.Fire((3, 8, 1.), size=2.)                                         # something that burns and smokes for the whole shot
#   JUNK = BL.Shards((12, 40, 1), W('02', 'explodes'), n=120)                  # torn pieces on true paths
#   def apply(f, st): t = f / 30; B1.key(film, f, t); FIRE.key(film, f, t); JUNK.key(film, f)
#   in the shot: st['shake'] = K.jolt(t, W('02', 'explodes')); K.ev(st, 'blast', W('02', 'explodes'))
#
# kinds of Burst: 'fuel' petrol or oil: a rolling orange ball that turns into black smoke
#                 'charge' explosives: one bright flash, then a fast dirty grey cloud with spikes, hardly any flame
#                 'dust'   no fire at all: earth, plaster or stone thrown up (a wall that falls, a hit in dry ground)
# From a terminal: blender -b --factory-startup --python engine/kit/blender/blast.py -- make fuel     (or: all)
import bpy, sys, os, math, json, hashlib, struct, subprocess, time
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'data', 'fx-cache')).replace('\\', '/')
FPS = 30

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
def ss(a, b, x): x = min(1., max(0., (x - a) / (b - a))); return x * x * (3 - 2 * x)

# ---------------- the simulations ----------------
# Units: the source is about 1 across, the box is `box` wide and `high`; ball = how wide the cloud is after a third of a second (that is what size= is measured by).
# jets: how many gushes, how fast, even: spread all around like a crown instead of by chance, between which angles above the ground; burst: frames during which they blow; heat, fuel, smoke: what comes out.
KINDS = dict(
    fuel=dict(box=12., high=12., res=112, frames=70, seed=4, jets=20, speed=(13., 44.), up=(0, 78), burst=(2, 5), rad=(.22, .55), core=.5, fuel=2.2, smoke=1.3, heat=2., burn=1.4, soot=1.6, rise=2.6, curl=.35, fcurl=.7, ball=6.2),
    charge=dict(box=13., high=13., res=112, frames=60, seed=11, jets=30, speed=(18., 62.), up=(2, 80), burst=(1, 3), rad=(.10, .30), core=.45, fuel=.7, smoke=1.8, heat=.6, burn=4., soot=1.0, rise=.6, curl=.45, fcurl=.4, ball=4.7),
    dust=dict(even=True, box=13., high=9., res=104, frames=80, seed=7, jets=30, speed=(12., 48.), up=(2, 72), burst=(2, 5), rad=(.14, .42), core=.5, fuel=0., smoke=1.8, heat=0., burn=1., soot=0., rise=-.35, curl=.5, fcurl=0., ball=7.5),
    fire=dict(box=6., high=11., res=128, frames=120, seed=3, steady=True, warm=45, rad=(.16, .34), core=.0, jets=7, speed=(.6, 1.8), up=(60, 90), fuel=1.5, smoke=.5, heat=1.4, burn=1.1, soot=1.3, rise=3.6, curl=.30, fcurl=.6, ball=1.))
VERSION = 1

def _key(kind): return '%s-%s' % (kind, hashlib.sha1(json.dumps([VERSION, {k: v for k, v in KINDS[kind].items() if k != 'ball'}], sort_keys=True).encode()).hexdigest()[:8])

def ready(kind, threads=None):
    """The folder with the frames of this kind; simulates it first if this computer has not done it yet (one call, its own Blender without a window, no graphics card)."""
    out = '%s/%s' % (CACHE, _key(kind))
    if os.path.exists(out + '/info.json'): return out
    n = int(threads or os.environ.get('STUDIO_THREADS') or max(2, (os.cpu_count() or 4) - 2)); print('FX: working out the simulation "%s" once on %d processor threads (two to four minutes, only this once) ...' % (kind, n), flush=True); t = time.time()
    r = subprocess.run([bpy.app.binary_path, '-b', '--factory-startup', '-t', str(n), '--python-exit-code', '1', '--python', os.path.join(HERE, 'blast.py'), '--', 'make', kind], capture_output=True, text=True, errors='replace')
    if not os.path.exists(out + '/info.json'): raise RuntimeError('the simulation "%s" failed:\n%s' % (kind, '\n'.join((r.stdout + r.stderr).splitlines()[-12:])))
    print('FX: "%s" is ready after %.0f s' % (kind, time.time() - t), flush=True); return out

def make(kind):
    """runs the simulation inside this (empty) Blender and writes b_0001.vdb ... with the grids density and heat"""
    import openvdb as V, random, shutil
    Q = KINDS[kind]; out = '%s/%s' % (CACHE, _key(kind)); tmp = '%s.part%d' % (out, os.getpid()); os.makedirs(tmp + '/sim', exist_ok=True); t0 = time.time()
    for q in os.listdir(CACHE):                                       # left over from a run that was stopped more than a day ago
        if q.startswith(kind + '-') and '.part' in q and time.time() - os.path.getmtime(CACHE + '/' + q) > 86400: shutil.rmtree(CACHE + '/' + q, ignore_errors=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; warm = Q.get('warm', 0); NF = Q['frames'] + warm; sc.frame_start = 1; sc.frame_end = NF; sc.render.fps = FPS; r = random.Random(Q['seed']); steady = Q.get('steady')
    bpy.ops.mesh.primitive_cube_add(size=1., location=(0, 0, Q['high'] / 2 - .25)); box = bpy.context.object; box.scale = (Q['box'], Q['box'], Q['high']); bpy.ops.object.transform_apply(location=False, scale=True); corner = np.array([-Q['box'] / 2, -Q['box'] / 2, -Q['high'] / 2])
    md = box.modifiers.new('gas', 'FLUID'); md.fluid_type = 'DOMAIN'; d = md.domain_settings; d.domain_type = 'GAS'; d.resolution_max = Q['res']; d.use_adaptive_domain = True; d.adapt_margin = 6; d.adapt_threshold = .006
    d.cache_directory = tmp + '/sim'; d.cache_type = 'ALL'; d.cache_data_format = 'OPENVDB'; d.cache_frame_start = 1; d.cache_frame_end = NF
    for q in ('front', 'back', 'left', 'right', 'top'): setattr(d, 'use_collision_border_' + q, False)
    d.use_collision_border_bottom = True; d.alpha = .4 if Q['rise'] > 0 else -.25; d.beta = max(0., Q['rise']); d.vorticity = Q['curl']; d.burning_rate = Q['burn']; d.flame_smoke = Q['soot']; d.flame_vorticity = Q['fcurl']; d.flame_max_temp = 3.; d.flame_ignition = 1.5
    d.use_adaptive_timesteps = True; d.cfl_condition = 3.; d.timesteps_min = 1; d.timesteps_max = 6
    if steady: d.use_dissolve_smoke = True; d.dissolve_speed = 150
    for i in range(Q['jets'] + (Q['core'] > 0)):
        first = i == 0 and Q['core'] > 0; a = r.uniform(0, 2 * math.pi); el = math.pi / 2 if first else math.radians(r.uniform(*Q['up']))
        if Q.get('even'): a = i * 2.39996 + r.uniform(-.5, .5); el = math.pi / 2 if first else math.radians(Q['up'][0] + (Q['up'][1] - Q['up'][0]) * ((i * .618 + r.uniform(0, .25)) % 1.))
        v = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))); rad = Q['core'] if first else r.uniform(*Q['rad'])
        at = Vector((math.cos(a), math.sin(a), 0)) * r.uniform(0, .75) + Vector((0, 0, .15 + r.random() * .3)) if steady else v * (0 if first else r.uniform(.15, .85)) + Vector((0, 0, .55))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rad, location=at); o = bpy.context.object; m = o.modifiers.new('gas', 'FLUID'); m.fluid_type = 'FLOW'; f = m.flow_settings
        f.flow_type = 'BOTH' if Q['fuel'] else 'SMOKE'; f.flow_behavior = 'INFLOW'; f.fuel_amount = Q['fuel']; f.density = Q['smoke']; f.temperature = Q['heat']; f.surface_distance = .6; f.volume_density = 1.; f.subframes = 2; f.use_initial_velocity = True; f.velocity_factor = 0.; f.velocity_normal = .5 if steady else 2.; sp = r.uniform(*Q['speed']); f.velocity_coord = v * sp; f.use_inflow = True
        if steady:                                                    # the flames flicker: every source breathes in its own time
            for k in range(1, NF + 1, 5): q = 1 + .5 * math.sin(k * .21 + i * 2.1) + r.uniform(-.3, .3); f.fuel_amount = Q['fuel'] * max(.2, q); f.keyframe_insert('fuel_amount', frame=k); f.velocity_coord = v * sp * max(.3, q) + Vector((r.uniform(-.5, .5), r.uniform(-.5, .5), 0)); f.keyframe_insert('velocity_coord', frame=k)
        else: f.keyframe_insert('use_inflow', frame=1); f.use_inflow = False; f.keyframe_insert('use_inflow', frame=2 + r.randint(*Q['burst']))
    for o in sc.objects: o.select_set(o == box)
    bpy.context.view_layer.objects.active = box; bpy.ops.fluid.bake_all(); print('FX %s simulated in %.0f s' % (kind, time.time() - t0), flush=True)
    wide = []; foot = np.array(box.location); peak = 0.
    for k in range(1, NF + 1):
        sc.frame_set(k); ob = box.evaluated_get(bpy.context.evaluated_depsgraph_get()); ds = ob.modifiers[0].domain_settings; n = tuple(ds.domain_resolution); cell = float(ds.cell_size[0])
        if k <= warm: continue
        co = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertices.foreach_get('co', co); lo = np.rint((co.reshape(-1, 3).min(0) - corner) / cell).astype(int)                 # the box shrinks to the smoke: where it starts now, in cells
        def grid(name):
            g = getattr(ds, name); a = np.zeros(int(np.prod(n)), np.float32)
            if len(g) == len(a): g.foreach_get(a)
            return a.reshape(n[::-1]).transpose(2, 1, 0)
        D, H, FL = grid('density_grid'), grid('heat_grid'), grid('flame_grid'); H = np.clip(np.maximum(H * .62, FL * 1.15), 0, 1.4); D = np.where(D > .004, D, 0); H = np.where(H > .02, H, 0)
        w = np.flatnonzero((D > .05).any(axis=(1, 2))); wide.append(len(w) and (w[-1] - w[0] + 1) * cell); peak = max(peak, float(D.max())); G = []
        for a, name in ((D, 'density'), (H, 'heat')):
            a = np.ascontiguousarray(a); a[0, 0, 0] = max(a[0, 0, 0], 1e-5); g = V.FloatGrid(0.); g.copyFromArray(a, ijk=tuple(int(q) for q in lo), tolerance=0.); g.name = name; g.gridClass = V.GridClass.FOG_VOLUME; g.saveFloatAsHalf = True; c = foot + corner + cell / 2
            g.transform = V.createLinearTransform([[cell, 0, 0, 0], [0, cell, 0, 0], [0, 0, cell, 0], [float(c[0]), float(c[1]), float(c[2]), 1]]); G.append(g)
        V.write('%s/b_%04d.vdb' % (tmp, k - warm), grids=G)
    shutil.rmtree(tmp + '/sim', ignore_errors=True); info = dict(kind=kind, frames=Q['frames'], wide=[round(float(q), 2) for q in wide], peak=round(peak, 2), seconds=round(time.time() - t0)); json.dump(info, open(tmp + '/info.json', 'w'))
    if os.path.exists(out + '/info.json'): shutil.rmtree(tmp, ignore_errors=True)                                   # another run was faster
    else: shutil.rmtree(out, ignore_errors=True); os.replace(tmp, out)
    print('FX', info, '%.0f MB' % (sum(os.path.getsize(out + '/' + q) for q in os.listdir(out)) / 1e6), flush=True)

# ---------------- the look ----------------
class _VT:
    """short writer for volume shaders"""
    def __init__(s, m): m.use_nodes = True; s.T = m.node_tree; s.T.nodes.clear(); s.N, s.K = s.T.nodes, s.T.links.new; s.v = s.N.new('ShaderNodeVolumePrincipled'); s.K(s.v.outputs[0], s.N.new('ShaderNodeOutputMaterial').inputs['Volume']); s.v.inputs['Density Attribute'].default_value = ''; s.v.inputs['Emission Strength'].default_value = 1.
    def at(s, name): a = s.N.new('ShaderNodeAttribute'); a.attribute_name = name; return a.outputs['Fac']
    def put(s, v, i):
        if hasattr(v, 'node'): s.K(v, i)
        else: i.default_value = v
    def ma(s, op, a, b=None, c=None, clamp=False):
        x = s.N.new('ShaderNodeMath'); x.operation = op; x.use_clamp = clamp
        for i, q in enumerate((a, b, c)):
            if q is not None: s.put(q, x.inputs[i])
        return x.outputs[0]
    def scale(s, a, k): x = s.N.new('ShaderNodeVectorMath'); x.operation = 'SCALE'; s.put(a, x.inputs[0]); s.put(k, x.inputs['Scale']); return x.outputs[0]
    def plus(s, a, b): x = s.N.new('ShaderNodeVectorMath'); x.operation = 'ADD'; s.put(a, x.inputs[0]); s.put(b, x.inputs[1]); return x.outputs[0]
    def ramp(s, f, stops):
        r = s.N.new('ShaderNodeValToRGB'); e = r.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position = p; q.color = (*c[:3], 1.)
        s.K(f, r.inputs[0]); return r.outputs[0]
    def val(s, name, v): x = s.N.new('ShaderNodeValue'); x.name = name; x.outputs[0].default_value = v; return x.outputs[0]

SMOKE = dict(fuel=('#1d1a18', '#3a342f', '#6d655c'), charge=('#3b3632', '#6a6158', '#a1978a'), dust=('#8f7a5e', '#bda687', '#e2d3b8'), fire=('#1b1917', '#37322d', '#665f57'))

def fire_mat(name, soot, thick=1., own=.05, fine=1.):
    """Smoke with the fire inside it: the simulation gives the shape, two noises tear holes into the smoke and decide where it still burns, so the fire shows
    in the cracks between the soot and not as a smooth orange ball. Blender itself keeps a volume equally dense when the object is made bigger. Keyed values: grow, cold, thr, power, white, k (0..1 fades all)."""
    m = bpy.data.materials.new(name); t = _VT(m); v = t.v; v.inputs['Anisotropy'].default_value = .25; d, he = t.at('density'), t.at('heat'); ma = t.ma
    grow, cold, thr, power, white, fade = (t.val(n, q) for n, q in (('grow', 1.), ('cold', 1.), ('thr', .3), ('power', 3.), ('white', 0.), ('k', 1.))); co = t.scale(t.N.new('ShaderNodeTexCoord').outputs['Object'], grow)
    def noise(sc, det, rough, off):
        n = t.N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = sc * fine; n.inputs['Detail'].default_value = det; n.inputs['Roughness'].default_value = rough; t.K(t.plus(co, (off, off * .7, -off)), n.inputs['Vector']); return n.outputs[0]
    na, nb = noise(2.2, 3., .62, 0.), noise(2.9, 3., .60, 37.)
    shade = ma('SUBTRACT', 1., ma('MULTIPLY', t.N.new('ShaderNodeLightPath').outputs['Is Shadow Ray'], .28))                      # stands in for light that bounces about inside
    holes = ma('MAXIMUM', ma('MULTIPLY_ADD', na, 3.4, -.95), .06); den = ma('MULTIPLY', ma('MULTIPLY', ma('MULTIPLY', ma('MAXIMUM', ma('SUBTRACT', ma('MULTIPLY', ma('MINIMUM', d, 1.2), 4.6), .16), 0.), holes), 2.2 * thick), fade)
    t.K(ma('MULTIPLY', den, shade), v.inputs['Density']); a, b, c = [np.array(lin(q)) for q in soot]; t.K(t.ramp(ma('MULTIPLY_ADD', ma('SUBTRACT', na, .5), 1.6, .45), [(.05, a), (.5, b), (.95, c)]), v.inputs['Color'])
    hot = ma('MINIMUM', ma('MULTIPLY', he, cold), 1.15); crack = ma('SUBTRACT', 1., ma('MULTIPLY', ma('ABSOLUTE', ma('SUBTRACT', nb, .5)), 8.5)); g = ma('DIVIDE', ma('SUBTRACT', ma('MULTIPLY_ADD', hot, 1.0, ma('MULTIPLY', ma('MAXIMUM', crack, -.5), .52)), thr), .50, clamp=True)          # 0 soot, 1 the bottom of a crack
    g = ma('MULTIPLY', g, ma('MULTIPLY', he, 6., clamp=True))         # no fire where the gas is cold
    col = t.ramp(ma('ADD', g, white), [(0., (.50, .040, .005)), (.35, (.95, .135, .014)), (.75, (1., .27, .020)), (1., (1., .47, .060))]); glow = t.scale(col, ma('MULTIPLY', ma('MULTIPLY', ma('POWER', g, 1.5), power), den))
    t.K(t.plus(glow, t.scale(tuple(b * own), den)), v.inputs['Emission Color']); return m

class _Vol:
    """one simulated kind as an object: frame f0 of the film is its first frame"""
    def __init__(s, kind, place, f0, scale, yaw, mat, c, tall=1., first=0, loop=False):
        d = ready(kind); s.info = json.load(open(d + '/info.json')); vol = bpy.data.volumes.new('fx_' + kind); vol.filepath = d + '/b_0001.vdb'; vol.is_sequence = True; vol.frame_duration = s.info['frames'] - first; vol.frame_start = int(f0); vol.frame_offset = first; vol.sequence_mode = 'REPEAT' if loop else 'EXTEND'; vol.materials.append(mat); vol.render.precision = 'HALF'
        s.o = bpy.data.objects.new('fx_' + kind, vol); c.objects.link(s.o); s.o.location = place; s.o.rotation_euler = (0, 0, yaw); s.o.scale = (scale, scale, scale * tall); s.scale = scale; s.tall = tall

def _ball_mat():
    """the first white-hot instant, bright in the middle and torn at the edge"""
    m = bpy.data.materials.get('fx_flash')
    if m: return m
    m = bpy.data.materials.new('fx_flash'); m.use_nodes = True; T = m.node_tree; T.nodes.clear(); N, K = T.nodes, T.links.new; e = N.new('ShaderNodeEmission'); lw = N.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value = .35; r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (1., .90, .68, 1); r.color_ramp.elements[1].color = (1., .36, .06, 1); r.color_ramp.elements[1].position = .85
    K(lw.outputs['Facing'], r.inputs[0]); K(r.outputs[0], e.inputs[0]); e.inputs[1].default_value = 40.; tr = N.new('ShaderNodeBsdfTransparent'); mx = N.new('ShaderNodeMixShader'); p = N.new('ShaderNodeMath'); p.operation = 'POWER'; p.inputs[1].default_value = 1.1; K(lw.outputs['Facing'], p.inputs[0]); K(p.outputs[0], mx.inputs[0]); K(e.outputs[0], mx.inputs[1]); K(tr.outputs[0], mx.inputs[2]); K(mx.outputs[0], N.new('ShaderNodeOutputMaterial').inputs[0])
    m.surface_render_method = 'BLENDED'; return m
def _ball_mesh(seed):
    import bmesh; r = np.random.default_rng(seed + 50); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.); n = 90; S = r.normal(size=(n, 3)); S /= np.linalg.norm(S, axis=1)[:, None]; A = r.uniform(.15, 1.25, n) ** 2.2; W = r.uniform(160, 900, n)
    for v in bm.verts: d = np.array(v.co); v.co = Vector(d * (.55 + float((A * np.exp(-W * (1 - S @ d))).sum())))
    me = bpy.data.meshes.new('fx_flash'); bm.to_mesh(me); bm.free(); me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.materials.append(_ball_mat()); return me

class Burst:
    """One explosion at `place`, starting at t0 seconds. key(film, f, t) every frame.
    size: how wide the cloud is after a third of a second, in metres (car 7, truck 12, building 25). sparks: number of glowing scraps (0 = none). light: how much it lights the surroundings.
    thick: how dense the smoke is. fast: 1.5 = the fire goes out sooner. tall: 1.3 = a taller, narrower cloud. smoke: three colours, dark to pale. wind: (x, y, z) m/s that carries the cloud.
    glow: how bright the fire itself is; if it turns pale instead of orange (dusk, a bright exposure), use .5.
    stay: the cloud boils for about two seconds, then it only drifts and is gone after this many seconds more."""
    def __init__(s, kind, place, t0, size=8., yaw=None, sparks=None, light=1., thick=1., fast=1., tall=1., smoke=None, wind=(0., 0., 0.), stay=3.5, glow=1., seed=1, c=None):
        c = c or bpy.context.scene.collection; s.stay = stay; s.glow = glow; s.kind, s.t0, s.f0, s.size, s.fast, s.wind, s.lk = kind, t0, int(round(t0 * FPS)), size, fast, wind, light; s.p = Vector(place); k = size / KINDS[kind]['ball']; s.hot = kind != 'dust'
        s.m = fire_mat('fx_%s' % kind, smoke or SMOKE[kind], thick * KINDS[kind]['ball'] / 9., .22 if kind == 'dust' else .05); s.v = _Vol(kind, place, s.f0, k, seed * 2.4 if yaw is None else yaw, s.m, c, tall); s.sp = None; s.ball = s.lamp = None
        if s.hot:
            s.ball = bpy.data.objects.new('fx_flash', _ball_mesh(seed)); c.objects.link(s.ball); s.ball.location = s.p + Vector((0, 0, size * .12)); s.ball.rotation_euler = (seed, 0, seed * 2.); [setattr(s.ball, 'visible_' + q, False) for q in ('shadow', 'diffuse', 'glossy', 'volume_scatter')]
            l = bpy.data.lights.new('fx_light', 'POINT'); l.energy = 0.; l.color = (1., .60, .28); l.shadow_soft_size = size * .25; s.lamp = bpy.data.objects.new('fx_light', l); c.objects.link(s.lamp); s.lamp.location = s.p + Vector((0, 0, size * .45)); s.lamp.visible_glossy = False
            n = {'fuel': 160, 'charge': 320}[kind] if sparks is None else sparks
            if n: s.sp = Sparks(tuple(s.p + Vector((0, 0, size * .1))), t0, n, size=size, seed=seed, c=c)
    def key(s, film, f, t):
        """shows and changes the explosion: call it every frame in apply"""
        a = max(0., (f - s.f0) / FPS); on = f >= s.f0 - .001; K = film.B.key; life = s.v.info['frames'] / FPS; film.hide([s.v.o], f, not on or a > life + s.stay); q = (1 + .08 * max(0., a - life)) * s.size / KINDS[s.kind]['ball'] * (.34 + .66 * (1 - math.exp(-(a + .02) / .085))); film.kscale(s.v.o, f, (q, q, q * s.v.tall)); film.kloc(s.v.o, f, [s.p[i] + s.wind[i] * a * min(1., a / .5) - (.30 * q if i == 2 else 0.) for i in range(3)])         # the simulation starts a little above its floor
        b = a * s.fast; w = lambda n, v: film.nval(s.m, n, f, v)
        w('grow', 1. / (.55 + .45 * (1 - math.exp(-a / .13)) + .10 * a)); w('cold', 1. / max(.25, min(1.35, 2.2 * math.exp(-b / .30)))); w('white', 1 - ss(.02, .10, a)); w('thr', -.10 + .50 * ss(.03, .15, b) + .48 * ss(.10, .50, b) + .34 * ss(.45, 1.4, b)); w('power', s.glow * (2.6 - 1.0 * ss(.04, .16, b) - .5 * ss(.3, 1.1, b))); w('k', 1 - ss(life * .8, life + s.stay, a))
        if s.ball: film.hide([s.ball], f, not s.f0 - .001 <= f < s.f0 + 1.5); film.kscale(s.ball, f, s.size * (.30 + .16 * min(max(f - s.f0, 0.), 1.)))
        if s.lamp: K(s.lamp.data, 'energy', None, f, 0. if not on else s.lk * (s.size / 8.) ** 2 * (1.2e5 * math.exp(-a / .06) + (3.5e4 if s.kind == 'fuel' else 6e3) * math.exp(-a / (.45 / s.fast))))
        if s.sp: s.sp.key(film, f)

class Fire:
    """Something that burns and smokes the whole time: flames about `size` metres wide and three times as high, black smoke above. It repeats every four seconds (the jump is best hidden behind a cut: `first` picks where it starts)."""
    def __init__(s, place, size=1.5, thick=1., yaw=0., light=1., first=0, smoke=None, tall=1., seed=1, c=None):
        c = c or bpy.context.scene.collection; s.size, s.lk, s.seed = size, light, seed; k = size / 2.; s.m = fire_mat('fx_fire', smoke or SMOKE['fire'], thick * 1.2); s.v = _Vol('fire', place, -int(first), k, yaw, s.m, c, tall, 0, True)
        l = bpy.data.lights.new('fx_firelight', 'POINT'); l.color = (1., .50, .18); l.shadow_soft_size = size * .5; s.lamp = bpy.data.objects.new('fx_firelight', l); c.objects.link(s.lamp); s.lamp.location = Vector(place) + Vector((0, 0, size)); s.lamp.visible_glossy = False
        for n, v in (('grow', 1.), ('cold', 1.3), ('thr', .46), ('power', 2.0)): s.m.node_tree.nodes[n].outputs[0].default_value = v
    def key(s, film, f, t, k=1.):
        """k: 0..1, how strongly it burns"""
        q = 1 + .18 * math.sin(t * 11.3 + s.seed) + .12 * math.sin(t * 23.1 + s.seed * 2); film.B.key(s.lamp.data, 'energy', None, f, 160. * s.size ** 2 * s.lk * k * q); film.nval(s.m, 'k', f, k); film.hide([s.v.o], f, k <= 0)

# ---------------- things that fly ----------------
def _pc2(name, args, frames):
    """keeps worked-out paths as a small file in the cache; frames: function that returns an array (frames, points, 3)"""
    d = CACHE + '/paths'; os.makedirs(d, exist_ok=True); fn = '%s/%s-%s.pc2' % (d, name, hashlib.sha1(repr((VERSION, args)).encode()).hexdigest()[:12])
    if not os.path.exists(fn): X = frames(); open(fn + '.part', 'wb').write(b'POINTCACHE2\0' + struct.pack('<iiffi', 1, X.shape[1], 0., 1., len(X)) + X.astype('<f4').tobytes()); os.replace(fn + '.part', fn)
    return fn
def _fly(o, fn, f0): md = o.modifiers.new('fly', 'MESH_CACHE'); md.cache_format = 'PC2'; md.filepath = fn; md.interpolation = 'LINEAR'; md.play_mode = 'SCENE'; md.frame_start = float(f0); return o

class Sparks:
    """Glowing scraps that shoot out ahead of a blast (or off a grinding wheel, a cable, a crash): thin streaks on true paths, as long as the way they fly in half a frame.
    size: like the blast's (sets how fast and thick they are). up: angles above the ground."""
    def __init__(s, place, t0, n=150, size=8., up=(-10., 78.), speed=None, life=(.25, 1.1), frames=36, seed=1, ground=None, c=None):
        s.f0 = int(round(t0 * FPS)); s.n = frames; r = np.random.default_rng(seed); v0, v1 = speed or (1.2 * size, 7. * size); az = r.uniform(0, 2 * np.pi, n); el = np.radians(r.uniform(*up, n)); D = np.c_[np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)] + r.normal(0, .15, (n, 3)); lf = r.uniform(*life, n); wd = .0032 * size * r.uniform(.5, 1.25, n)
        def paths():
            vel = D * (v0 * (v1 / v0) ** r.random(n))[:, None]; pos = np.array(place, float) + D * r.uniform(.02, .25, n)[:, None] * size; drag = r.uniform(1.2, 3.2, n); out = np.zeros((frames + 1, n * 8, 3), np.float32); low = -1e9 if ground is None else ground
            for f in range(frames + 1):
                a = f / FPS
                for _ in range(4 if f else 0): vel = vel * (1 - drag / 120.)[:, None] - np.array([0, 0, 9.81 / 120.]); pos = pos + vel / 120.; hit = pos[:, 2] < low; vel[hit, 2] *= -.35; pos[hit, 2] = low
                sp = np.linalg.norm(vel, axis=1); q = vel / (sp[:, None] + 1e-9); p = np.cross(q, [0, 0, 1.]); p /= np.linalg.norm(p, axis=1)[:, None] + 1e-6; o_ = np.cross(q, p); lo = np.maximum(.012 * size, sp / 30. * .55); w = wd * np.clip((lf - a) / lf, 0, 1) ** .6
                P = np.stack([pos + q * (lo * e)[:, None] + (p * i + o_ * j) * (w * (1. if e > 0 else .25))[:, None] for e in (.35, -.65) for i, j in ((1, 0), (0, 1), (-1, 0), (0, -1))], 1); P[a >= lf] = (0, 0, -95.); out[f] = P.reshape(-1, 3)
            return out
        F = np.array([(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)]); F = (F[None] + np.arange(n)[:, None, None] * 8).reshape(-1, 4); me = bpy.data.meshes.new('fx_sparks'); me.from_pydata(np.zeros((n * 8, 3)).tolist(), [], F.tolist()); me.attributes.new('life', 'FLOAT', 'POINT').data.foreach_set('value', np.repeat(lf, 8).astype(np.float32))
        s.m = m = bpy.data.materials.new('fx_sparks'); m.use_nodes = True; T = m.node_tree; N, K = T.nodes, T.links.new; N.clear(); e = N.new('ShaderNodeEmission'); at = N.new('ShaderNodeAttribute'); at.attribute_name = 'life'; v = N.new('ShaderNodeValue'); v.name = 'age'; q = N.new('ShaderNodeMath'); q.operation = 'DIVIDE'; K(v.outputs[0], q.inputs[0]); K(at.outputs['Fac'], q.inputs[1]); rp = N.new('ShaderNodeValToRGB'); el_ = rp.color_ramp.elements; el_.new(.35); el_.new(.75)
        for x, (p, cc) in zip(el_, ((0., (1., .62, .27)), (.35, (.67, .26, .06)), (.75, (.24, .055, .008)), (1., (.04, .008, .001)))): x.position = p; x.color = (*cc, 1.)
        K(q.outputs[0], rp.inputs[0]); K(rp.outputs[0], e.inputs['Color']); e.inputs['Strength'].default_value = 14.; K(e.outputs[0], N.new('ShaderNodeOutputMaterial').inputs['Surface']); me.materials.append(m)
        s.o = bpy.data.objects.new('fx_sparks', me); (c or bpy.context.scene.collection).objects.link(s.o); _fly(s.o, _pc2('sparks', (tuple(place), n, size, up, speed, life, frames, seed, ground), paths), s.f0); s.o.visible_shadow = s.o.visible_volume_scatter = False
    def key(s, film, f):
        """call it every frame in apply"""
        film.hide([s.o], f, not s.f0 - .001 <= f < s.f0 + s.n); film.nval(s.m, 'age', f, max(0., (f - s.f0) / FPS))

class Shards:
    """Torn pieces thrown out from `place` at t0: bent metal, splintered wood, stones, on true paths with air drag and spin. key(film, f) every frame.
    size: (smallest, biggest) in metres. mix: shares of metal, wood, stone. speed: (slowest, fastest) m/s. up: angles above the ground. ground: height where they stop (None = they fall for ever).
    toward: a point some of them (near) fly past closely, for example the camera. colors: metal, wood, stone."""
    def __init__(s, place, t0, n=120, size=(.12, 1.4), mix=(.6, .25, .15), speed=(8., 36.), up=(0., 80.), ground=0., toward=None, near=0, frames=75, spread=.5, seed=1, colors=('#2c2e30', '#5a3f28', '#77716a'), c=None):
        import bmesh; s.f0 = int(round(t0 * FPS)); r = np.random.default_rng(seed); V, F, MI, own = [], [], [], []; k = 0; big = size[0] * (size[1] / size[0]) ** (r.random(n) ** 2.4); kd = np.searchsorted(np.cumsum(mix) / sum(mix), r.random(n)); kd = np.minimum(kd, 2)
        def slab(L, w, t, segs=5):                                    # a strip with ragged ends, bent and twisted
            u = np.linspace(-.5, .5, segs); bend, tw = r.normal(0, .4, 2) * L, r.uniform(-1.1, 1.1); P = []
            for i, q in enumerate(u):
                co, si = math.cos(tw * q), math.sin(tw * q); e = r.uniform(-.5, .5, 4) * w if i in (0, segs - 1) else np.zeros(4)
                for j, (y, z) in enumerate(((-w / 2, 0), (w / 2, 0), (w / 2, t), (-w / 2, t))): P.append((q * L + e[j], y * co - z * si + bend[0] * (q * q - .08), y * si + z * co + bend[1] * (abs(q) ** 1.5 - .1)))
            return np.array(P), np.array([[i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j] for i in range(segs - 1) for j in range(4)] + [[0, 1, 2, 3], [segs * 4 - 1, segs * 4 - 2, segs * 4 - 3, segs * 4 - 4]])
        def stone(q):
            bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True); P = np.array([v.co for v in bm.verts]); G = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free(); C = r.normal(size=(7, 3)); C /= np.linalg.norm(C, axis=1)[:, None]
            for a in C: d = P @ a; P = P - a * np.maximum(d - r.uniform(.3, .52), 0)[:, None]
            return P * q * r.uniform(.6, 1.2, 3), G
        for i in range(n):
            b = big[i]; a, g = slab(b, r.uniform(.12, .35) * b + .02, max(.006, b * .02)) if kd[i] == 0 else slab(b, r.uniform(.05, .14) * b + .01, r.uniform(.03, .10) * b + .008, 3) if kd[i] == 1 else stone(b * .35)
            V.append(a @ np.linalg.qr(r.normal(size=(3, 3)))[0].T); F.append(g + k); MI += [int(kd[i])] * len(g); own += [i] * len(a); k += len(a)
        V = np.concatenate(V); F = np.concatenate(F); own = np.array(own); az = r.uniform(0, 2 * np.pi, n); el = np.radians(up[0] + (up[1] - up[0]) * r.random(n) ** .9); D = np.c_[np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)]; pos0 = np.array(place, float) + D * r.uniform(.1, 1., n)[:, None] * spread * 2; vel0 = D * (speed[0] * (speed[1] / speed[0]) ** r.random(n) * (1.2 - .35 * np.minimum(1., big / size[1])))[:, None]
        if toward is not None: q = np.array(toward, float) + r.normal(0, .9, (min(near, n), 3)); tt = r.uniform(.4, 1.1, len(q))[:, None]; vel0[:len(q)] = (q - pos0[:len(q)]) / tt * 1.06 + np.array([0, 0, 4.9]) * tt
        drag = np.array([.16, .34, .10])[kd]; spin = r.uniform(3., 22., n) / (1 + 1.2 * big); ax = r.normal(size=(n, 3)); ax /= np.linalg.norm(ax, axis=1)[:, None]
        def paths():
            pos, vel, th = pos0.copy(), vel0.copy(), np.zeros(n); A = ax[own]; out = np.zeros((frames + 1, len(V), 3), np.float32)
            for f in range(frames + 1):
                for _ in range(4 if f else 0):
                    dt = 1 / FPS / 4; vel[:, 2] -= 9.81 * dt; vel = vel * np.maximum(0., 1 - drag * (1 + np.linalg.norm(vel, axis=1) * .02) * dt)[:, None]; pos = pos + vel * dt
                    if ground is not None: hit = pos[:, 2] < ground + .08 * big; pos[hit, 2] = (ground + .08 * big)[hit]; vel[hit] *= np.array([.6, .6, -.28]); spin[hit] *= .7
                    th = th + spin * dt * np.minimum(1., np.linalg.norm(vel, axis=1) / 1.5)
                co, si = np.cos(th)[own][:, None], np.sin(th)[own][:, None]; out[f] = pos[own] + V * co + np.cross(A, V) * si + A * (A * V).sum(1)[:, None] * (1 - co)
            return out
        me = bpy.data.meshes.new('fx_shards'); me.from_pydata((V + pos0[own]).tolist(), [], F.tolist())
        for q, (nm, rough, metal) in enumerate((('fx_metal', .55, .5), ('fx_wood', .8, 0.), ('fx_stone', .95, 0.))): mt = bpy.data.materials.new(nm); mt.use_nodes = True; b = next(x for x in mt.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*lin(colors[q]), 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; me.materials.append(mt)
        me.polygons.foreach_set('material_index', np.array(MI, np.int32)); s.o = bpy.data.objects.new('fx_shards', me); (c or bpy.context.scene.collection).objects.link(s.o); _fly(s.o, _pc2('shards', (tuple(place), n, size, mix, speed, up, ground, toward and tuple(toward), near, frames, spread, seed), paths), s.f0)
    def key(s, film, f):
        """call it every frame in apply"""
        film.hide([s.o], f, f < s.f0 - .001)

if __name__ == '__main__' and 'make' in sys.argv:
    for k_ in (KINDS if sys.argv[-1] == 'all' else sys.argv[-1].split(',')): make(k_)
