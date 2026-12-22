# Aviation kit: procedural airliners in three shapes, with a cockpit inside, plus land, clouds and runways.
#   P = airliner('767'|'bac111'|'a380', livery=dict(body, tail, stripe, belly), c=coll)
#   P['root'] is an Empty: the plane flies toward +X, up +Z, the left wing is +Y. x = 0 is the wing root.
#   P['fans'] (rotate about local X), P['engines'], P['gear_main'], P['gear_nose'] (pivot at the top, rotate Y to fold),
#   P['ws'] = {'L1','L2','R1','R2'} windshield panes, P['cockpit'] = dict(seatL, seatR, eyeL, eyeR, panel_mat, floor_z),
#   P['skin'](s, phi, off) -> a point on the fuselage (s metres from the nose, phi 0 = top, +pi/2 = left side).
# All in metres. Our own liveries only (no airline logos).
import bpy, math
import numpy as np
from mathutils import Vector, Matrix

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1.,)

def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(c)
    return c

def mesh(name, verts, faces, c, mat=None, smooth=True, uv=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in verts], [], faces); me.update()
    if uv is not None:
        lay = me.uv_layers.new(name='UVMap')
        for poly in me.polygons:
            for li in poly.loop_indices: lay.data[li].uv = uv[me.loops[li].vertex_index]
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    if mat: me.materials.append(mat)
    if smooth: me.shade_smooth()
    return ob

def principled(name, color, rough=.4, metal=0., coat=0., emit=None, estr=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lin(color); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    try: b.inputs['Coat Weight'].default_value = coat
    except KeyError: pass
    if emit:
        b.inputs['Emission Color'].default_value = lin(emit); b.inputs['Emission Strength'].default_value = estr
    return m

# ---------------- shapes ----------------
KINDS = {
    #          length, Ry, Rz, nose, tail, span, chord root/tip, sweep deg, engines (s along fuselage, y, z) , tail kind
    '767':    dict(L=48.5, Ry=2.52, Rz=2.6, Ln=6.5, Lt=12.0, span=47.6, cr=8.6, ct=2.4, sweep=31, dih=6, wing_s=19.0, wing_z=-1.55,
                   eng=[(15.3, 7.9, -2.55)], eng_r=1.45, eng_len=4.9, tail='low', fin_h=8.2, fin_c=7.0, stab_span=18.6, rows=[1.45]),
    'bac111': dict(L=32.6, Ry=1.72, Rz=1.78, Ln=4.6, Lt=9.0, span=28.5, cr=5.6, ct=1.6, sweep=20, dih=3, wing_s=13.6, wing_z=-1.05,
                   eng=[(24.3, 2.75, .55)], eng_r=.78, eng_len=4.2, tail='T', fin_h=5.4, fin_c=5.2, stab_span=10.0, rows=[1.40]),
    'a380':   dict(L=72.7, Ry=3.58, Rz=4.25, Ln=8.5, Lt=17.0, span=79.8, cr=17.5, ct=4.0, sweep=33.5, dih=5, wing_s=29.0, wing_z=-2.85,
                   eng=[(24.5, 13.0, -3.65), (31.0, 25.5, -2.6)], eng_r=1.62, eng_len=6.0, tail='low', fin_h=14.0, fin_c=12.0, stab_span=30.4,
                   rows=[1.62, .78]),
}

def naca(t, n=18):
    """closed airfoil loop (x 0..1 from the leading edge, z), upper then lower"""
    xs = [(1 - math.cos(math.pi * i / (n - 1))) / 2 for i in range(n)]
    yt = lambda x: 5 * t * (.2969 * math.sqrt(x) - .126 * x - .3516 * x * x + .2843 * x ** 3 - .1036 * x ** 4)
    up = [(x, yt(x) + .02 * math.sin(math.pi * x)) for x in xs]
    lo = [(x, -yt(x) + .02 * math.sin(math.pi * x)) for x in reversed(xs[1:-1])]
    return up + lo

def surface(name, sections, c, mat, thick_axis=(0, 0, 1), t=.12):
    """lofted lifting surface. sections: [(leading-edge point, chord, thickness ratio)] ; chord runs toward -X"""
    loop = naca(t); n = len(loop); V, F = [], []; ta = np.array(thick_axis, float)
    for (le, ch, tr) in sections:
        for (x, z) in loop: V.append(np.array(le, float) + np.array([-x * ch, 0, 0]) + ta * z * ch * tr / t)
    for k in range(len(sections) - 1):
        for i in range(n): F.append((k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i))
    for k in (0, len(sections) - 1):                                           # caps
        cidx = len(V); V.append(np.mean(V[k * n:(k + 1) * n], 0))
        for i in range(n): F.append((k * n + i, k * n + (i + 1) % n, cidx) if k else (k * n + (i + 1) % n, k * n + i, cidx))
    ob = mesh(name, V, F, c, mat, smooth=True); return ob

def lathe(name, prof, c, mat, seg=48, axis_x=True):
    """surface of revolution about +X: prof = [(x, r)]"""
    V, F = [], []
    for (x, r) in prof:
        for j in range(seg): a = 2 * math.pi * j / seg; V.append((x, r * math.sin(a), r * math.cos(a)))
    for i in range(len(prof) - 1):
        for j in range(seg): F.append((i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j))
    return mesh(name, V, F, c, mat, smooth=True)

# ---------------- materials ----------------
def _livery_mat(name, P, liv, k):
    m = principled(name, liv.get('body', '#f3f4f2'), rough=.32, coat=.4); nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N['Principled BSDF']
    uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'; sp = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs['UV'], sp.inputs[0])
    s, ph = sp.outputs['X'], sp.outputs['Y']
    def M(op, a, b_=None, v=None):
        n = N.new('ShaderNodeMath'); n.operation = op
        (L.new(a, n.inputs[0]) if not isinstance(a, (int, float)) else n.inputs[0].__setattr__('default_value', a))
        if b_ is not None: (L.new(b_, n.inputs[1]) if not isinstance(b_, (int, float)) else n.inputs[1].__setattr__('default_value', b_))
        return n.outputs[0]
    aph = M('ABSOLUTE', ph)
    s0, s1 = k['Ln'] + 1.6, k['L'] - k['Lt'] + 1.2
    rng = M('MULTIPLY', M('GREATER_THAN', s, s0), M('LESS_THAN', s, s1))
    col = M('LESS_THAN', M('ABSOLUTE', M('SUBTRACT', M('FRACT', M('DIVIDE', s, .53)), .5)), .17)
    win = None
    for row in k['rows']:
        r_ = M('LESS_THAN', M('ABSOLUTE', M('SUBTRACT', aph, row)), .045 * 2.6 / k['Ry'])
        w = M('MULTIPLY', M('MULTIPLY', r_, col), rng); win = w if win is None else M('MAXIMUM', win, w)
    stripe = M('MULTIPLY', M('LESS_THAN', M('ABSOLUTE', M('SUBTRACT', aph, k['rows'][0] + .17)), .055), M('GREATER_THAN', s, k['Ln'] - 1.))
    belly = M('GREATER_THAN', aph, 2.05)
    def mixc(fac, a, bcol):
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; L.new(fac, mx.inputs['Factor'])
        (L.new(a, mx.inputs[6]) if not isinstance(a, tuple) else mx.inputs[6].__setattr__('default_value', a)); mx.inputs[7].default_value = bcol
        return mx.outputs[2]
    c_ = mixc(belly, lin(liv.get('body', '#f3f4f2')), lin(liv.get('belly', '#b9bec4')))
    c_ = mixc(stripe, c_, lin(liv.get('stripe', '#c8102e')))
    c_ = mixc(win, c_, lin('#151b22'))
    geo = N.new('ShaderNodeNewGeometry'); c_ = mixc(geo.outputs['Backfacing'], c_, lin('#474c52'))     # the inside walls (cockpit shots)
    L.new(c_, b.inputs['Base Color'])
    return m

# ---------------- the airliner ----------------
def airliner(kind='767', livery=None, c=None, name='plane', holes=False, interior=False):
    k = KINDS[kind]; liv = dict(body='#f3f4f2', tail='#c8102e', stripe='#c8102e', belly='#b9bec4'); liv.update(livery or {})
    c = c or coll(name); root = bpy.data.objects.new(name, None); c.objects.link(root)
    L_, Ry, Rz, Ln, Lt = k['L'], k['Ry'], k['Rz'], k['Ln'], k['Lt']; XN = k['wing_s']            # x of the nose (wing root at x = 0)
    def f_(s):
        if s < Ln: q = s / Ln; return (1 - (1 - q) ** 2.2) ** .5, -.22 * (1 - q) ** 2
        if s > L_ - Lt: q = (s - (L_ - Lt)) / Lt; f = 1 - .84 * q ** 1.25; return f, (1 - f) * .78
        return 1., 0.
    def skin(s, phi, off=0.):
        f, zc = f_(s); return np.array([XN - s, (Ry * f + off) * math.sin(phi), zc * Rz + (Rz * f + off) * math.cos(phi)])
    # windshield panes in (s, phi) ranges, per side: front, side
    WSR = {'1': (Ln * .34, Ln * .60, math.radians(12), math.radians(58)), '2': (Ln * .64, Ln * .98, math.radians(42), math.radians(72))}
    def in_ws(s, ph):
        for (a, b, p0, p1) in WSR.values():
            if a <= s <= b and p0 <= abs(ph) <= p1: return True
        return False
    ss_ = [Ln * (i / 40) ** 1.6 for i in range(1, 41)] + list(np.linspace(Ln, L_ - Lt, 30))[1:] + [L_ - Lt + Lt * i / 30 for i in range(1, 31)]
    ns = 64; Vv, F, UV = [], [], []
    for s in ss_:
        for j in range(ns):
            ph = -math.pi + 2 * math.pi * j / ns; Vv.append(skin(s, ph)); UV.append((s, ph))
    for i in range(len(ss_) - 1):
        for j in range(ns):
            if holes:
                sm, pm = (ss_[i] + ss_[i + 1]) / 2, -math.pi + 2 * math.pi * (j + .5) / ns
                if in_ws(sm, pm): continue
            F.append((i * ns + j, i * ns + (j + 1) % ns, (i + 1) * ns + (j + 1) % ns, (i + 1) * ns + j))
    for (row, s) in ((0, ss_[0]), (len(ss_) - 1, ss_[-1])):
        cid = len(Vv); Vv.append(skin(s, 0, -99) * 0 + np.array([XN - s, 0, f_(s)[1] * Rz])); UV.append((s, 0.))
        for j in range(ns): F.append((row * ns + j, row * ns + (j + 1) % ns, cid) if row == 0 else (row * ns + (j + 1) % ns, row * ns + j, cid))
    MAT = _livery_mat(name + '_skin', None, liv, k)
    fus = mesh(name + '_fuselage', Vv, F, c, MAT, uv=UV); fus.parent = root
    if holes:
        pass                                    # single surface: the livery shader turns its back faces into the dark inside wall
    parts = [fus]
    # windshield panes (glass) and their frames
    glass = principled(name + '_glass', '#0e151d', rough=.04, metal=.3, coat=1.)
    if holes:                                    # see-through from inside: mostly transparent, a little reflection
        gt = glass.node_tree; tr = gt.nodes.new('ShaderNodeBsdfTransparent'); mx = gt.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value = .25
        gt.links.new(tr.outputs[0], mx.inputs[1]); gt.links.new(gt.nodes['Principled BSDF'].outputs[0], mx.inputs[2])
        gt.links.new(mx.outputs[0], gt.nodes['Material Output'].inputs['Surface'])
        try: glass.surface_render_method = 'BLENDED'
        except Exception: glass.blend_method = 'BLEND'
    frame = principled(name + '_wsframe', '#2a2e33', rough=.45)
    ws = {}
    for side, sg in (('L', 1), ('R', -1)):
        for key, (a, b, p0, p1) in WSR.items():
            n = 7; Vg, Fg = [], []
            for i in range(n):
                for j in range(n):
                    Vg.append(skin(a + (b - a) * i / (n - 1), sg * (p0 + (p1 - p0) * j / (n - 1)), .02))
            for i in range(n - 1):
                for j in range(n - 1): Fg.append((i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) if sg > 0 else (i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1))
            g = mesh('%s_ws%s%s' % (name, side, key), Vg, Fg, c, glass); g.parent = root; ws[side + key] = g
            # frame strip
            Vf, Ff = [], []
            edge = [(a, p0, b, p0), (b, p0, b, p1), (b, p1, a, p1), (a, p1, a, p0)]
            for (sa, pa, sb, pb) in edge:
                base = len(Vf)
                for q in range(7):
                    u = q / 6; s_, p_ = sa + (sb - sa) * u, sg * (pa + (pb - pa) * u)
                    Vf.append(skin(s_, p_, .055)); Vf.append(skin(s_, p_, -.01))
                for q in range(6): Ff.append((base + 2 * q, base + 2 * q + 2, base + 2 * q + 3, base + 2 * q + 1))
            fr = mesh('%s_wsf%s%s' % (name, side, key), Vf, Ff, c, frame, smooth=False); fr.parent = root
            sol = fr.modifiers.new('t', 'SOLIDIFY'); sol.thickness = .07; parts.append(fr)
    # wings
    wmat = principled(name + '_wing', '#d9dde1', rough=.35, metal=.15)
    half = k['span'] / 2; sw = math.tan(math.radians(k['sweep'])); dh = math.tan(math.radians(k['dih']))
    xle = k['cr'] * .55
    for sg in (1, -1):
        secs = []
        for q in (0, .12, .35, .65, 1.):
            y = Ry * .55 + (half - Ry * .55) * q; ch = k['cr'] + (k['ct'] - k['cr']) * q ** .85
            secs.append(((xle - (y - Ry * .55) * sw, sg * y, k['wing_z'] + (y - Ry * .55) * dh), ch, .13 - .04 * q))
        w = surface('%s_wing%s' % (name, 'L' if sg > 0 else 'R'), secs, c, wmat); w.parent = root; parts.append(w)
    # tail
    tmat = principled(name + '_tail', liv['tail'], rough=.3, coat=.4)
    s_fin = L_ - Lt * .62; xf = XN - s_fin; ztop = f_(s_fin)[1] * Rz + Rz * f_(s_fin)[0]
    fin = surface(name + '_fin', [((xf, 0, ztop - .3), k['fin_c'], .11), ((xf - k['fin_h'] * .75, 0, ztop + k['fin_h']), k['fin_c'] * .45, .09)], c, tmat, thick_axis=(0, 1, 0))
    fin.parent = root; parts.append(fin)
    sz = ztop + k['fin_h'] * .97 if k['tail'] == 'T' else f_(L_ - Lt * .25)[1] * Rz + .2
    sx = xf - k['fin_h'] * .72 if k['tail'] == 'T' else XN - (L_ - Lt * .3)
    for sg in (1, -1):
        st = surface('%s_stab%s' % (name, sg), [((sx, 0, sz), k['fin_c'] * .7, .1), ((sx - k['stab_span'] / 2 * .55, sg * k['stab_span'] / 2, sz + .4), k['fin_c'] * .28, .09)], c,
                     tmat if k['tail'] == 'T' else wmat)
        st.parent = root; parts.append(st)
    # engines
    nmat = principled(name + '_nacelle', '#dfe2e6', rough=.3, metal=.35, coat=.3)
    lip = principled(name + '_lip', '#c7ccd2', rough=.2, metal=.9)
    dark = principled(name + '_dark', '#16181b', rough=.5)
    fanm = principled(name + '_fan', '#3a3f46', rough=.3, metal=.85)
    fans, engines = [], []
    R, EL = k['eng_r'], k['eng_len']
    for (es, ey, ez) in k['eng']:
        for sg in (1, -1):
            if k['tail'] == 'T': ex = XN - es
            else: ex = xle - (ey - Ry * .55) * sw + EL * .35
            eroot = bpy.data.objects.new('%s_eng%s%+d' % (name, int(ey), sg), None); c.objects.link(eroot); eroot.parent = root
            eroot.location = (ex, sg * ey, ez)
            prof = [(-.55, R * .86), (-.02, R * .88), (0., R * .96), (.05, R * 1.02), (.4, R * 1.06), (EL * .55, R * 1.0), (EL * .9, R * .78), (EL, R * .64)]
            prof = [(-x, r) for (x, r) in prof]
            nac = lathe(eroot.name + '_nac', prof, c, nmat, seg=48); nac.parent = eroot
            lipo = lathe(eroot.name + '_lip', [(.04, R * .99), (0, R * .95), (-.03, R * .89)], c, lip, seg=48); lipo.parent = eroot
            core = lathe(eroot.name + '_core', [(-EL * .92, R * .58), (-EL * 1.1, R * .4), (-EL * 1.28, R * .12), (-EL * 1.3, .02)], c, dark, seg=32); core.parent = eroot
            back = lathe(eroot.name + '_back', [(-.6, R * .86), (-.62, .05)], c, dark, seg=32); back.parent = eroot
            # fan: spinner + blades
            fan = bpy.data.objects.new(eroot.name + '_fan', None); c.objects.link(fan); fan.parent = eroot; fan.location = (-.45, 0, 0); fan.rotation_mode = 'XYZ'
            sp = lathe(eroot.name + '_spin', [(.45, .0), (.3, R * .16), (0, R * .26), (-.05, R * .27)], c, fanm, seg=32); sp.parent = fan
            Vb, Fb = [], []
            nb = 22 if R > 1 else 16
            for bi in range(nb):
                a0 = 2 * math.pi * bi / nb
                for (r_, tw) in ((R * .26, .7), (R * .84, .25)):
                    for (dx, da) in ((.12, -.11), (-.12, .11)):
                        a = a0 + da * (1 if r_ < R * .5 else .55) + 0 * tw
                        Vb.append((dx * (1.4 if r_ < R * .5 else .8), r_ * math.sin(a), r_ * math.cos(a)))
                b4 = bi * 4; Fb.append((b4, b4 + 1, b4 + 3, b4 + 2))
            bl = mesh(eroot.name + '_blades', Vb, Fb, c, fanm, smooth=False); bl.parent = fan
            so = bl.modifiers.new('t', 'SOLIDIFY'); so.thickness = .02
            fans.append(fan)
            # pylon
            bpy.ops.mesh.primitive_cube_add(size=1); py = bpy.context.active_object
            for cc in list(py.users_collection): cc.objects.unlink(py)
            c.objects.link(py); py.data.materials.append(nmat); py.parent = eroot
            if k['tail'] == 'T': py.scale = (EL * .45, abs(ey) - Ry * .9, .22); py.location = (-EL * .45, -sg * (abs(ey) - Ry * .9) / 2 - sg * R * .5, 0)
            else: py.scale = (EL * .7, .28, abs(k['wing_z'] - ez) + .4); py.location = (-EL * .55, 0, R * .6 + .2)
            engines.append(eroot); parts += [nac, lipo, core, back, sp, bl, py]
    # landing gear (hidden until needed)
    gm = principled(name + '_gear', '#8c9196', rough=.35, metal=.8); tyre = principled(name + '_tyre', '#121314', rough=.7)
    def wheel(nm, pos, r):
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=r * .7, vertices=32); w = bpy.context.active_object; w.name = nm
        for cc in list(w.users_collection): cc.objects.unlink(w)
        c.objects.link(w); w.rotation_euler = (math.pi / 2, 0, 0); w.location = pos; w.data.materials.append(tyre); return w
    def strut(nm, top, bot):
        bpy.ops.mesh.primitive_cylinder_add(radius=.14 * Ry / 2.5, depth=1, vertices=16); s = bpy.context.active_object; s.name = nm
        for cc in list(s.users_collection): cc.objects.unlink(s)
        c.objects.link(s); s.location = ((top[0] + bot[0]) / 2, (top[1] + bot[1]) / 2, (top[2] + bot[2]) / 2); s.scale.z = abs(top[2] - bot[2]); s.data.materials.append(gm); return s
    gz = -Rz - 1.4 * Ry / 2.5; gear_main = []
    for sg in (1, -1):
        gp = bpy.data.objects.new('%s_gearM%+d' % (name, sg), None); c.objects.link(gp); gp.parent = root; gp.location = (-1.2, sg * Ry * 1.25, k['wing_z'])
        stt = strut(gp.name + '_s', (0, 0, 0), (0, 0, gz - k['wing_z'])); stt.parent = gp
        for dx in (.7, -.7):
            for dy in (.35, -.35):
                w = wheel(gp.name + '_w', (dx, dy * Ry / 2.5, gz - k['wing_z']), .62 * Ry / 2.5); w.parent = gp
        gear_main.append(gp)
    gn = bpy.data.objects.new(name + '_gearN', None); c.objects.link(gn); gn.parent = root
    gn.location = (XN - Ln * .75, 0, -Rz * .55); gn.rotation_mode = 'XYZ'
    nzb = gz + .25 - gn.location.z
    stt = strut(gn.name + '_s', (0, 0, 0), (0, 0, nzb)); stt.parent = gn
    for dy in (.28, -.28):
        w = wheel(gn.name + '_w', (0, dy * Ry / 2.5, nzb), .45 * Ry / 2.5); w.parent = gn
    gear = [gn] + gear_main
    P = dict(root=root, kind=kind, k=k, XN=XN, skin=skin, f=f_, fus=fus, ws=ws, fans=fans, engines=engines, gear_main=gear_main, gear_nose=gn,
             parts=parts, mat=MAT, glass=glass, nose=np.array([XN, 0, f_(0.)[1] * Rz]), tailx=XN - L_, wheel_z=gz - .62 * Ry / 2.5)
    for g in gear:
        for ch in [g] + list(g.children_recursive): ch.hide_render = ch.hide_viewport = False
    if interior: P['cockpit'] = cockpit(P, c, name)
    return P

def gear_visible(film, P, f, on):
    for g in [P['gear_nose']] + P['gear_main']:
        film.hide([g] + list(g.children_recursive), f, not on)

# ---------------- cockpit interior ----------------
def cockpit(P, c, name):
    """floor, panel with 6 screens (node 'scr' = brightness 0..1), glareshield, pedestal with 2 throttles, 2 seats. Pilots face +X."""
    k = P['k']; Ln, Ry, Rz, XN = k['Ln'], k['Ry'], k['Rz'], P['XN']
    s_eye = Ln * 1.05; f, zc = P['f'](s_eye); floor_z = zc * Rz - Rz * f * .1
    x_eye = XN - s_eye
    interior = principled(name + '_interior', '#3d4248', rough=.7)
    panel = principled(name + '_panel', '#24282d', rough=.55)
    scr = principled(name + '_screen', '#0a0f14', rough=.2, emit='#4bd0ff', estr=0.)
    nt = scr.node_tree; v = nt.nodes.new('ShaderNodeValue'); v.name = 'scr'; v.outputs[0].default_value = 1.
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 2.5; nt.links.new(v.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], nt.nodes['Principled BSDF'].inputs['Emission Strength'])
    tex = nt.nodes.new('ShaderNodeTexWave'); tex.inputs['Scale'].default_value = 3.; tex.wave_type = 'BANDS'
    tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], tex.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeMix'); ramp.data_type = 'RGBA'; nt.links.new(tex.outputs['Fac'], ramp.inputs['Factor'])
    ramp.inputs[6].default_value = lin('#1e6fd6'); ramp.inputs[7].default_value = lin('#c89a3b')
    nt.links.new(ramp.outputs[2], nt.nodes['Principled BSDF'].inputs['Emission Color'])
    gauge = principled(name + '_gauge', '#f2f2ee', rough=.3, emit='#f2f2ee', estr=.8)
    seat = principled(name + '_seat', '#2b3a4f', rough=.8)
    def box(nm, loc, size, mat, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.active_object; o.name = nm
        for cc in list(o.users_collection): cc.objects.unlink(o)
        c.objects.link(o); o.location = loc; o.scale = size; o.rotation_euler = rot; o.data.materials.append(mat); o.parent = P['root']; return o
    out = []
    out.append(box(name + '_floor', (x_eye + .4, 0, floor_z - .03), (3.6, Ry * 1.7, .06), interior))
    xp = XN - Ln * .62
    out.append(box(name + '_panelB', (xp, 0, floor_z + .62), (.12, Ry * 1.3, 1.25), panel, rot=(0, math.radians(-12), 0)))
    out.append(box(name + '_glare', (xp - .12, 0, floor_z + 1.27), (.42, Ry * 1.25, .1), panel))
    screens = []
    for i, y in enumerate((-.95, -.55, -.15, .15, .55, .95)):
        y *= Ry / 2.5
        s = box('%s_scr%d' % (name, i), (xp - .15, y, floor_z + .92), (.02, .3 * Ry / 2.5, .26), scr, rot=(0, math.radians(-12), 0)); screens.append(s)
    for i, y in enumerate((-.12, 0, .12)):
        bpy.ops.mesh.primitive_cylinder_add(radius=.045, depth=.02, vertices=24); g = bpy.context.active_object
        for cc in list(g.users_collection): cc.objects.unlink(g)
        c.objects.link(g); g.rotation_euler = (0, math.radians(90 - 12), 0); g.location = (xp - .085, y, floor_z + .62); g.data.materials.append(gauge); g.parent = P['root']; out.append(g)
    out.append(box(name + '_pedestal', (xp - .75, 0, floor_z + .38), (1.1, .42, .76), panel))
    thr = [box('%s_thr%d' % (name, i), (xp - .62, y, floor_z + .86), (.05, .04, .22), principled(name + '_thrm%d' % i, '#d8d8d8', rough=.3, metal=.6)) for i, y in enumerate((-.07, .07))]
    seats = {}
    for side, sg in (('L', 1), ('R', -1)):
        y = sg * .62 * Ry / 2.5
        seats[side] = [box('%s_seat%s_b' % (name, side), (x_eye - .25, y, floor_z + .45), (.55, .55, .12), seat),
                       box('%s_seat%s_k' % (name, side), (x_eye - .55, y, floor_z + .95), (.12, .52, .95), seat, rot=(0, math.radians(-10), 0))]
    lamp = bpy.data.objects.new(name + '_cabinlight', bpy.data.lights.new(name + '_cabinlight', 'AREA')); c.objects.link(lamp); lamp.parent = P['root']
    lamp.data.size = 1.2; lamp.data.energy = 60.; lamp.data.color = (1, .93, .85); lamp.location = (x_eye - .6, 0, floor_z + 2.0)
    return dict(screens=screens, scr_mat=scr, throttles=thr, seats=seats, floor_z=floor_z, x_eye=x_eye, xp=xp, objs=out, light=lamp,
                seatL=np.array([x_eye - .25, .62 * Ry / 2.5, floor_z + .5]), seatR=np.array([x_eye - .25, -.62 * Ry / 2.5, floor_z + .5]))

# ---------------- world pieces ----------------
def land(kind='lakes', size=60000., z=0., c=None, scale=1.):
    """a huge ground seen from the air: 'lakes' (forest + lakes), 'farm' (fields), 'sea'"""
    c = c or coll('land')
    bpy.ops.mesh.primitive_plane_add(size=size); g = bpy.context.active_object; g.name = 'land_' + kind
    for cc in list(g.users_collection): cc.objects.unlink(g)
    c.objects.link(g); g.location = (0, 0, z)
    m = bpy.data.materials.new('land_' + kind); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 2.2e-4 * size / scale; n1.inputs['Detail'].default_value = 9.
    n1.inputs['Roughness'].default_value = .62; L.new(tc.outputs['Generated'], n1.inputs['Vector'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 3e-3 * size / scale; n2.inputs['Detail'].default_value = 4.; L.new(tc.outputs['Generated'], n2.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); L.new(n1.outputs['Fac'], cr.inputs['Fac']); e = cr.color_ramp.elements
    if kind == 'lakes':
        e[0].position, e[0].color = .40, lin('#2a5a78'); e[1].position, e[1].color = .415, lin('#24402a'); e.new(.6).color = lin('#3c5a33')
    elif kind == 'farm':
        e[0].position, e[0].color = .3, lin('#6f8a45'); e[1].position, e[1].color = .7, lin('#b6a36a')
    else:
        e[0].position, e[0].color = 0., lin('#1f4f6d'); e[1].position, e[1].color = 1., lin('#2c6b8a')
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = .35
    L.new(cr.outputs['Color'], mx.inputs[6]); L.new(n2.outputs['Color'], mx.inputs[7]); L.new(mx.outputs[2], b.inputs['Base Color'])
    wr = N.new('ShaderNodeMath'); wr.operation = 'LESS_THAN'; wr.inputs[1].default_value = .41; L.new(n1.outputs['Fac'], wr.inputs[0])
    rg = N.new('ShaderNodeMapRange'); rg.inputs['To Min'].default_value = .85; rg.inputs['To Max'].default_value = .08; L.new(wr.outputs[0], rg.inputs['Value'])
    L.new(rg.outputs['Result'], b.inputs['Roughness'])
    g.data.materials.append(m); return g

def clouds(z=2500., size=80000., cover=.5, c=None, color='#ffffff', scale=1.):
    """a flat sea of clouds (noise alpha), cheap in EEVEE; stack two at slightly different heights for depth"""
    c = c or coll('clouds'); out = []
    for i, dz in enumerate((0., 60.)):
        bpy.ops.mesh.primitive_plane_add(size=size); g = bpy.context.active_object; g.name = 'cloud%d' % i
        for cc in list(g.users_collection): cc.objects.unlink(g)
        c.objects.link(g); g.location = (0, 0, z + dz)
        m = bpy.data.materials.new('cloud%d' % i); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; b = N['Principled BSDF']
        try: m.surface_render_method = 'BLENDED'
        except Exception: m.blend_method = 'BLEND'
        tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = (3e-4 + 1e-4 * i) * size / scale
        nz.inputs['Detail'].default_value = 8.; nz.inputs['Roughness'].default_value = .6; L.new(tc.outputs['Generated'], nz.inputs['Vector'])
        mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 1 - cover - .02; mr.inputs['From Max'].default_value = 1 - cover + .16
        L.new(nz.outputs['Fac'], mr.inputs['Value']); L.new(mr.outputs['Result'], b.inputs['Alpha'])
        b.inputs['Base Color'].default_value = lin(color); b.inputs['Roughness'].default_value = 1.
        try: b.inputs['Subsurface Weight'].default_value = 0.
        except KeyError: pass
        g.data.materials.append(m); g.visible_shadow = False; out.append(g)
    return out

def runway(length=2000., width=45., c=None, rail=False, name='runway'):
    """asphalt strip along X centred at the origin, with centre dashes, edge lines and threshold bars; rail=True adds a guardrail down the middle"""
    c = c or coll(name)
    bpy.ops.mesh.primitive_plane_add(size=1); r = bpy.context.active_object; r.name = name
    for cc in list(r.users_collection): cc.objects.unlink(r)
    c.objects.link(r); r.scale = (length, width, 1); r.location = (0, 0, .02)
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp.inputs[0])
    def M(op, a, b_):
        n = N.new('ShaderNodeMath'); n.operation = op
        (L.new(a, n.inputs[0]) if not isinstance(a, (int, float)) else n.inputs[0].__setattr__('default_value', a))
        (L.new(b_, n.inputs[1]) if not isinstance(b_, (int, float)) else n.inputs[1].__setattr__('default_value', b_)); return n.outputs[0]
    x, y = sp.outputs['X'], sp.outputs['Y']                          # object space: -0.5..0.5
    ay = M('ABSOLUTE', y, 0.)
    dash = M('MULTIPLY', M('LESS_THAN', ay, .45 / width), M('LESS_THAN', M('FRACT', M('MULTIPLY', x, length / 60.), 0.), .5))
    edge = M('LESS_THAN', M('ABSOLUTE', M('SUBTRACT', ay, .46), 0.), .4 / width)
    thr = M('MULTIPLY', M('GREATER_THAN', M('ABSOLUTE', x, 0.), .5 - 30 / length), M('LESS_THAN', M('FRACT', M('MULTIPLY', y, width / 3.6), 0.), .55))
    paint = M('MINIMUM', M('MAXIMUM', M('MAXIMUM', dash, edge), thr), 1.)
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 300.; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; L.new(nz.outputs['Fac'], mx.inputs['Factor']); mx.inputs[6].default_value = lin('#2b2d30'); mx.inputs[7].default_value = lin('#3e4044')
    m2 = N.new('ShaderNodeMix'); m2.data_type = 'RGBA'; L.new(paint, m2.inputs['Factor']); L.new(mx.outputs[2], m2.inputs[6]); m2.inputs[7].default_value = lin('#e9e9e4')
    L.new(m2.outputs[2], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .8
    r.data.materials.append(m); out = [r]
    if rail:
        rm = principled(name + '_rail', '#b8bcc0', rough=.3, metal=.85)
        bpy.ops.mesh.primitive_cube_add(size=1); g = bpy.context.active_object; g.name = name + '_rail'
        for cc in list(g.users_collection): cc.objects.unlink(g)
        c.objects.link(g); g.scale = (length * .7, .12, .35); g.location = (-length * .1, 0, .55); g.data.materials.append(rm); out.append(g)
        for i in range(int(length * .7 / 4)):
            bpy.ops.mesh.primitive_cube_add(size=1); p = bpy.context.active_object
            for cc in list(p.users_collection): cc.objects.unlink(p)
            c.objects.link(p); p.scale = (.1, .1, .7); p.location = (-length * .45 + i * 4, 0, .35); p.data.materials.append(rm); out.append(p)
    return out
