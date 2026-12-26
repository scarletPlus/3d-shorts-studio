# Open water: waves with foam, a boat that floats on them, its bow wave and wake, splashes and spray.
#
#   import sea as SEA
#   S_ = SEA.Sea(center=(20, 0), waves=.8, wind=6.)              # centre = the middle of the action: the water is finest there
#   S_.wake(boat, length=8., beam=2.6)                            # foam and bow wave that travel with an object built with its bow towards +X
#   z, pitch, roll = S_.lift(t, (x, y), yaw, 8., 2.6)             # how the waves carry a boat that long and wide
#   SPL = SEA.Splash('hit', speed=16.); SPL.put((x, y, 0), frame) # water thrown up; the same splash may be put down many times
#   def apply(f, st): S_.key(film, f, f / 30); SPL.key(film, f)
#
# Waves: waves=.2 a lake, .6 a coast in light wind, 1 open sea, 2 rough. The sky does half the work: water mirrors it, so choose a sky with a bright side.
import bpy, math
import numpy as np
from mathutils import Vector, Quaternion

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]

def _disc(name, center, reach, near, around=720, grow=1.0095):
    """round grid: rings `near` metres apart at the centre, wider and wider outside; the middle is closed with a fan of triangles"""
    R = []; r = near * 2
    while r < reach: R.append(r); r = max(r * grow, r + near)
    R = np.array(R); n, na = len(R), around; a = np.linspace(0, 2 * np.pi, na, endpoint=False)
    X = (R[:, None] * np.cos(a)).ravel(); Y = (R[:, None] * np.sin(a)).ravel()
    co = np.r_[np.stack([X, Y, 0 * X], 1), np.zeros((1, 3))].astype(np.float32)
    i = np.arange(n - 1)[:, None] * na; j = np.arange(na)[None]; k = (j + 1) % na
    quad = np.stack([i + j, i + na + j, i + na + k, i + k], -1).reshape(-1, 4); fan = np.stack([np.full(na, len(co) - 1), np.arange(na), (np.arange(na) + 1) % na], 1)
    me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set('co', co.ravel()); me.loops.add(quad.size + fan.size); me.loops.foreach_set('vertex_index', np.r_[quad.ravel(), fan.ravel()])
    me.polygons.add(len(quad) + na); me.polygons.foreach_set('loop_start', np.r_[np.arange(0, quad.size, 4), quad.size + np.arange(0, fan.size, 3)]); me.polygons.foreach_set('use_smooth', np.ones(len(quad) + na, bool))
    me.update(calc_edges=True); o = bpy.data.objects.new(name, me); o.location = (center[0], center[1], 0); return o

def _nodes(T):
    """short writers for shader nodes: nd(type, {input: value or socket}, attribute=...) and ma(op, a, b)"""
    def nd(t, ins={}, **attr):
        n = T.nodes.new(t)
        for a, v in attr.items(): setattr(n, a, v)
        for i, v in ins.items():
            if hasattr(v, 'node'): T.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v
        return n
    def ma(op, a, b=0., c=0., clamp=False): return nd('ShaderNodeMath', {0: a, 1: b, 2: c}, operation=op, use_clamp=clamp).outputs[0]
    def rng(x, a, b, c=0., d=1.): return nd('ShaderNodeMapRange', {0: x, 1: a, 2: b, 3: c, 4: d}).outputs[0]
    return nd, ma, rng

def water_mat(name='sea', deep='#0b2830', shallow='#27605e', foam='#dfe7e6', rough=.045):
    """Sea water: dark from above, lighter where light comes through a thin crest, foam in patches, small ripples that fade with distance."""
    m = bpy.data.materials.new(name); m.use_nodes = True; T = m.node_tree; b = next(n for n in T.nodes if n.type == 'BSDF_PRINCIPLED'); nd, ma, rng = _nodes(T); K = T.links.new
    b.inputs['IOR'].default_value = 1.333; pos = nd('ShaderNodeNewGeometry').outputs['Position']; dist = nd('ShaderNodeCameraData').outputs['View Distance']
    col = nd('ShaderNodeMix', data_type='RGBA'); col.inputs[6].default_value = (*lin(deep), 1); col.inputs[7].default_value = (*lin(shallow), 1); K(rng(nd('ShaderNodeSeparateXYZ', {0: pos}).outputs[2], -.5, 1.3), col.inputs[0])
    lace = nd('ShaderNodeTexNoise', {'Vector': pos, 'Scale': 1.9, 'Detail': 9., 'Roughness': .68}).outputs[0]; patch = nd('ShaderNodeTexNoise', {'Vector': pos, 'Scale': .035, 'Detail': 3.}).outputs[0]
    crest = ma('MULTIPLY', rng(nd('ShaderNodeAttribute', attribute_name='foam').outputs['Fac'], .02, .55), rng(lace, .44, .60)); f = ma('MULTIPLY', crest, rng(patch, .52, .66)); f.node.name = 'foam'          # foam only in patches: not one white dot on every wave
    out = nd('ShaderNodeMix', {0: f, 6: col.outputs[2]}, data_type='RGBA'); out.inputs[7].default_value = (*lin(foam), 1); K(out.outputs[2], b.inputs['Base Color'])
    K(nd('ShaderNodeMix', {0: f, 2: rng(dist, 30., 2500., rough, .34), 3: .8}).outputs[0], b.inputs['Roughness'])                                     # far waves are smaller than a pixel: they become roughness
    rip = nd('ShaderNodeTexNoise', {'Vector': nd('ShaderNodeMapping', {0: pos, 'Scale': (1., .45, 1.)}).outputs[0], 'Scale': 3.2, 'Detail': 6.}).outputs[0]
    K(nd('ShaderNodeBump', {'Strength': rng(dist, 5., 500., .35, .05), 'Distance': .10, 'Height': rip}).outputs[0], b.inputs['Normal']); return m

class Sea:
    """The surface of the water at z = 0, out to the horizon. key(film, f, t) every frame.
    waves: height (1 = open sea, crests about 1 m). wind: m/s, longer waves when stronger. direction: where they run, degrees. foam: more white with a higher number (-.4 none, -.18 some, .1 much)."""
    def __init__(s, center=(0., 0.), waves=1., wind=6., direction=25., foam=-.18, deep='#0b2830', shallow='#27605e', reach=9000., near=.06, detail=20, seed=3, c=None):
        s.o = _disc('sea', center, reach, near); (c or bpy.context.scene.collection).objects.link(s.o); s.center = np.array(center[:2], float); s.mat = water_mat(deep=deep, shallow=shallow); s.o.data.materials.append(s.mat); cam = bpy.context.scene.camera
        if cam: cam.data.clip_end = max(cam.data.clip_end, reach * 1.1)                                        # the camera has to see as far as the water goes
        s._arg = (waves, wind, direction, foam, detail, seed); s.m = s._ocean(s.o, True); s._probe = None; s._seen = {}
    def _ocean(s, ob, foam):
        """three wave patterns of different size on top of each other, so that nothing repeats"""
        waves, wind, direction, cover, detail, seed = s._arg; out = []
        for i, (size, k, chop) in enumerate(((260, .85, 1.1), (61, .34, 1.), (17, .11, .9))):
            m = ob.modifiers.new('ocean%d' % i, 'OCEAN'); m.geometry_mode = 'DISPLACE'; m.resolution = m.viewport_resolution = detail; m.spatial_size = size; m.size = 1.; m.wave_scale = k * waves; m.choppiness = chop
            m.wind_velocity = wind; m.wave_alignment = .35; m.wave_direction = math.radians(direction + 40 * i); m.random_seed = seed + 4 * i; m.wave_scale_min = .02; m.depth = 60.
            if foam and i == 0: m.use_foam = True; m.foam_layer_name = 'foam'; m.foam_coverage = cover
            out.append(m)
        return out
    @staticmethod
    def _time(i, t): return 3. + t * (1. + .15 * i)
    def key(s, film, f, t):
        """moves the waves: call it every frame in apply"""
        for i, m in enumerate(s.m): film.B.key(m, 'time', None, f, s._time(i, t))
    def lift(s, t, place, yaw=0., length=6., beam=2.):
        """How the waves carry something that long and wide at place (x, y): (height, pitch, roll), bow towards +X turned by yaw.
        boat.location = (x, y, z), rotation = lift_quat(yaw, pitch, roll). About 0.1 s per call: call it once per frame, not inside loops."""
        k = (round(t, 4), round(float(place[0]), 3), round(float(place[1]), 3), round(yaw, 4), length, beam)
        if k in s._seen: return s._seen[k]
        g = [(u, v) for u in (-1., -.5, 0., .5, 1.) for v in (-1., 0., 1.)]
        if s._probe is None:                                          # the same waves on a mesh of 15 points in a scene of its own: the big sea is not worked out again
            sc = bpy.data.scenes.new('sea_probe'); me = bpy.data.meshes.new('probe'); me.from_pydata([(u, v, 0) for u, v in g], [], []); o = bpy.data.objects.new('sea_probe', me); sc.collection.objects.link(o); s._probe = (sc, o, s._ocean(o, False))
        sc, o, M = s._probe; c, n = math.cos(yaw), math.sin(yaw); U = np.array([(u * length * .42, v * beam * .4) for u, v in g])
        P = np.stack([U[:, 0] * c - U[:, 1] * n + place[0] - s.center[0], U[:, 0] * n + U[:, 1] * c + place[1] - s.center[1], np.zeros(len(U))], 1); o.data.vertices.foreach_set('co', P.astype(np.float32).ravel()); o.data.update()
        for i, m in enumerate(M): m.time = s._time(i, t)
        vl = sc.view_layers[0]; vl.update(); me = o.evaluated_get(vl.depsgraph).data; q = np.empty(len(P) * 3, np.float32); me.vertices.foreach_get('co', q); z = q.reshape(-1, 3)[:, 2]
        a, b, h = np.linalg.lstsq(np.c_[U, np.ones(len(U))], z, rcond=None)[0]; s._seen[k] = out = (float(h), -math.atan(a), math.atan(b)); return out
    def wake(s, boat, length, beam, speed=7., foam=1., wave=1.):
        """Bow wave, V of foam and the white road behind a boat that moves. boat: any object with the bow towards +X and its middle at the waterline; the wake hangs on it, so it follows every turn.
        The road behind it is straight: for a boat that turns sharply show the front half. wave: how much the hull lifts the water."""
        L, B = float(length), float(beam); x0, x1, y1 = -8. * L, .75 * L, 1.6 * L; nx, ny = 1400, 512; X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(-y1, y1, ny)); A = np.abs(Y); r = np.random.default_rng(4)
        gs = lambda v, w: np.exp(-(v / w) ** 2); u = np.clip((L / 2 - X) / L, 0, 1); hb = B / 2 * np.where((u > 0) & (u < 1), np.minimum(1., np.sin(np.minimum(u / .45, 1) * np.pi / 2) ** .8) * (1 - .15 * np.clip((u - .6) / .4, 0, 1)), 0.); on = np.abs(X) < L / 2
        d = np.where(on, A - hb, np.where(X > 0, np.hypot(X - L / 2, Y), np.hypot(X + L / 2, np.maximum(A - B * .4, 0)))); b = L / 2 - X; aft = np.maximum(-X - L / 2, 0); go = np.clip(b / (.03 * L), 0, 1); bp = np.maximum(b, 0)
        wob = np.convolve(r.normal(size=nx + 200), np.hanning(101) / 7., 'same')[100:-100][None] * .06 * B; arm = B * .10 + bp * math.tan(math.radians(13.)) + wob * np.clip(bp / L, 0, 2)
        cr = go * gs(A - hb * np.clip(1 - bp / (.3 * L), 0, 1) - arm, .10 * B + .022 * bp) * np.exp(-bp / (1.7 * L)); lee = go * (A < arm + hb * .2) * np.clip(1.2 - d / (.8 * B), 0, 1) * np.exp(-np.maximum(b - .1 * L, 0) / (1.4 * L)) * .6
        rim = np.where(on, np.exp(-np.maximum(d, 0) / (.07 * B + .012 * bp)), 0) * .7; w = .40 * B + .055 * aft; road = (aft > 0) * (np.clip((w - A) / (.14 * B + .02 * aft), 0, 1) * .95 * np.exp(-aft / (3.6 * L)) + .35 * gs(A - w, .12 * B + .01 * aft) * np.exp(-aft / (5. * L)))
        side = (aft > 0) * gs(A - .38 * B - aft * math.tan(math.radians(15)), .08 * B + .03 * aft) * np.exp(-aft / (1.3 * L)) * .8; F = np.clip(np.maximum.reduce([cr * 1.05, lee, rim, road, side]), 0, 1) * np.clip((X - x0) / (1.5 * L), 0, 1)
        hw = .035 * L ** .7 * min(1.6, max(.3, speed / (2.2 * L ** .5))) * wave; prof = np.interp(X / L, [-1.1, -.8, -.62, -.54, -.47, -.4, 0, .3, .43, .5, .56], [0, .2, .8, .5, -.45, -.25, -.1, .05, 1., .8, 0]); H = prof * np.exp(-np.maximum(d, 0) / (.8 * B)) + 1.15 * cr + .4 * side
        H = np.where(d < -.04 * B, -.3 * B / hw, H * np.clip((X - x0) / L, 0, 1) * np.clip((y1 - A) / (.4 * L), 0, 1))                    # the hull presses the water down: no sea inside the boat
        def blur(a, n):
            for ax in (0, 1):
                for _ in range(n): a = (np.roll(a, 1, ax) + 2 * a + np.roll(a, -1, ax)) / 4
            return a
        F, H = blur(F, 3), blur(H, 2); top = max(1e-6, float(np.abs(H).max())); im = bpy.data.images.new('wake', nx, ny, float_buffer=True, is_data=True); px = np.ones((ny, nx, 4), np.float32); px[..., 0] = F; px[..., 1] = px[..., 2] = 0; im.pixels.foreach_set(px.ravel()); im.pack()
        E = bpy.data.objects.new('wake_box', None); bpy.context.scene.collection.objects.link(E); E.parent = boat; E.location = ((x0 + x1) / 2, 0, 0); E.scale = ((x1 - x0) / 2, y1, 1.); E.hide_render = True          # its box is the picture: -1..1
        # the foam: the map says how much, two noises tear it open; the noise stays where the water is, the map travels
        T = s.mat.node_tree; nd, ma, rng = _nodes(T); K = T.links.new; pos = nd('ShaderNodeNewGeometry').outputs['Position']; uv = nd('ShaderNodeMapping', {0: nd('ShaderNodeTexCoord', object=E).outputs['Object'], 1: (.5, .5, 0), 3: (.5, .5, 1)}).outputs[0]
        t = nd('ShaderNodeTexImage', {0: uv}, extension='CLIP', image=im); a = nd('ShaderNodeSeparateColor', {0: t.outputs[0]}).outputs[0]; k = 4.4 / max(1.5, B); n1 = nd('ShaderNodeTexNoise', {'Vector': pos, 'Scale': .55 * k, 'Detail': 9., 'Roughness': .66, 'Distortion': .6}).outputs[0]; n2 = nd('ShaderNodeTexVoronoi', {'Vector': pos, 'Scale': 1.5 * k}, feature='SMOOTH_F1').outputs[0]
        n = ma('ADD', rng(n1, .3, .7), ma('MULTIPLY', n2, .35)); th = ma('SUBTRACT', 1.15, ma('MULTIPLY', a, .95 * foam)); f = nd('ShaderNodeMapRange', {0: n, 1: ma('SUBTRACT', th, .10), 2: ma('ADD', th, .30)}).outputs[0]; f = ma('MULTIPLY', f, ma('GREATER_THAN', a, .04))
        old = T.nodes['foam']; to = [l.to_socket for l in old.outputs[0].links]; mx = ma('MAXIMUM', f, old.outputs[0]); [K(mx, q) for q in to if q.node is not mx.node]; old.name = 'foam_below'; mx.node.name = 'foam'
        # the wave the hull makes: pushes the points of the sea up and down
        hi = bpy.data.images.new('wake_h', nx, ny, float_buffer=True, is_data=True); px[..., :3] = (H / top * .5 + .5)[..., None]; hi.pixels.foreach_set(px.ravel()); hi.pack(); tx = bpy.data.textures.new('wake_h', 'IMAGE'); tx.image = hi; tx.extension = 'EXTEND'
        md = s.o.modifiers.new('hull', 'DISPLACE'); md.texture = tx; md.texture_coords = 'OBJECT'; md.texture_coords_object = E; md.direction = 'Z'; md.mid_level = .5; md.strength = 2 * top * hw; s.o.modifiers.move(len(s.o.modifiers) - 1, 0); return E

def lift_quat(yaw, pitch=0., roll=0.):
    """rotation of a boat with its bow towards +X from what lift() returns"""
    return Quaternion((0, 0, 1), yaw) @ Quaternion((0, 1, 0), pitch) @ Quaternion((1, 0, 0), roll)

# ---------------- drops ----------------
def _points(name, P, R, mat, voxel=None, dens=1.):
    """points with their own radius, drawn as tiny balls; with voxel = metres they become one soft cloud instead, dens = how thick this one is"""
    me = bpy.data.meshes.new(name); me.vertices.add(len(P)); me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel()); me.attributes.new('rad', 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(R, np.float32)); me.attributes.new('thick', 'FLOAT', 'POINT').data.foreach_set('value', np.full(len(P), dens, np.float32)); me.update(); o = bpy.data.objects.new(name, me)
    gn = 'points_%s_%s' % (mat.name, voxel or ''); G = bpy.data.node_groups.get(gn); mod = o.modifiers.new('points', 'NODES')
    if G is None:
        G = bpy.data.node_groups.new(gn, 'GeometryNodeTree'); [G.interface.new_socket('Geometry', in_out=q, socket_type='NodeSocketGeometry') for q in ('INPUT', 'OUTPUT')]; N, L = G.nodes, G.links.new
        gi, go, mp, at, sm = (N.new(q) for q in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeMeshToPoints', 'GeometryNodeInputNamedAttribute', 'GeometryNodeSetMaterial')); at.data_type = 'FLOAT'; at.inputs[0].default_value = 'rad'; sm.inputs['Material'].default_value = mat; L(gi.outputs[0], mp.inputs['Mesh']); L(at.outputs[0], mp.inputs['Radius']); last = mp
        if voxel:
            last = N.new('GeometryNodePointsToVolume'); L(mp.outputs[0], last.inputs['Points']); L(at.outputs[0], last.inputs['Radius'])
            th, pick = N.new('GeometryNodeInputNamedAttribute'), N.new('GeometryNodeSampleIndex'); th.data_type = pick.data_type = 'FLOAT'; th.inputs[0].default_value = 'thick'; L(gi.outputs[0], pick.inputs['Geometry']); L(th.outputs[0], pick.inputs['Value']); L(pick.outputs[0], last.inputs['Density'])
            for q in last.inputs:
                if q.name == 'Voxel Size': q.default_value = voxel
                if q.name == 'Resolution Mode': q.default_value = 'Size'
        L(last.outputs[0], sm.inputs[0]); L(sm.outputs[0], go.inputs[0])
    mod.node_group = G; return o

def _drop_mat():
    m = bpy.data.materials.get('kit_drops')
    if m is None: m = bpy.data.materials.new('kit_drops'); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (.86, .90, .91, 1); b.inputs['Roughness'].default_value = .5; b.inputs['Transmission Weight'].default_value = .25; b.inputs['IOR'].default_value = 1.2
    return m

def cloud_mat(name, color, density=1., grain=2.6, lo=.40, hi=.62, aniso=.4, own=.1):
    """material for a cloud made of points: noise tears it into lumps. grain: lumps per metre; lo, hi: a narrow gap gives hard billows, a wide one soft haze.
    own: a little light of its own, in place of the light that bounces about inside real spray (without it thick white water looks grey). Its node 'k' (0..1) fades it."""
    m = bpy.data.materials.new(name); m.use_nodes = True; T = m.node_tree; T.nodes.clear(); nd, ma, rng = _nodes(T); no = nd('ShaderNodeTexNoise', {'Vector': nd('ShaderNodeTexCoord').outputs['Object'], 'Scale': grain, 'Detail': 6., 'Roughness': .62}).outputs[0]; k = nd('ShaderNodeValue'); k.name = 'k'; k.outputs[0].default_value = 1.
    d = ma('MULTIPLY', ma('MULTIPLY', nd('ShaderNodeAttribute', attribute_name='density').outputs['Fac'], rng(no, lo, hi, 0., 2.)), ma('MULTIPLY', k.outputs[0], density)); v = nd('ShaderNodeVolumePrincipled', {'Density': d, 'Color': (*lin(color), 1), 'Anisotropy': aniso, 'Density Attribute': '', 'Emission Color': (*[q * own for q in lin(color)], 1), 'Emission Strength': d}); T.links.new(v.outputs[0], nd('ShaderNodeOutputMaterial').inputs['Volume']); return m

class Splash:
    """Water thrown up by something that hits it: torn fingers of fine drops and a soft mist, one drawing per frame. put() it as often as you like, key(film, f) every frame.
    speed: m/s of the fastest drops (16 = about 8 m high). open: how far it leans outward in degrees (12 a tall column, 34 a crown, 60 flat). push: (x, y) m/s of the thing that hit, the water flies on with it.
    drops: 40000 for a splash far away, 200000 close to the lens. mist: 1.15 against a dark background, .2 with the sun behind it."""
    def __init__(s, name, speed=16., open=34., push=(0., 0.), amount=.5, frames=26, drops=120000, mist=1.15, seed=1, c=None):
        r = np.random.default_rng(seed); s.c = c or bpy.context.scene.collection; s.g = []; s.puts = []; nf = 34; fa = r.uniform(0, 2 * np.pi, nf); fe = np.radians(90 - np.abs(r.normal(open * .55, open * .45, nf))); fv = speed * r.uniform(.45, 1., nf); n = int(drops * amount); size = max(.6, speed / 16.); MM = cloud_mat(name + '_mist', '#f8fafb', mist / size, 2.6 / size, .40, .62, .45)
        f = r.integers(0, nf, n); u = r.random(n) ** .7; az = fa[f] + r.normal(0, .05 + .16 * u, n); el = fe[f] + r.normal(0, .03 + .07 * u, n); v = fv[f] * (.12 + .88 * u) * r.uniform(.93, 1.05, n); px = r.uniform(.45, .8, nf)[f] + r.normal(0, .06, n)          # each finger: drops along its length, wider and finer to the tip
        V = np.stack([np.cos(el) * np.cos(az) * v + push[0] * px, np.cos(el) * np.sin(az) * v + push[1] * px, np.sin(el) * v], 1); base = r.normal(0, .10 * size, (n, 3)); rad = (.0022 + .013 * r.random(n) ** 7) * size ** .5
        m = int(2600 * amount); fm = r.integers(0, nf, m); um = r.random(m) ** 1.1; vm = fv[fm] * (.1 + .72 * um); W = np.stack([np.cos(fe[fm]) * np.cos(fa[fm]) * vm + push[0] * .6, np.cos(fe[fm]) * np.sin(fa[fm]) * vm + push[1] * .6, np.sin(fe[fm]) * vm], 1); bm = r.normal(0, .15 * size, (m, 3)); r1, r2 = r.random(m), r.random(m)
        for i in range(frames):
            age = .03 + i / 30.; P, R = [], []; dr = 1. / (1. + .7 * age)
            for j in range(4): a = age - j * .0036; p = base + V * a * dr; p[:, 2] -= 4.9 * a * a; q = p[:, 2] > -.25; P.append(p[q]); R.append((rad * (1 - .12 * j))[q])          # four balls behind each other: a short streak
            p = bm + W * age * dr; p[:, 2] -= 4.9 * age * age * .7; q = p[:, 2] > -.1; fade = min(1., (frames - i) / 8.)
            s.g.append([_points('%s_%02d' % (name, i), np.concatenate(P), np.concatenate(R), _drop_mat()), _points('%s_m%02d' % (name, i), p[q], ((.08 + .30 * age * r1 + .08 * r2) * (1.25 - .7 * um) * min(1., .22 + 2.2 * age) * size)[q], MM, round(.08 * size, 3), fade / (1 + (age / .45) ** 1.6))])
    def put(s, place, frame, yaw=0., size=1.):
        """a splash at place that starts at this frame (frame = int(t * 30))"""
        L = []
        for pair in s.g:
            q = []
            for o in pair: k = o.copy(); k.hide_viewport = True; s.c.objects.link(k); k.location = place; k.rotation_euler = (0, 0, yaw); k.scale = (size,) * 3; q.append(k)
            L.append(q)
        s.puts.append((int(round(frame)), L)); return s
    def key(s, film, f):
        """shows the right drops for this frame: call it every frame in apply"""
        for f0, L in s.puts:
            for i, q in enumerate(L): film.hide(q, f, not (f0 + i - .5 <= f < f0 + i + .5))
