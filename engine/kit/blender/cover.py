# Ground cover for low cameras: photoscanned grass, weeds, dead bushes, ferns, stones and young rice,
# instanced by geometry nodes only where each shot's camera looks (dense near the lens, thinning with distance).
import bpy, bmesh, os, math, random
import numpy as np
from mathutils import Vector, Matrix
import lib as LB

# ---------------- variants: every piece its own object, bottom-centred at the origin, in a hidden source collection ----------------
_V = {}
def _src(key):
    c = bpy.data.collections.new('V_' + key); LB._lib().children.link(c); return c

def _norm(o, height=None, rnd=None):
    """bake the object's transform into its mesh, bottom-centre it at the origin, optionally scale to `height` metres"""
    me = o.data.copy() if o.data.users > 1 else o.data; o.data = me
    me.transform(LB.mw(o)); o.parent = None; o.matrix_world = Matrix.Identity(4)
    vs = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', vs); vs = vs.reshape(-1, 3)
    lo, hi = vs.min(0), vs.max(0)
    k = 1. if height is None else height / max(1e-6, hi[2] - lo[2])
    me.transform(Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    return o

def variants(key, rel, pick=None, height=None):
    """import a pack, every mesh one variant. height: None (keep), a number, or fn(name) -> metres. Returns the source collection."""
    if key in _V: return _V[key]
    p = os.path.join(LB.MOD, rel); p = os.path.join(p, next(f for f in os.listdir(p) if f.endswith(('.gltf', '.glb'))))
    obs = LB._import_flat(p); c = _src(key); keep = []
    for o in obs:
        if pick and not pick(o.name): bpy.data.objects.remove(o, do_unlink=True); continue
        h = height(o.name) if callable(height) else height
        _norm(o, h)
        for uc in list(o.users_collection): uc.objects.unlink(o)
        c.objects.link(o); keep.append(o)
    LB._hide_lib(); _V[key] = c; print('cover variants', key, len(keep)); return c

def tint(c, sat=(.72, .95), val=(.84, 1.04), straw=.3, col='#b2a46a'):
    """per-instance colour variety for a variant set: each material's base colour desaturated and dimmed by a random amount
    (Object Info random, unique per instance) and a share of the clumps turned toward straw"""
    done = set()
    for o in c.objects:
        for ms in o.material_slots:
            m = ms.material
            if not m or m.name in done or not m.use_nodes: continue
            done.add(m.name); N = m.node_tree.nodes; L = m.node_tree.links
            b = next((n for n in N if n.type == 'BSDF_PRINCIPLED'), None)
            if not b or not b.inputs['Base Color'].links: continue
            src = b.inputs['Base Color'].links[0].from_socket
            oi = N.new('ShaderNodeObjectInfo'); hs = N.new('ShaderNodeHueSaturation'); L.new(src, hs.inputs['Color'])
            def rng(a, b_, k=1.):
                mr = N.new('ShaderNodeMapRange'); L.new(oi.outputs['Random'], mr.inputs[0]); mr.inputs[3].default_value = a; mr.inputs[4].default_value = b_; return mr.outputs[0]
            L.new(rng(*sat), hs.inputs['Saturation']); L.new(rng(*val), hs.inputs['Value'])
            mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
            fr = N.new('ShaderNodeMapRange'); L.new(oi.outputs['Random'], fr.inputs[0]); fr.inputs[1].default_value = 1. - straw; fr.inputs[2].default_value = 1.; fr.inputs[3].default_value = 0.; fr.inputs[4].default_value = .85
            L.new(fr.outputs[0], mx.inputs['Factor']); L.new(hs.outputs['Color'], mx.inputs[6]); mx.inputs[7].default_value = LB.rgba(col)
            L.new(mx.outputs[2], b.inputs['Base Color'])
            # matte blades that let a little light through: seen edge-on from a low camera, a glossy blade mirrors the grey sky and reads blue-black
            for l in list(b.inputs['Roughness'].links): L.remove(l)
            b.inputs['Roughness'].default_value = .78
            if 'Specular IOR Level' in b.inputs: b.inputs['Specular IOR Level'].default_value = .22
            # dense clumps shade themselves and EEVEE misses the light bouncing blade to blade: a faint glow of the blade's own colour stands in for it
            if 'Emission Color' in b.inputs and not b.inputs['Emission Color'].links:
                L.new(mx.outputs[2], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = float(os.environ.get('GRASS_GLOW', .22))
    return c

def grass():
    """six photoscanned clumps of polyhaven grass_medium_01: large a-c, mid c, small a-b (the others carry seed heads that render as dark flags)"""
    good = ('large_a', 'large_b', 'large_c', 'mid_c', 'small_a', 'small_b')
    c = variants('grassm', 'polyhaven/grass_medium_01', pick=lambda n: any(g in n for g in good))
    for m in {q.material for o in c.objects for q in o.material_slots if q.material}:          # the picture's empty parts are black and its alpha says "filled": what is nearly black counts as empty, or blades close to the lens turn black
        T = m.node_tree; b = next(q for q in T.nodes if q.type == 'BSDF_PRINCIPLED'); im = next((q for q in T.nodes if q.type == 'TEX_IMAGE' and 'diff' in q.image.name), None)
        if im is None or T.nodes.get('filled'): continue
        g = T.nodes.new('ShaderNodeMath'); g.name = 'filled'; g.operation = 'GREATER_THAN'; g.inputs[1].default_value = .012; T.links.new(im.outputs[0], g.inputs[0]); T.links.new(g.outputs[0], b.inputs['Alpha'])
    return tint(c, sat=(.95, 1.12), val=(.92, 1.1), straw=.25, col='#c9b77a')

def weeds():
    """the taller, wilder part of a meadow: the same photoscanned grass, placed bigger"""
    return grass()

def stones():
    return variants('stones', 'polyhaven/rock_moss_set_01')

def rice_variants(n=6, seed=3):
    """young rice clumps (procedural): 7-12 arching blades, 25-45 cm, a darker base, light tips"""
    if 'rice' in _V: return _V['rice']
    c = _src('rice'); R = random.Random(seed)
    m = bpy.data.materials.get('rice_m') or LB._nm('rice_m'); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    gc = N.new('ShaderNodeAttribute'); gc.attribute_name = 'h'
    ob = N.new('ShaderNodeObjectInfo')
    rp = N.new('ShaderNodeValToRGB'); e = rp.color_ramp.elements; e[0].color = LB.rgba('#3f5a22'); e[1].color = LB.rgba('#9fb850'); e[1].position = .9
    L.new(gc.outputs['Fac'], rp.inputs[0])
    tint = N.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; L.new(rp.outputs['Color'], tint.inputs[6])
    tr = N.new('ShaderNodeValToRGB'); e = tr.color_ramp.elements; e[0].color = LB.rgba('#d9e6b8'); e[1].color = LB.rgba('#ffffff'); L.new(ob.outputs['Random'], tr.inputs[0])
    L.new(tr.outputs['Color'], tint.inputs[7]); tint.inputs['Factor'].default_value = 1.
    L.new(tint.outputs[2], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .55
    b.inputs['Subsurface Weight'].default_value = .2; m.use_backface_culling = False
    try: b.inputs['Diffuse Roughness'].default_value = .5
    except Exception: pass
    for k in range(n):
        V = []; F = []; H = []
        nb = R.randint(7, 12); hc = R.uniform(.25, .45)
        for _ in range(nb):
            a = R.uniform(0, 2 * math.pi); h = hc * R.uniform(.7, 1.1); lean = R.uniform(.12, .45); w = R.uniform(.006, .011)
            dx, dy = math.cos(a), math.sin(a); px, py = -dy, dx; base = len(V)
            ox, oy = R.uniform(-.015, .015), R.uniform(-.015, .015)
            for s in range(6):
                u = s / 5; off = lean * h * u * u; z = h * u * (1 - .3 * lean * u); ww = w * (1 - .85 * u)
                V += [(ox + dx * off - px * ww, oy + dy * off - py * ww, z), (ox + dx * off + px * ww, oy + dy * off + py * ww, z)]; H += [u, u]
            for s in range(5): F.append((base + 2 * s, base + 2 * s + 1, base + 2 * s + 3, base + 2 * s + 2))
        me = bpy.data.meshes.new('rice%d' % k); me.from_pydata(V, [], F); me.update()
        at = me.attributes.new('h', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.array(H, np.float32))
        for p in me.polygons: p.use_smooth = True
        me.materials.append(m); o = bpy.data.objects.new('rice%d' % k, me); c.objects.link(o)
    LB._hide_lib(); _V['rice'] = c; return c

# ---------------- instancing ----------------
def place(name, P, src, idx=None, yaw=None, scl=None, tilt=None, c=None, seed=0):
    """instances of src's objects (variants) at points P (n,3). idx (n,) variant index (default random), yaw (n,), scl (n,), tilt (n,) radians."""
    P = np.asarray(P, np.float32).reshape(-1, 3); n = len(P); rg = np.random.default_rng(seed)
    nv = len(src.objects)
    idx = rg.integers(0, nv, n) if idx is None else np.asarray(idx)
    yaw = rg.uniform(0, 2 * math.pi, n) if yaw is None else np.asarray(yaw)
    scl = np.ones(n) if scl is None else np.asarray(scl)
    tilt = np.zeros(n) if tilt is None else np.asarray(tilt)
    ta = rg.uniform(0, 2 * math.pi, n)
    rot = np.stack([tilt * np.cos(ta), tilt * np.sin(ta), yaw], -1).astype(np.float32)
    me = bpy.data.meshes.new(name); me.vertices.add(n); me.vertices.foreach_set('co', P.ravel()); me.update()
    for an, ty, arr, fld in (('vi', 'INT', idx.astype(np.int32), 'value'), ('rot', 'FLOAT_VECTOR', rot.ravel(), 'vector'), ('scl', 'FLOAT', scl.astype(np.float32), 'value')):
        a = me.attributes.new(an, ty, 'POINT'); a.data.foreach_set(fld, arr)
    o = bpy.data.objects.new(name, me); (c or bpy.context.scene.collection).objects.link(o)
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    Nn = g.nodes; Ln = g.links; gi = Nn.new('NodeGroupInput'); go = Nn.new('NodeGroupOutput')
    ci = Nn.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = src
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    ip = Nn.new('GeometryNodeInstanceOnPoints'); ip.inputs['Pick Instance'].default_value = True
    def na(nm, dt):
        x = Nn.new('GeometryNodeInputNamedAttribute'); x.data_type = dt; x.inputs['Name'].default_value = nm; return x.outputs['Attribute']
    Ln.new(gi.outputs[0], ip.inputs['Points']); Ln.new(ci.outputs[0], ip.inputs['Instance'])
    Ln.new(na('vi', 'INT'), ip.inputs['Instance Index']); Ln.new(na('rot', 'FLOAT_VECTOR'), ip.inputs['Rotation']); Ln.new(na('scl', 'FLOAT'), ip.inputs['Scale'])
    Ln.new(ip.outputs[0], go.inputs[0])
    md = o.modifiers.new(name, 'NODES'); md.node_group = g
    print('cover', name, n, 'instances of', src.name)
    return o

# ---------------- where the cameras look ----------------
def shot_cams(fns, PL, keys, defaults, n=7):
    """sample each shot's camera: [(key, pos, tgt, lens)]"""
    out = []
    for a, b, st_, key in PL.P:
        if key not in keys: continue
        for k in range(n):
            t = a + (b - a) * (k + .5) / n; st = dict(defaults()); st.update(anch={}, evs=[], shot=key)
            st = fns[key](t, st, a, b); c = st['cam']; out.append((key, Vector(c['pos']), Vector(c['tgt']), c['lens']))
    return out

def wedge_points(cams, rng, near_d, full, far, ok, zfn, margin=.35, aspect=9 / 16, cap=None):
    """candidate ground points seen by any of the cameras: density near_d (per m2) out to `full` metres, then falling as (full/r)^2 to `far`.
    ok(x, y) -> bool mask; zfn(x, y) -> ground z (vectorised). Returns (P (n,3), dist (n,)) with dist = to the nearest camera."""
    P = []; D = []
    for key, pos, tgt, lens in cams:
        d = (tgt - pos); hd = Vector((d.x, d.y, 0.))
        if hd.length < 1e-3: hd = Vector((1, 0, 0))
        yaw = math.atan2(hd.y, hd.x)
        hf = math.atan(18. * aspect / lens) + margin                    # half the horizontal field (vertical sensor 36 mm), plus margin
        if pos.z > 30: hf = math.pi                                     # high cameras: a full disc under them
        hz = max(.3, pos.z)
        # radii: uniform in area to `full`, then r^-2 density (log-uniform in r) to `far`
        n1 = int(near_d * hf * full * full); n2 = int(near_d * hf * full * full * 2 * math.log(far / full))
        if cap: n1, n2 = min(n1, cap), min(n2, cap)
        r = np.concatenate([full * np.sqrt(rng.random(n1)), full * np.exp(rng.random(n2) * math.log(far / full))])
        a = yaw + rng.uniform(-hf, hf, len(r))
        x = pos.x + r * np.cos(a); y = pos.y + r * np.sin(a)
        m = ok(x, y); x, y, r = x[m], y[m], r[m]
        P.append(np.stack([x, y, zfn(x, y)], -1)); D.append(np.hypot(r, hz))
    P = np.concatenate(P) if P else np.zeros((0, 3)); D = np.concatenate(D) if D else np.zeros(0)
    # the wedges overlap: thin back to the intended density on a 0.25 m hash grid
    if len(P):
        key = (np.floor(P[:, 0] / .25).astype(np.int64) * 1000003 + np.floor(P[:, 1] / .25).astype(np.int64))
        _, first = np.unique(key, return_index=True); P, D = P[first], D[first]
    return P, D

def meadow(name, cams, ok, zfn, c, density=5., full=40., far=140., seed=0, mix=(.72, .2, .05, .03), scale=(1.5, 2.6), far_boost=2.2, cap=None, zone=None, clear=(1.2, 5.)):
    """photoscanned grass + weeds + dead bushes + stones where the cameras look. mix = shares of (grass, weeds, bushes/ferns, stones).
    Clumps grow with distance (far_boost) so the far field stays covered with fewer of them."""
    rng = np.random.default_rng(seed)
    P, D = wedge_points(cams, rng, density, full, far, ok, zfn, cap=cap)
    # keep the lenses clear: nothing within clear[0] m of a camera, only short grass out to clear[1] m
    dmin = np.full(len(P), 1e9)
    for key, pos, tgt, lens in cams: dmin = np.minimum(dmin, np.hypot(P[:, 0] - pos.x, P[:, 1] - pos.y))
    keep = dmin > clear[0]; P, D, dmin = P[keep], D[keep], dmin[keep]
    n = len(P); u = rng.random(n); k = np.clip((D - full) / (far - full), 0, 1)
    nearc = dmin < clear[1]; u = np.where(nearc, u * mix[0], u)
    if zone is not None:                                   # zone(x, y) -> height factor (<.8 = short, grazed grass: no weeds or bushes, no far boost)
        zf = np.asarray(zone(P[:, 0], P[:, 1]), float); zf = np.where((zf < .05) & (dmin < 15.), .3, zf)
        kp = zf > .05; P, D, dmin, u, k, nearc, zf = P[kp], D[kp], dmin[kp], u[kp], k[kp], nearc[kp], zf[kp]; n = len(P)
        short = zf < .8
        u = np.where(short & (u < mix[0] + mix[1] + mix[2]), u * mix[0] / (mix[0] + mix[1] + mix[2]), u); k = np.where(short, k * .3, k)
    else: zf = np.ones(n)
    out = []
    G = grass(); Wd = weeds(); S = stones()
    wv = [o for o in Wd.objects]; grass_i = [i for i, o in enumerate(wv) if 'Grass' in o.name]; bush_i = [i for i, o in enumerate(wv) if 'Grass' not in o.name]; grass_i = grass_i or bush_i; bush_i = bush_i or grass_i
    c0, c1, c2 = mix[0], mix[0] + mix[1], mix[0] + mix[1] + mix[2]
    sel = u < c0
    sc = rng.uniform(*scale, sel.sum()) * (1 + (far_boost - 1) * k[sel]) * zf[sel] * np.where(nearc[sel], .55, 1.)
    out.append(place(name + '_grass', P[sel] - [0, 0, .02], G, scl=sc, tilt=rng.uniform(0, .12, sel.sum()), c=c, seed=seed))
    sel = (u >= c0) & (u < c1)
    if sel.sum():
        out.append(place(name + '_weeds', P[sel] - [0, 0, .03], Wd, idx=rng.choice(grass_i, sel.sum()), scl=rng.uniform(.7, 1.3, sel.sum()) * (1 + .6 * k[sel]),
                         tilt=rng.uniform(0, .15, sel.sum()), c=c, seed=seed + 1))
    sel = (u >= c1) & (u < c2)
    if sel.sum():
        out.append(place(name + '_bush', P[sel] - [0, 0, .05], Wd, idx=rng.choice(bush_i, sel.sum()), scl=rng.uniform(.6, 1.2, sel.sum()), c=c, seed=seed + 2))
    sel = u >= c2
    if sel.sum():
        out.append(place(name + '_stone', P[sel] - [0, 0, .06], S, scl=rng.uniform(.03, .12, sel.sum()), tilt=rng.uniform(0, .4, sel.sum()), c=c, seed=seed + 3))
    return out
