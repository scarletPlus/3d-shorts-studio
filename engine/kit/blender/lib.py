# Shared pieces for outdoor sets: models, materials, volumes, light tracers, grass, haze.
#   models: model()/split() import a glTF once into a hidden collection, inst() places copies (collection instances)
#   volumes: plume() smoke columns, mist() valley fog, Blast (fireball + smoke + dust + debris + light), Tracers
import bpy, bmesh, os, math, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler

ASSETS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'assets')).replace('\\', '/')   # <repo>/assets
MOD = ASSETS + '/models'
FPS = 30

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
def rgba(h): return (*lin(h), 1.)
cl = lambda x, a=0., b=1.: max(a, min(b, x))
def seg(t, a, b): return cl((t - a) / (b - a)) if b > a else float(t >= a)
def ss(x): x = cl(x); return x * x * (3 - 2 * x)

def coll(name, parent=None):
    c = bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c); return c
def _layer(c, root=None):
    root = root or bpy.context.view_layer.layer_collection
    if root.collection == c: return root
    for ch in root.children:
        r = _layer(c, ch)
        if r: return r

def mw(o):
    """world matrix from the parent chain (objects in the excluded model library have stale matrix_world)"""
    m = o.matrix_basis.copy(); p = o
    while p.parent is not None:
        m = p.parent.matrix_basis @ p.matrix_parent_inverse @ m; p = p.parent
    return m

# ---------------- models ----------------
_LIB = None
def _lib():
    global _LIB
    if _LIB is None: _LIB = coll('_models')
    return _LIB

def _import_flat(path):
    """import a glTF and flatten it: every mesh keeps its world transform with no parent; everything else is removed."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path, import_shading='NORMALS')
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    meshes = [o for o in new if o.type == 'MESH']
    mws = {o: o.matrix_world.copy() for o in meshes}
    for o in meshes: o.parent = None; o.matrix_world = mws[o]
    for o in new:
        if o.type != 'MESH': bpy.data.objects.remove(o, do_unlink=True)
    for o in meshes:
        for m in o.data.materials:
            if m is None: continue
            m.use_backface_culling = False
            try: m.surface_render_method = 'DITHERED'
            except Exception: pass
    return meshes

def _bbox(obs):
    lo = Vector((1e18,) * 3); hi = Vector((-1e18,) * 3)
    for o in obs:
        M_ = mw(o)
        for v in o.data.vertices:
            w = M_ @ v.co; lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    return lo, hi

def _pack(key, obs, size=None, by='max', fwd=None, anchor='ground', tilt=(0, 0, 0)):
    """put meshes in their own collection under one root, normalised: nose to +X (fwd='-Y'|'+Y'|'-X'|'+X'),
    scaled so the bbox's `by` dimension ('max'|'x'|'y'|'z') is `size` metres, anchored 'ground' (bottom centre) or 'center'."""
    c = bpy.data.collections.new('M_' + key); _lib().children.link(c)
    root = bpy.data.objects.new('R_' + key, None); c.objects.link(root)
    for o in obs:
        for uc in list(o.users_collection): uc.objects.unlink(o)
        c.objects.link(o); o.parent = root; o.matrix_parent_inverse = Matrix.Identity(4)
    rot = {'-Y': math.pi / 2, '+Y': -math.pi / 2, '+X': 0., '-X': math.pi, None: 0.}[fwd]
    root.rotation_euler = (tilt[0], tilt[1], tilt[2] + rot); bpy.context.view_layer.update()
    lo, hi = _bbox(obs); d = hi - lo
    k = 1. if size is None else size / {'max': max(d), 'x': d.x, 'y': d.y, 'z': d.z}[by]
    root.scale = (k, k, k); bpy.context.view_layer.update()
    lo, hi = _bbox(obs); ctr = (lo + hi) / 2
    root.location = -Vector((ctr.x, ctr.y, lo.z if anchor == 'ground' else ctr.z))
    bpy.context.view_layer.update()
    c['size'] = list((hi - lo)); return c

def model(key, rel, size=None, by='max', fwd=None, anchor='ground', keep=None, drop=None, tilt=(0, 0, 0)):
    if key in _MODELS: return _MODELS[key]
    p = rel if os.path.isabs(rel) else os.path.join(MOD, rel)
    if os.path.isdir(p): p = os.path.join(p, next(f for f in os.listdir(p) if f.endswith(('.gltf', '.glb'))))
    obs = _import_flat(p)
    if keep:
        gone = [o for o in obs if not any(k in o.name for k in keep)]; obs = [o for o in obs if o not in gone]
        for o in gone: bpy.data.objects.remove(o, do_unlink=True)
    if drop:
        gone = [o for o in obs if any(k in o.name for k in drop)]; obs = [o for o in obs if o not in gone]
        for o in gone: bpy.data.objects.remove(o, do_unlink=True)
    c = _pack(key, obs, size, by, fwd, anchor, tilt); _MODELS[key] = c
    _hide_lib(); return c
_MODELS = {}

def split(key, rel, groups, size=None, by='max', anchor='ground'):
    """one pack, several models: groups = {name: ([substrings], size or None)} -> {name: collection}"""
    p = os.path.join(MOD, rel); p = os.path.join(p, next(f for f in os.listdir(p) if f.endswith(('.gltf', '.glb'))))
    obs = _import_flat(p); out = {}
    for g, (subs, sz) in groups.items():
        mine = [o for o in obs if any(s in o.name for s in subs)]
        if not mine: print('split: no objects for', g); continue
        out[g] = _pack(key + '_' + g, mine, sz if sz is not None else size, by, None, anchor); _MODELS[key + '_' + g] = out[g]
        obs = [o for o in obs if o not in mine]
    for o in obs: bpy.data.objects.remove(o, do_unlink=True)
    _hide_lib(); return out

def _hide_lib():
    lc = _layer(_lib())
    if lc: lc.exclude = True

def inst(c, loc=(0, 0, 0), rot=(0, 0, 0), scale=1., name=None, into=None):
    e = bpy.data.objects.new(name or ('I_' + c.name), None); e.instance_type = 'COLLECTION'; e.instance_collection = c
    (into or bpy.context.scene.collection).objects.link(e)
    e.location = loc; e.rotation_euler = rot; e.scale = (scale,) * 3 if not hasattr(scale, '__len__') else scale
    return e

def recolor(c, fn):
    """fn(material) -> None, for every material in a model collection (copies are shared by all instances)"""
    seen = set()
    for o in c.all_objects:
        if o.type != 'MESH': continue
        for m in o.data.materials:
            if m and m.name not in seen: seen.add(m.name); fn(m)

def bsdf(m): return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)

# ---------------- materials ----------------
def _nm(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    return m
def mat(name, color, rough=.6, metal=0., emit=None, estr=0., alpha=1.):
    m = _nm(name); b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = rgba(color); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit: b.inputs['Emission Color'].default_value = rgba(emit); b.inputs['Emission Strength'].default_value = estr
    if alpha < 1: b.inputs['Alpha'].default_value = alpha
    return m
def emit_mat(name, color, k):
    m = _nm(name); nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.name = 'em'; e.inputs[0].default_value = rgba(color); e.inputs[1].default_value = k
    o = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o.inputs[0]); return m
def tex_mat(name, tex_set, scale=1., tint=None, rough_mul=1., bump=1., coord='Object'):
    """Poly Haven / ambientCG set in assets/textures/<set>/{color,rough,normal}.jpg, box-projected"""
    m = _nm(name); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale,) * 3
    L.new(tc.outputs[coord], mp.inputs['Vector'])
    def img(fn, nc=False):
        n = N.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(os.path.join(ASSETS, 'textures', tex_set, fn), check_existing=True)
        n.projection = 'BOX'; n.projection_blend = .3
        if nc: n.image.colorspace_settings.name = 'Non-Color'
        L.new(mp.outputs['Vector'], n.inputs['Vector']); return n
    col = img('color.jpg').outputs['Color']
    if tint:
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.
        L.new(col, mx.inputs['A']); mx.inputs['B'].default_value = rgba(tint); col = mx.outputs['Result']
    L.new(col, b.inputs['Base Color'])
    r = img('rough.jpg', True); rm = N.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'; rm.inputs[1].default_value = rough_mul
    L.new(r.outputs['Color'], rm.inputs[0]); L.new(rm.outputs[0], b.inputs['Roughness'])
    nm = N.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = bump
    L.new(img('normal.jpg', True).outputs['Color'], nm.inputs['Color']); L.new(nm.outputs['Normal'], b.inputs['Normal'])
    return m

def drive(sock, expr):
    d = sock.driver_add('default_value').driver; d.expression = expr

# ---------------- volumes ----------------
def _vol_base(name):
    m = _nm(name); nt = m.node_tree; nt.nodes.clear(); return m, nt, nt.nodes, nt.links
def _math(N, L, op, a, b=None, v=None):
    n = N.new('ShaderNodeMath'); n.operation = op
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: L.new(x, n.inputs[i])
    return n.outputs[0]
def _val(N, name, v):
    n = N.new('ShaderNodeValue'); n.name = name; n.outputs[0].default_value = v; return n.outputs[0]

def plume(name, base, height=120., r0=1.5, r1=22., color='#9a958c', density=.25, rise=2.2, lean=(0., 0.), scale=.06, c=None, emit_base=0., warm='#ffb070', thr=(.42, .72)):
    """a smoke column from `base`: a cylinder of radius r1 holding a volume that widens from r0 to r1 and leans downwind
    (lean = metres of x/y drift at the top, growing with height^1.6). Node 'k' (0..1) = how much smoke there is."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=1., depth=1., location=(0, 0, 0))
    o = bpy.context.object; o.name = name
    o.data.transform(Matrix.Translation((0, 0, .5)))
    o.scale = (r1 + abs(lean[0]), r1 + abs(lean[1]), height); o.location = Vector(base)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    me = o.data
    for v in me.vertices:                                   # shift the top so the bounding box holds the lean
        z = max(0., v.co.z / height); v.co.x += lean[0] * z ** 1.6; v.co.y += lean[1] * z ** 1.6
    if c:
        for uc in list(o.users_collection): uc.objects.unlink(o)
        c.objects.link(o)
    m, nt, N, L = _vol_base(name)
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sep.inputs[0])
    zn = _math(N, L, 'DIVIDE', sep.outputs['Z'], height)                        # 0..1 up the column
    zl = _math(N, L, 'POWER', _math(N, L, 'MAXIMUM', zn, 0.), 1.6)
    dx = _math(N, L, 'SUBTRACT', sep.outputs['X'], _math(N, L, 'MULTIPLY', zl, lean[0]))
    dy = _math(N, L, 'SUBTRACT', sep.outputs['Y'], _math(N, L, 'MULTIPLY', zl, lean[1]))
    rr = _math(N, L, 'SQRT', _math(N, L, 'ADD', _math(N, L, 'MULTIPLY', dx, dx), _math(N, L, 'MULTIPLY', dy, dy)))
    rz = _math(N, L, 'ADD', r0, _math(N, L, 'MULTIPLY', _math(N, L, 'POWER', zn, .7), r1 - r0))
    rad = _math(N, L, 'DIVIDE', rr, rz)
    fall = N.new('ShaderNodeMapRange'); fall.inputs[1].default_value = .35; fall.inputs[2].default_value = 1.; fall.inputs[3].default_value = 1.; fall.inputs[4].default_value = 0.
    L.new(rad, fall.inputs[0])
    top = N.new('ShaderNodeMapRange'); top.inputs[1].default_value = .55; top.inputs[2].default_value = 1.; top.inputs[3].default_value = 1.; top.inputs[4].default_value = 0.
    L.new(zn, top.inputs[0])
    # noise advected upward: sample at (x, y, z - rise*t), 4D for churn
    t = N.new('ShaderNodeValue'); t.name = 'time'; drive(t.outputs[0], 'frame / 30')
    adv = N.new('ShaderNodeCombineXYZ'); L.new(dx, adv.inputs[0]); L.new(dy, adv.inputs[1])
    L.new(_math(N, L, 'SUBTRACT', sep.outputs['Z'], _math(N, L, 'MULTIPLY', t.outputs[0], rise)), adv.inputs[2])
    sc_ = N.new('ShaderNodeVectorMath'); sc_.operation = 'SCALE'; sc_.inputs['Scale'].default_value = scale; L.new(adv.outputs[0], sc_.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'; nz.inputs['Scale'].default_value = 1.; nz.inputs['Detail'].default_value = 8.; nz.inputs['Roughness'].default_value = .64
    L.new(sc_.outputs[0], nz.inputs['Vector']); L.new(_math(N, L, 'MULTIPLY', t.outputs[0], .15), nz.inputs['W'])
    cr = N.new('ShaderNodeMapRange'); cr.inputs[1].default_value = thr[0]; cr.inputs[2].default_value = thr[1]; L.new(nz.outputs['Fac'], cr.inputs[0])
    # billowing edges: the noise pushes the column's radius in and out
    L.new(_math(N, L, 'SUBTRACT', rad, _math(N, L, 'MULTIPLY', _math(N, L, 'SUBTRACT', nz.outputs['Fac'], .5), .9)), fall.inputs[0])
    d = _math(N, L, 'MULTIPLY', _math(N, L, 'MULTIPLY', fall.outputs[0], top.outputs[0]), cr.outputs[0])
    k = N.new('ShaderNodeValue'); k.name = 'k'; k.outputs[0].default_value = 1.
    # the column rises: k also cuts it off above k*height (so it can grow from the ground)
    grow = N.new('ShaderNodeMapRange'); L.new(zn, grow.inputs[0]); L.new(k.outputs[0], grow.inputs[2])
    grow.inputs[1].default_value = -.05; grow.inputs[3].default_value = 1.; grow.inputs[4].default_value = 0.
    d = _math(N, L, 'MULTIPLY', d, grow.outputs[0])
    d = _math(N, L, 'MULTIPLY', d, _math(N, L, 'MULTIPLY', k.outputs[0], density))
    pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = rgba(color); pv.inputs['Anisotropy'].default_value = .35
    L.new(d, pv.inputs['Density'])
    if emit_base:
        ew = N.new('ShaderNodeMapRange'); L.new(zn, ew.inputs[0]); ew.inputs[1].default_value = 0.; ew.inputs[2].default_value = .08; ew.inputs[3].default_value = emit_base; ew.inputs[4].default_value = 0.
        pv.inputs['Emission Color'].default_value = rgba(warm); L.new(_math(N, L, 'MULTIPLY', ew.outputs[0], d), pv.inputs['Emission Strength'])
    out = N.new('ShaderNodeOutputMaterial'); L.new(pv.outputs[0], out.inputs['Volume'])
    o.data.materials.append(m); return o

def mist(name, box, top, band=40., density=.02, scale=.004, color='#dfe6ea', drift=(1.5, .4), c=None, floor=None, holes=.45):
    """valley fog: a box volume, dense below world height `top`, fading over `band` metres above it, broken up by noise.
    box = (x0, x1, y0, y1, z0, z1). Node 'k' scales it."""
    x0, x1, y0, y1, z0, z1 = box
    bpy.ops.mesh.primitive_cube_add(size=1., location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)); o = bpy.context.object; o.name = name
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    if c:
        for uc in list(o.users_collection): uc.objects.unlink(o)
        c.objects.link(o)
    m, nt, N, L = _vol_base(name)
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ')
    wp = N.new('ShaderNodeNewGeometry'); L.new(wp.outputs['Position'], sep.inputs[0])
    hz = N.new('ShaderNodeMapRange'); L.new(sep.outputs['Z'], hz.inputs[0]); hz.inputs[1].default_value = top - band * .3; hz.inputs[2].default_value = top + band
    hz.inputs[3].default_value = 1.; hz.inputs[4].default_value = 0.; hz.interpolation_type = 'SMOOTHSTEP'
    t = N.new('ShaderNodeValue'); t.name = 'time'; drive(t.outputs[0], 'frame / 30')
    off = N.new('ShaderNodeCombineXYZ'); L.new(_math(N, L, 'MULTIPLY', t.outputs[0], -drift[0]), off.inputs[0]); L.new(_math(N, L, 'MULTIPLY', t.outputs[0], -drift[1]), off.inputs[1])
    va = N.new('ShaderNodeVectorMath'); va.operation = 'ADD'; L.new(wp.outputs['Position'], va.inputs[0]); L.new(off.outputs[0], va.inputs[1])
    vs = N.new('ShaderNodeVectorMath'); vs.operation = 'MULTIPLY'; vs.inputs[1].default_value = (scale, scale, scale * 3.); L.new(va.outputs[0], vs.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'; nz.inputs['Scale'].default_value = 1.; nz.inputs['Detail'].default_value = 5.; nz.inputs['Roughness'].default_value = .55
    L.new(vs.outputs[0], nz.inputs['Vector']); L.new(_math(N, L, 'MULTIPLY', t.outputs[0], .02), nz.inputs['W'])
    cr = N.new('ShaderNodeMapRange'); cr.inputs[1].default_value = holes; cr.inputs[2].default_value = holes + .25; L.new(nz.outputs['Fac'], cr.inputs[0])
    d = _math(N, L, 'MULTIPLY', hz.outputs[0], cr.outputs[0])
    if floor is not None:                                   # never below this height (keeps it off a cut-open block etc.)
        fl = N.new('ShaderNodeMapRange'); L.new(sep.outputs['Z'], fl.inputs[0]); fl.inputs[1].default_value = floor; fl.inputs[2].default_value = floor + 1.5
        d = _math(N, L, 'MULTIPLY', d, fl.outputs[0])
    k = N.new('ShaderNodeValue'); k.name = 'k'; k.outputs[0].default_value = 1.
    d = _math(N, L, 'MULTIPLY', d, _math(N, L, 'MULTIPLY', k.outputs[0], density))
    pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = rgba(color); pv.inputs['Anisotropy'].default_value = .55
    L.new(d, pv.inputs['Density'])
    out = N.new('ShaderNodeOutputMaterial'); L.new(pv.outputs[0], out.inputs['Volume'])
    o.data.materials.append(m); return o

def haze(sc, density=.00006, color='#c9d3dc', aniso=.5):
    """aerial perspective: a thin world volume"""
    nt = sc.world.node_tree; N = nt.nodes; L = nt.links
    pv = N.new("ShaderNodeVolumePrincipled"); pv.name = "haze"; pv.inputs["Color"].default_value = rgba(color); pv.inputs["Density"].default_value = density; pv.inputs["Anisotropy"].default_value = aniso
    out = next(n for n in N if n.type == 'OUTPUT_WORLD'); L.new(pv.outputs[0], out.inputs['Volume']); return pv

# ---------------- explosions ----------------
def _fire_mat(name, smoke='#2b2724', seed=0., rough=False):
    """volume for a fireball: node 'age' 0..1 (0 = white-hot flash, 1 = cold smoke); object coords, radius 1.
    rough: ragged, billowing edges, hot pockets inside dark smoke, orange not peach (the smooth version read as gumdrops)"""
    if rough: smoke = '#211d1a'
    m, nt, N, L = _vol_base(name)
    tc = N.new('ShaderNodeTexCoord'); vl = N.new('ShaderNodeVectorMath'); vl.operation = 'LENGTH'; L.new(tc.outputs['Object'], vl.inputs[0])
    t = N.new('ShaderNodeValue'); t.name = 'time'; drive(t.outputs[0], 'frame / 30')
    nz = N.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'; nz.inputs['Scale'].default_value = 2.6 if rough else 3.4
    nz.inputs['Detail'].default_value = 12. if rough else 8.; nz.inputs['Roughness'].default_value = .7 if rough else .62
    if rough: nz.inputs['Distortion'].default_value = .5
    L.new(tc.outputs['Object'], nz.inputs['Vector']); L.new(_math(N, L, 'ADD', _math(N, L, 'MULTIPLY', t.outputs[0], .9 if rough else .5), seed), nz.inputs['W'])
    # radius pushed by noise: a cauliflower edge
    rr = _math(N, L, 'SUBTRACT', vl.outputs['Value'], _math(N, L, 'MULTIPLY', _math(N, L, 'SUBTRACT', nz.outputs['Fac'], .5), 1.8 if rough else 1.15))
    edge = N.new('ShaderNodeMapRange'); L.new(rr, edge.inputs[0]); edge.inputs[1].default_value = .45 if rough else .55; edge.inputs[2].default_value = .85 if rough else .9
    edge.inputs[3].default_value = 1.; edge.inputs[4].default_value = 0.
    age = N.new('ShaderNodeValue'); age.name = 'age'; age.outputs[0].default_value = 0.
    # heat: strongest early and in the core
    core = N.new('ShaderNodeMapRange'); L.new(rr, core.inputs[0]); core.inputs[1].default_value = .0; core.inputs[2].default_value = 1.; core.inputs[3].default_value = 1.; core.inputs[4].default_value = 0.
    heat_t = N.new('ShaderNodeMapRange'); L.new(age.outputs[0], heat_t.inputs[0]); heat_t.inputs[1].default_value = 0.; heat_t.inputs[2].default_value = .6; heat_t.inputs[3].default_value = 1.; heat_t.inputs[4].default_value = 0.
    heat_t.interpolation_type = 'SMOOTHSTEP'
    heat = _math(N, L, 'MULTIPLY', _math(N, L, 'MULTIPLY', core.outputs[0], heat_t.outputs[0]), edge.outputs[0])
    if rough:                                                # hot pockets: fire shows through holes in its own smoke
        n2 = N.new('ShaderNodeTexNoise'); n2.noise_dimensions = '4D'; n2.inputs['Scale'].default_value = 6.5; n2.inputs['Detail'].default_value = 4.
        L.new(tc.outputs['Object'], n2.inputs['Vector']); L.new(_math(N, L, 'ADD', _math(N, L, 'MULTIPLY', t.outputs[0], 1.3), seed + 3.), n2.inputs['W'])
        pk = N.new('ShaderNodeMapRange'); L.new(n2.outputs['Fac'], pk.inputs[0]); pk.inputs[1].default_value = .38; pk.inputs[2].default_value = .62
        pk.inputs[3].default_value = .15; pk.inputs[4].default_value = 1.25
        heat = _math(N, L, 'MULTIPLY', heat, pk.outputs[0])
    temp = N.new('ShaderNodeMapRange'); L.new(heat, temp.inputs[0]); temp.inputs[2].default_value = .6 if rough else .5
    temp.inputs[3].default_value = 1100. if rough else 1500.; temp.inputs[4].default_value = 3400. if rough else 5500.
    bb = N.new('ShaderNodeBlackbody'); L.new(temp.outputs[0], bb.inputs[0])
    dens = _math(N, L, 'MULTIPLY', edge.outputs[0], _math(N, L, 'ADD', 1.5 if rough else .9, _math(N, L, 'MULTIPLY', age.outputs[0], 3. if rough else 2.5)))
    pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = rgba(smoke); pv.inputs['Anisotropy'].default_value = .2
    L.new(dens, pv.inputs['Density']); L.new(bb.outputs[0], pv.inputs['Emission Color'])
    L.new(_math(N, L, 'MULTIPLY', _math(N, L, 'POWER', heat, 1.8 if rough else 1.6), 18. if rough else 24.), pv.inputs['Emission Strength'])
    out = N.new('ShaderNodeOutputMaterial'); L.new(pv.outputs[0], out.inputs['Volume']); return m

class Blast:
    """one bomb burst at `loc`, starting at t0, `size` = fireball radius (m). Call key(B, f, t) every frame of its shots."""
    def __init__(s, name, loc, t0, size=14., c=None, debris=30, dust='#6b5847', seed=0, shape=(1., .92), rough=False, burn=3., smoke='#2b2724', dust_k=1., light_k=1.):
        # shape = (horizontal, vertical) stretch of the fireball: (1, .92) a round ball; (.6, 1.5) a tall column of fire
        s.loc = Vector(loc); s.t0 = t0; s.size = size; s.shape = shape; rnd = random.Random(seed); s.parts = []; s.burn = burn; s.dust_k = dust_k; s.light_k = light_k
        c = c or bpy.context.scene.collection
        for i in range(4):                                   # fireball lobes
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.); o = bpy.context.object; o.name = '%s_fb%d' % (name, i)
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o); o.data.materials.append(_fire_mat(o.name, smoke=smoke, seed=rnd.random() * 10, rough=rough))
            off = Vector((rnd.uniform(-.5, .5) * shape[0], rnd.uniform(-.5, .5) * shape[0], rnd.uniform(.1, .7) * shape[1] / .92)) * size * (0 if i == 0 else 1)
            s.parts.append(dict(o=o, off=off, k=(1. if i == 0 else rnd.uniform(.55, .8)), delay=0 if i == 0 else rnd.uniform(.02, .12), rise=rnd.uniform(.8, 1.4)))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.); s.dust = bpy.context.object; s.dust.name = name + '_dust'
        for uc in list(s.dust.users_collection): uc.objects.unlink(s.dust)
        c.objects.link(s.dust); s.dust.data.materials.append(_dust_mat(name + '_dust', dust, rough=rough))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.); s.gy = bpy.context.object; s.gy.name = name + '_geyser'   # the dirt thrown up
        for uc in list(s.gy.users_collection): uc.objects.unlink(s.gy)
        c.objects.link(s.gy); s.gy.data.materials.append(_dust_mat(name + '_gy', '#3e342a', dens=.55, rough=rough))
        l = bpy.data.lights.new(name + '_flash', 'POINT'); l.color = (1., .55, .25); l.shadow_soft_size = size * .6; l.energy = 0.
        try: l.volume_factor = .08
        except Exception: pass
        s.light = bpy.data.objects.new(name + '_flash', l); c.objects.link(s.light); s.light.location = s.loc + Vector((0, 0, size * .8))
        s.debris = []
        dm = mat(name + '_deb', '#1d1a17', rough=.95)
        for i in range(debris):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.); o = bpy.context.object; o.name = '%s_d%d' % (name, i)
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o); o.data.materials.append(dm)
            o.scale = Vector((rnd.uniform(.8, 1.8), rnd.uniform(.25, .6), rnd.uniform(.2, .45))) * size * .04
            th = rnd.uniform(0, 2 * math.pi); el = rnd.uniform(.5, 1.35); sp = rnd.uniform(.9, 2.2) * size * 1.6
            s.debris.append(dict(o=o, v=Vector((math.cos(th) * math.cos(el), math.sin(th) * math.cos(el), math.sin(el))) * sp, spin=Vector((rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9)))))
        s.smoke = plume(name + '_smoke', s.loc + Vector((0, 0, -2)), height=size * 7, r0=size * .7, r1=size * 2.4, color='#433e38', density=.55, rise=6., lean=(-size * 2.5, size), scale=.9 / size, c=c, emit_base=2.5, warm='#ff7a30')
        s.all = [p['o'] for p in s.parts] + [s.dust, s.gy] + [d['o'] for d in s.debris] + [s.smoke]
    def key(s, film, f, t):
        a = t - s.t0; on = a > -.0001
        for o in s.all: film.B.key(o, 'hide_render', None, f, not on, const=True)
        if not on:
            film.B.key(s.light.data, 'energy', None, f, 0.); return
        for p in s.parts:
            aa = max(0., a - p['delay']); age = cl(aa / s.burn)
            r = s.size * p['k'] * (.4 + 1.0 * (1 - (1 - cl(aa / .45)) ** 3) + .5 * cl(aa / 6.))
            pos = s.loc + p['off'] + Vector((0, 0, s.size * p['rise'] * (.35 * cl(aa / 1.) + .9 * aa / 7.)))
            film.kloc(p['o'], f, pos); film.kscale(p['o'], f, (r * s.shape[0], r * s.shape[0], r * s.shape[1]))
            film.B.key(p['o'].data.materials[0].node_tree, 'nodes["age"].outputs[0].default_value', None, f, age)
        gh = s.size * (.4 + 2.4 * (1 - (1 - cl(a / .35)) ** 3)); gr = s.size * (.32 + .45 * cl(a / 1.2))
        film.kloc(s.gy, f, s.loc + Vector((0, 0, gh * .55))); film.kscale(s.gy, f, (gr, gr, gh * .6))
        film.B.key(s.gy.data.materials[0].node_tree, 'nodes["k"].outputs[0].default_value', None, f, cl(a / .04) * (1 - cl((a - .5) / 2.)))
        dr = s.size * s.dust_k * (.6 + 1.9 * (1 - (1 - cl(a / 2.5)) ** 2)); film.kloc(s.dust, f, s.loc + Vector((0, 0, s.size * s.dust_k * (.1 + .5 * cl(a / 3.)))))
        film.kscale(s.dust, f, (dr, dr, s.size * s.dust_k * (.6 + 1.1 * cl(a / 2.5))))
        film.B.key(s.dust.data.materials[0].node_tree, 'nodes["k"].outputs[0].default_value', None, f, (1 - cl((a - 2.) / 6.)) * cl(a / .3))
        film.B.key(s.light.data, 'energy', None, f, s.light_k * (2.5e5 * (s.size / 14.) ** 2 * math.exp(-a / .12) + 6e4 * (s.size / 14.) ** 2 * math.exp(-a / .9)))
        film.B.key(s.smoke.data.materials[0].node_tree, 'nodes["k"].outputs[0].default_value', None, f, cl((a - .04) / 1.6) ** .6)
        for d in s.debris:
            v = d['v']; pos = s.loc + v * a + Vector((0, 0, -4.9 * a * a))
            if pos.z < s.loc.z - 2: pos.z = s.loc.z - 2
            film.kloc(d['o'], f, pos); film.keul(d['o'], f, d['spin'] * a)

def _dust_mat(name, color, dens=.2, rough=False):
    # rough: a ragged edge, so the dust never shows as a grey dome
    m, nt, N, L = _vol_base(name)
    tc = N.new('ShaderNodeTexCoord'); vl = N.new('ShaderNodeVectorMath'); vl.operation = 'LENGTH'; L.new(tc.outputs['Object'], vl.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.2 if rough else 3.; nz.inputs['Detail'].default_value = 9. if rough else 5.; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    rr = _math(N, L, 'SUBTRACT', vl.outputs['Value'], _math(N, L, 'MULTIPLY', _math(N, L, 'SUBTRACT', nz.outputs['Fac'], .5), 1.5 if rough else .8))
    e = N.new('ShaderNodeMapRange'); L.new(rr, e.inputs[0]); e.inputs[1].default_value = .4; e.inputs[2].default_value = .95; e.inputs[3].default_value = 1.; e.inputs[4].default_value = 0.
    k = N.new('ShaderNodeValue'); k.name = 'k'; k.outputs[0].default_value = 0.
    pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = rgba(color)
    L.new(_math(N, L, 'MULTIPLY', _math(N, L, 'MULTIPLY', e.outputs[0], k.outputs[0]), dens), pv.inputs['Density'])
    out = N.new('ShaderNodeOutputMaterial'); L.new(pv.outputs[0], out.inputs['Volume']); return m

# ---------------- tracers ----------------
class Tracers:
    """a pool of glowing rounds: add(t0, origin, direction, speed) then key(film, f, t) each frame."""
    def __init__(s, name, n=40, color='#7dff6a', k=60., length=9., width=.18, c=None):
        s.rounds = []; s.pool = []; m = emit_mat(name, color, k); c = c or bpy.context.scene.collection
        for i in range(n):
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=width, depth=length, rotation=(0, math.pi / 2, 0)); o = bpy.context.object
            o.name = '%s_%d' % (name, i); bpy.ops.object.transform_apply(rotation=True)
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o); o.data.materials.append(m); o.rotation_mode = 'QUATERNION'; s.pool.append(o)
        s.life = 2.2
    def add(s, t0, origin, direction, speed=820., src=0):
        s.rounds.append((t0, Vector(origin), Vector(direction).normalized(), speed, src))
    def key(s, film, f, t, cam=None, near=0.):
        live = [r for r in s.rounds if 0 <= t - r[0] < s.life]
        if cam is not None and near > 0:          # a round passing right by the lens is a white slab, not a streak: skip it
            live = [r for r in live if (r[1] + r[2] * (r[3] * (t - r[0])) - cam).length > near]
        for i, o in enumerate(s.pool):
            if i < len(live):
                t0, p0, d, sp = live[i][:4]; a = t - t0
                film.B.key(o, 'hide_render', None, f, False, const=True)
                q = d.to_track_quat('X', 'Z'); p = p0 + d * (sp * a)
                for df in (-.3, .3):                     # still within the shutter: a crisp streak, not a motion-blur smear
                    film.kloc(o, f + df, p); film.kquat(o, f + df, q)
            else:
                film.B.key(o, 'hide_render', None, f, True, const=True)

# ---------------- bombs ----------------
def bomb_model(name='mk82', c=None):
    """a low-drag 500 lb bomb, olive drab with a yellow nose band: built along +X, 2.2 m long"""
    prof = [(0, 0), (.05, .06), (.25, .14), (.6, .18), (1.55, .18), (1.9, .12), (2.2, .07), (2.2, 0)]
    bm = bmesh.new(); seg = 24; rings = []
    for x, r in prof:
        ring = [bm.verts.new((x, r * math.cos(a * 2 * math.pi / seg), r * math.sin(a * 2 * math.pi / seg))) for a in range(seg)]; rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(seg): bm.faces.new((r0[i], r0[(i + 1) % seg], r1[(i + 1) % seg], r1[i]))
    for k in range(4):                                       # fins
        a = k * math.pi / 2 + math.pi / 4; ca, sa = math.cos(a), math.sin(a)
        v = [bm.verts.new((x, r * ca, r * sa)) for x, r in ((1.75, .1), (2.2, .07), (2.25, .26), (1.9, .26))]
        bm.faces.new(v)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); (c or bpy.context.scene.collection).objects.link(o)
    o.data.materials.append(mat(name + '_od', '#4c5034', rough=.55)); o.data.materials.append(mat(name + '_y', '#c9a227', rough=.5))
    for p in o.data.polygons:
        if p.center.x < .35: p.material_index = 1
    for p in o.data.polygons: p.use_smooth = True
    return o

# ---------------- aerial perspective (compositor, from the mist pass) ----------------
def aerial(sc, color="#c4cfd8", k=.85, start=150., depth=7000., stretch=20.):
    """distance haze: Image -> mix(Image, color, mist * k) before the glare. Node 'hazek' (value) is keyable on the node group,
    node 'hazec' (RGB) is the colour. Call after SG.eevee().
    The mist pass ignores volumes, so haze on the sky's pixels paints over any smoke in front of the sky (a hard edge at the
    skyline). Node 'skycut' = 1 leaves the sky out (mist == 1 only there: the pass runs `stretch` x deeper and is mapped back);
    the world shader then carries the sky's haze itself (see sky.py 'hazew')."""
    sc.view_layers[0].use_pass_mist = True
    # the sky's mist value is taken at the camera's clip end: run the pass out to it (sky = 1) and map it back to `depth`
    ce = sc.camera.data.clip_end if sc.camera else depth * stretch
    ms = sc.world.mist_settings; ms.start = start; ms.depth = max(depth, ce * .98 - start); ms.falloff = 'QUADRATIC'
    stretch = ms.depth / depth
    ng = sc.compositing_node_group
    if ng is None: raise RuntimeError('call lib.aerial(sc) inside render_setup, after stage.eevee(sc, ...)')
    N = ng.nodes; L = ng.links
    rl = next(n for n in N if n.bl_idname == 'CompositorNodeRLayers')
    img_link = next(l for l in ng.links if l.from_node == rl and l.from_socket.name == 'Image')
    dst = img_link.to_socket; ng.links.remove(img_link)
    kv = N.new('ShaderNodeValue'); kv.name = 'hazek'; kv.outputs[0].default_value = k
    sk = N.new('ShaderNodeValue'); sk.name = 'skycut'; sk.outputs[0].default_value = 0.
    rgb = N.new('CompositorNodeRGB'); rgb.name = 'hazec'; rgb.outputs[0].default_value = rgba(color)
    # the pass is anti-aliased: a skyline pixel holds part sky (1) and part ground. Its ground's haze comes from the eroded pass
    # (the smallest value around it), its sky share from the pass itself (ground, at most ~21 km away, stays below .35).
    er = N.new('CompositorNodeDilateErode'); L.new(rl.outputs['Mist'], er.inputs['Mask'])
    try: er.inputs['Size'].default_value = -2
    except Exception: er.distance = -2
    m0 = N.new('ShaderNodeMath'); m0.operation = 'MULTIPLY'; m0.use_clamp = True; L.new(er.outputs[0], m0.inputs[0]); m0.inputs[1].default_value = stretch * stretch
    isky = N.new('ShaderNodeMapRange'); L.new(rl.outputs['Mist'], isky.inputs[0]); isky.inputs[1].default_value = .35; isky.inputs[2].default_value = 1.
    cut = N.new('ShaderNodeMath'); cut.operation = 'MULTIPLY'; L.new(isky.outputs[0], cut.inputs[0]); L.new(sk.outputs[0], cut.inputs[1])
    keep = N.new('ShaderNodeMath'); keep.operation = 'SUBTRACT'; keep.inputs[0].default_value = 1.; L.new(cut.outputs[0], keep.inputs[1])
    m1 = N.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; L.new(m0.outputs[0], m1.inputs[0]); L.new(keep.outputs[0], m1.inputs[1])
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L.new(m1.outputs[0], mul.inputs[0]); L.new(kv.outputs[0], mul.inputs[1])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; L.new(mul.outputs[0], mx.inputs['Factor']); L.new(rl.outputs['Image'], mx.inputs['A']); L.new(rgb.outputs[0], mx.inputs['B'])
    L.new(mx.outputs['Result'], dst); return ng

# ---------------- grass, sandbags ----------------
def grass_patch(name, center, radius, zfn, n=4000, keep_out=(), c=None, seed=0, hmin=.5, hmax=1.6, cols=('#6f7b35', '#8a8a45', '#55692c', '#9a9150', '#4d5f2a')):
    """tall grass clumps scattered in a disc, merged into one mesh (blades = tapered bent strips). zfn(x, y) -> ground z."""
    rnd = np.random.default_rng(seed); V = []; F = []; C = []
    cx, cy = center
    for i in range(n):
        r = radius * math.sqrt(rnd.random()); a = rnd.random() * 2 * math.pi
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        if any((x - qx) ** 2 + (y - qy) ** 2 < qr * qr for qx, qy, qr in keep_out): continue
        z0 = zfn(x, y) - .05; nb = int(rnd.integers(7, 15)); hc = rnd.uniform(hmin, hmax) * (.6 + .4 * min(1., r / (radius * .5)))
        col = rnd.integers(0, len(cols))
        for b in range(nb):
            ba = rnd.random() * 2 * math.pi; h = hc * rnd.uniform(.6, 1.1); lean = rnd.uniform(.15, .55); w = rnd.uniform(.012, .03)
            dx, dy = math.cos(ba), math.sin(ba); px, py = -dy, dx; base = len(V)
            for k in range(5):
                u = k / 4; off = lean * h * u * u; zz = z0 + h * u * (1 - .25 * u * lean); ww = w * (1 - u) + .002
                V.append((x + dx * off - px * ww, y + dy * off - py * ww, zz)); V.append((x + dx * off + px * ww, y + dy * off + py * ww, zz))
                C.extend([col, col])
            for k in range(4): F.append((base + 2 * k, base + 2 * k + 1, base + 2 * k + 3, base + 2 * k + 2))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
    at = me.attributes.new('gc', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.array(C, np.float32) / max(1, len(cols) - 1))
    o = bpy.data.objects.new(name, me); (c or bpy.context.scene.collection).objects.link(o)
    m = _nm(name); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    ga = N.new('ShaderNodeAttribute'); ga.attribute_name = 'gc'
    rp = N.new('ShaderNodeValToRGB'); cr = rp.color_ramp
    while len(cr.elements) < len(cols): cr.elements.new(.5)
    for i, (e, h) in enumerate(zip(cr.elements, cols)): e.position = i / max(1, len(cols) - 1); e.color = rgba(h)
    L.new(ga.outputs['Fac'], rp.inputs[0])
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
    gr = N.new('ShaderNodeMix'); gr.data_type = 'RGBA'; gr.blend_type = 'MULTIPLY'; L.new(rp.outputs['Color'], gr.inputs['A'])
    gr.inputs['B'].default_value = rgba('#3a3a22'); L.new(_math(N, L, 'SUBTRACT', 1., _math(N, L, 'MINIMUM', _math(N, L, 'MULTIPLY', sep.outputs['Z'], 3.), 1.)), gr.inputs['Factor'])
    L.new(gr.outputs['Result'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .65
    b.inputs['Transmission Weight'].default_value = .0; b.inputs['Subsurface Weight'].default_value = .15
    m.use_backface_culling = False; o.data.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    return o

def sandbags(name, center, z, r=2.1, n=22, layers=2, gap=(0., 0.), c=None, seed=0):
    """a ring of sandbags (rounded boxes, burlap), open where angle is within gap=(a0, a1) radians"""
    rnd = random.Random(seed)
    bpy.ops.mesh.primitive_cube_add(size=1.); proto = bpy.context.object; proto.name = name + '_bag'
    proto.scale = (.6, .32, .17); bpy.ops.object.transform_apply(scale=True)
    bv = proto.modifiers.new('bev', 'BEVEL'); bv.width = .07; bv.segments = 3
    ms = proto.modifiers.new('sub', 'SUBSURF'); ms.levels = 2; ms.render_levels = 2
    tx = bpy.data.textures.new(name + '_lump', 'CLOUDS'); tx.noise_scale = .1
    dm = proto.modifiers.new('lump', 'DISPLACE'); dm.texture = tx; dm.strength = .02; dm.mid_level = .5
    sm = proto.modifiers.new('sag', 'SIMPLE_DEFORM'); sm.deform_method = 'BEND'; sm.angle = .25; sm.deform_axis = 'Y'
    m = _nm(name + '_burlap'); b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = rgba('#6f6046'); b.inputs['Roughness'].default_value = .97
    nz = m.node_tree.nodes.new('ShaderNodeTexWave'); nz.inputs['Scale'].default_value = 60.; nz.inputs['Distortion'].default_value = 2.; bp = m.node_tree.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .25
    dn = m.node_tree.nodes.new('ShaderNodeTexNoise'); dn.inputs['Scale'].default_value = 6.; dc = m.node_tree.nodes.new('ShaderNodeMix'); dc.data_type = 'RGBA'; dc.blend_type = 'MULTIPLY'
    m.node_tree.links.new(dn.outputs['Fac'], dc.inputs['Factor']); dc.inputs['A'].default_value = rgba('#9a8660'); dc.inputs['B'].default_value = rgba('#6e5f44'); m.node_tree.links.new(dc.outputs['Result'], b.inputs['Base Color'])
    m.node_tree.links.new(nz.outputs['Fac'], bp.inputs['Height']); m.node_tree.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    proto.data.materials.append(m)
    for uc in list(proto.users_collection): uc.objects.unlink(proto)
    pc = bpy.data.collections.new(name + '_proto'); _lib().children.link(pc); pc.objects.link(proto); _hide_lib()
    out = []
    for L_ in range(layers):
        for i in range(n):
            a = (i + .5 * (L_ % 2)) / n * 2 * math.pi
            if gap[0] <= a <= gap[1]: continue
            x, y = center[0] + r * math.cos(a), center[1] + r * math.sin(a)
            e = inst(pc, (x, y, z + .1 + L_ * .19), (rnd.uniform(-.06, .06), rnd.uniform(-.06, .06), a + math.pi / 2 + rnd.uniform(-.1, .1)), rnd.uniform(.92, 1.08), into=c)
            out.append(e)
    return out

# ---------------- repaint a model, add roundels ----------------
def flat_paint(c, color, rough=.45, names=None, skip=()):
    """replace the base colour of a model's materials (all with an image on Base Color, or those whose name contains one of names)"""
    def fn(m):
        b = bsdf(m)
        if b is None: return
        sock = b.inputs['Base Color']
        glass = b.inputs['Alpha'].is_linked or b.inputs['Alpha'].default_value < .99 or b.inputs['Transmission Weight'].default_value > .1 or 'glass' in m.name.lower()
        hit = (names and any(n in m.name for n in names)) or (not names and sock.is_linked and not glass)
        if not hit or any(k in m.name for k in skip): return
        for l in list(sock.links): m.node_tree.links.remove(l)
        sock.default_value = rgba(color); b.inputs['Roughness'].default_value = rough
    recolor(c, fn)

_BVH = {}
def _hit(c, origin, direction):
    """ray against a model collection (works while the collection is excluded: a BVH built from the mesh data)"""
    from mathutils.bvhtree import BVHTree
    if c.name not in _BVH:
        V = []; P = []
        for o in c.all_objects:
            if o.type != 'MESH': continue
            M_ = mw(o); base = len(V)
            V.extend(M_ @ v.co for v in o.data.vertices); P.extend([base + i for i in p.vertices] for p in o.data.polygons)
        _BVH[c.name] = BVHTree.FromPolygons(V, P)
    loc, nor, idx, d = _BVH[c.name].ray_cast(Vector(origin), Vector(direction).normalized())
    return None if loc is None else (d, loc, nor.normalized())

_RMATS = {}
def roundels(c, spots, r=.55, colors=('#1d3f8f', '#f2f2ee', '#c42630')):
    """Round emblems (rings of colour, from the outside in) stuck to the model's surface. spots = [(origin, direction)] rays in model space."""
    for i, (org, dr) in enumerate(spots):
        h = _hit(c, org, dr)
        if not h: print('roundel: no hit', org, dr); continue
        _, w, n = h
        if n.dot(Vector(dr)) > 0: n = -n
        for k, (col, rr) in enumerate(zip(colors, (r, r * .66, r * .33))):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=rr, depth=.004)
            o = bpy.context.object; o.name = '%s_rd%d_%d' % (c.name, i, k)
            if col not in _RMATS: _RMATS[col] = mat('roundel' + col, col, rough=.5)
            o.data.materials.append(_RMATS[col])
            o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = n.to_track_quat('Z', 'Y'); o.location = w + n * (.006 + .003 * k)
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o)

def solid(c, name, into=None, pick=None, shift=None):
    """real objects copied from a model collection (mesh data with transforms baked in) under one empty: for props parented
    to bones or swung on a pivot, where collection instances are placed wrongly. shift = model point that becomes the origin"""
    into = into or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None); into.objects.link(root)
    M0 = Matrix.Translation(-Vector(shift)) if shift is not None else Matrix()
    for o in c.all_objects:
        if o.type != 'MESH' or (pick and not pick(o)): continue
        me = o.data.copy(); me.transform(M0 @ mw(o))
        ob = bpy.data.objects.new(name + '_' + o.name, me); into.objects.link(ob); ob.parent = root
    return root

def ground_disc(name, center, r, zfn, res=.35, sets=('grass', 'dirt'), scale=(.35, .25), mask_scale=.12, c=None, lift=.06, tint=(None, None)):
    """a fine textured ground patch (circle) laid over coarse terrain: two texture sets mixed by a noise mask. zfn(x, y) -> ground height"""
    n = int(2 * r / res) + 1; xs = np.linspace(-r, r, n)
    X, Y = np.meshgrid(xs + center[0], xs[::-1] + center[1])
    Z = np.vectorize(zfn)(X, Y) + lift
    i = np.arange(n * n).reshape(n, n); me = bpy.data.meshes.new(name); me.from_pydata(np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1).tolist(), [], np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4).tolist())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); o = bpy.data.objects.new(name, me); (c or bpy.context.scene.collection).objects.link(o)
    # cut to a circle: delete faces outside r
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.calc_center_median().xy - Vector(center)).length > r], context='FACES'); bm.to_mesh(o.data); bm.free()
    m = _nm(name); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord')
    def layer(ts, sc_, tnt):
        mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (sc_,) * 3; L.new(tc.outputs['Object'], mp.inputs['Vector'])
        out = []
        for fn, nc in (('color.jpg', False), ('rough.jpg', True), ('normal.jpg', True)):
            t = N.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ASSETS, 'textures', ts, fn), check_existing=True)
            t.projection = 'BOX'; t.projection_blend = .2
            if nc: t.image.colorspace_settings.name = 'Non-Color'
            L.new(mp.outputs['Vector'], t.inputs['Vector']); out.append(t.outputs['Color'])
        if tnt:
            mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.
            L.new(out[0], mx.inputs['A']); mx.inputs['B'].default_value = rgba(tnt); out[0] = mx.outputs['Result']
        return out
    A_ = layer(sets[0], scale[0], tint[0]); B_ = layer(sets[1], scale[1], tint[1])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = mask_scale; nz.inputs['Detail'].default_value = 8.; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange'); mr.inputs[1].default_value = .47; mr.inputs[2].default_value = .56; L.new(nz.outputs['Fac'], mr.inputs[0])
    def mix(a, b2, dt='RGBA'):
        mx = N.new('ShaderNodeMix'); mx.data_type = dt; L.new(mr.outputs[0], mx.inputs['Factor']); L.new(a, mx.inputs['A']); L.new(b2, mx.inputs['B']); return mx.outputs['Result']
    L.new(mix(A_[0], B_[0]), b.inputs['Base Color'])
    rs = N.new('ShaderNodeSeparateColor'); L.new(mix(A_[1], B_[1]), rs.inputs[0]); L.new(rs.outputs[0], b.inputs['Roughness'])
    nm = N.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 1.; L.new(mix(A_[2], B_[2]), nm.inputs['Color']); L.new(nm.outputs['Normal'], b.inputs['Normal'])
    o.data.materials.append(m); return o

def puffs(name, spots, color='#e9ecef', density=.035, c=None):
    """low seeping mist patches: spots = [(x, y, z, r, h)]. One shared volume material (object coords, unit sphere).
    Returns the objects; node 'k' on the material scales them all."""
    m, nt, N, L = _vol_base(name)
    tc = N.new('ShaderNodeTexCoord'); vl = N.new('ShaderNodeVectorMath'); vl.operation = 'LENGTH'; L.new(tc.outputs['Object'], vl.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.2; nz.inputs['Detail'].default_value = 6.; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    rr = _math(N, L, 'SUBTRACT', vl.outputs['Value'], _math(N, L, 'MULTIPLY', _math(N, L, 'SUBTRACT', nz.outputs['Fac'], .5), .8))
    e = N.new('ShaderNodeMapRange'); L.new(rr, e.inputs[0]); e.inputs[1].default_value = .2; e.inputs[2].default_value = .95; e.inputs[3].default_value = 1.; e.inputs[4].default_value = 0.
    k = N.new('ShaderNodeValue'); k.name = 'k'; k.outputs[0].default_value = 1.
    pv = N.new('ShaderNodeVolumePrincipled'); pv.inputs['Color'].default_value = rgba(color); pv.inputs['Anisotropy'].default_value = .4
    L.new(_math(N, L, 'MULTIPLY', _math(N, L, 'MULTIPLY', e.outputs[0], k.outputs[0]), density), pv.inputs['Density'])
    out = N.new('ShaderNodeOutputMaterial'); L.new(pv.outputs[0], out.inputs['Volume'])
    obs = []; c = c or bpy.context.scene.collection
    for i, (x, y, z, r, h) in enumerate(spots):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.); o = bpy.context.object; o.name = '%s_%d' % (name, i)
        for uc in list(o.users_collection): uc.objects.unlink(o)
        c.objects.link(o); o.data.materials.append(m); o.location = (x, y, z); o.scale = (r, r * random.uniform(.35, .6), h); o.rotation_euler = (0, 0, random.uniform(0, 6.3))
        obs.append(o)
    return obs, m

def mist_cards(name, spots, color='#eef1f3', alpha=.75, c=None, seed=0):
    """far mist that volumes can't hold (EEVEE froxels are too coarse kilometres away): soft transparent cards.
    spots = [(loc Vector, normal Vector, rx, ry, yaw)]"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    for n in list(N): N.remove(n)
    try: m.surface_render_method = 'BLENDED'
    except Exception: m.blend_method = 'BLEND'
    try: m.use_backface_culling = False; m.use_transparency_overlap = True
    except Exception: pass
    tc = N.new('ShaderNodeTexCoord'); vl = N.new('ShaderNodeVectorMath'); vl.operation = 'LENGTH'; L.new(tc.outputs['Object'], vl.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.7; nz.inputs['Detail'].default_value = 6.; nz.inputs['Roughness'].default_value = .55
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    rr = _math(N, L, 'SUBTRACT', vl.outputs['Value'], _math(N, L, 'MULTIPLY', _math(N, L, 'SUBTRACT', nz.outputs['Fac'], .5), 1.1))
    e = N.new('ShaderNodeMapRange'); L.new(rr, e.inputs[0]); e.inputs[1].default_value = -.1; e.inputs[2].default_value = .95; e.inputs[3].default_value = 1.; e.inputs[4].default_value = 0.
    e.interpolation_type = 'SMOOTHSTEP'
    k = N.new('ShaderNodeValue'); k.name = 'k'; k.outputs[0].default_value = 1.
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 4.5; n2.inputs['Detail'].default_value = 8.; L.new(tc.outputs['Object'], n2.inputs['Vector'])
    wisp = N.new('ShaderNodeMapRange'); L.new(n2.outputs['Fac'], wisp.inputs[0]); wisp.inputs[1].default_value = .35; wisp.inputs[2].default_value = .7; wisp.inputs[3].default_value = .15; wisp.inputs[4].default_value = 1.
    a = _math(N, L, 'MULTIPLY', _math(N, L, 'MULTIPLY', _math(N, L, 'MULTIPLY', e.outputs[0], wisp.outputs[0]), k.outputs[0]), alpha)
    tr = N.new('ShaderNodeBsdfTransparent'); df = N.new('ShaderNodeBsdfDiffuse'); df.inputs['Color'].default_value = rgba(color)
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = rgba(color); em.inputs['Strength'].default_value = .12
    ad = N.new('ShaderNodeAddShader'); L.new(df.outputs[0], ad.inputs[0]); L.new(em.outputs[0], ad.inputs[1])
    mx = N.new('ShaderNodeMixShader'); L.new(a, mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(ad.outputs[0], mx.inputs[2])
    out = N.new('ShaderNodeOutputMaterial'); L.new(mx.outputs[0], out.inputs['Surface'])
    obs = []; c = c or bpy.context.scene.collection
    for i, (loc, nrm, rx, ry, yaw) in enumerate(spots):
        bpy.ops.mesh.primitive_circle_add(vertices=24, radius=1., fill_type='TRIFAN'); o = bpy.context.object; o.name = '%s_%d' % (name, i)
        for uc in list(o.users_collection): uc.objects.unlink(o)
        c.objects.link(o); o.data.materials.append(m)
        q = Vector(nrm).normalized().to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), yaw)
        o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = q; o.location = loc; o.scale = (rx, ry, 1.); obs.append(o)
    return obs, m
