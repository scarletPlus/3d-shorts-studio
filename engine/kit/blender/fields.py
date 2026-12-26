# Rice fields for the sets. Irregular blocks (Voronoi, ~200 m) bounded by raised dirt paths or canals; each block cut into
# long family plots (strips 9-20 m wide, 25-70 m long) at its own angle; every plot at its own stage for the season.
# The layout is ONE node builder used both in the ground shader and in a geometry-nodes probe, so rice rows, bund grass and
# border trees placed from numpy land exactly in the plots the shader draws.
import bpy, math
import numpy as np
from mathutils import Vector
import lib as LB

# stages: 0 flooded (just planted), 1 young rice, 2 seedbed / green rice, 3 ploughed mud, 4 stubble, 5 fallow grass, 6 vegetable beds
SEASONS = {
    # wet season: one crop is in, the next one is going into flooded fields
    'wet': [(3, .06), (0, .34), (1, .38), (2, .12), (5, .06), (4, .04)],
    # dry season: harvested and dry, some fields flooded again, vegetables on the higher plots
    'dry': [(3, .16), (0, .14), (6, .12), (5, .20), (4, .38)],
}
P_DEF = dict(block=210., theta0=.35, spread=1.1, wmin=9., wmax=20., lmin=25., lmax=70., bund=.3, path=1.35, canal=.6, inst=0.)

def _M(N, L):
    def M(op, a, b=None, c=None):
        n = N.new('ShaderNodeMath'); n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = float(v)
            else: L.new(v, n.inputs[i])
        return n.outputs[0]
    return M

def _thresholds(season, seed=0):
    """fm = .55 f + .45 b (two uniforms): the quantiles that give each stage its share"""
    rg = np.random.default_rng(seed); fm = .55 * rg.random(400000) + .45 * rg.random(400000)
    w = np.array([s[1] for s in SEASONS[season]]); cw = np.cumsum(w / w.sum())[:-1]
    return [float(np.quantile(fm, q)) for q in cw]

def logic(N, L, pos, season, P=None):
    """the field layout as nodes; works in shader and geometry-node trees. pos: world position socket. Returns a dict of float sockets."""
    P = dict(P_DEF, **(P or {})); M = _M(N, L)
    sp = N.new('ShaderNodeSeparateXYZ'); L.new(pos, sp.inputs[0]); x, y = sp.outputs[0], sp.outputs[1]
    cb = N.new('ShaderNodeCombineXYZ'); L.new(x, cb.inputs[0]); L.new(y, cb.inputs[1])
    def vor(feature):
        v = N.new('ShaderNodeTexVoronoi'); v.voronoi_dimensions = '2D'; v.feature = feature; v.distance = 'EUCLIDEAN'
        v.inputs['Scale'].default_value = 1. / P['block']; v.inputs['Randomness'].default_value = .85; L.new(cb.outputs[0], v.inputs['Vector']); return v
    vo = vor('F1'); ve = vor('DISTANCE_TO_EDGE')
    cs = N.new('ShaderNodeSeparateXYZ'); L.new(vo.outputs['Color'], cs.inputs[0]); r, g, b = cs.outputs[0], cs.outputs[1], cs.outputs[2]
    ps = N.new('ShaderNodeSeparateXYZ'); L.new(vo.outputs['Position'], ps.inputs[0]); ox, oy = ps.outputs[0], ps.outputs[1]
    th = M('ADD', P['theta0'], M('MULTIPLY', M('SUBTRACT', r, .5), P['spread']))
    c_, s_ = M('COSINE', th), M('SINE', th)
    dx = M('SUBTRACT', x, ox); dy = M('SUBTRACT', y, oy)
    u = M('ADD', M('MULTIPLY', dx, c_), M('MULTIPLY', dy, s_)); v = M('SUBTRACT', M('MULTIPLY', dy, c_), M('MULTIPLY', dx, s_))
    key = M('FLOOR', M('MULTIPLY', r, 997.))
    W = M('ADD', P['wmin'], M('MULTIPLY', g, P['wmax'] - P['wmin']))
    def white(a_, b_, c3):
        cc = N.new('ShaderNodeCombineXYZ')
        for i, q in enumerate((a_, b_, c3)):
            if isinstance(q, (int, float)): cc.inputs[i].default_value = float(q)
            else: L.new(q, cc.inputs[i])
        w = N.new('ShaderNodeTexWhiteNoise'); w.noise_dimensions = '3D'; L.new(cc.outputs[0], w.inputs['Vector']); return w.outputs['Value']
    qi = M('DIVIDE', u, W); i = M('FLOOR', qi); fu = M('SUBTRACT', qi, i)
    n1 = white(i, key, 1.); n2 = white(i, key, 2.)
    Ls = M('ADD', P['lmin'], M('MULTIPLY', n1, P['lmax'] - P['lmin'])); sh = M('MULTIPLY', n2, Ls)
    qj = M('DIVIDE', M('ADD', v, sh), Ls); j = M('FLOOR', qj); fv = M('SUBTRACT', qj, j)
    f = white(i, j, M('ADD', key, 1000.)); f2 = white(j, i, M('ADD', key, 2000.))
    db = M('MINIMUM', M('MULTIPLY', M('MINIMUM', fu, M('SUBTRACT', 1., fu)), W), M('MULTIPLY', M('MINIMUM', fv, M('SUBTRACT', 1., fv)), Ls))
    de = M('MULTIPLY', ve.outputs['Distance'], P['block'])
    fm = M('ADD', M('MULTIPLY', f, .55), M('MULTIPLY', b, .45))
    s = None
    for k, t in enumerate(_thresholds(season)):
        gt = M('GREATER_THAN', fm, t); s = gt if s is None else M('ADD', s, gt)
    # canals instead of paths on some block borders, tree lines on others (low-frequency noise along the borders)
    nz = N.new('ShaderNodeTexNoise'); nz.noise_dimensions = '2D'; nz.inputs['Scale'].default_value = 1. / 260.; nz.inputs['Detail'].default_value = 1.
    L.new(cb.outputs[0], nz.inputs['Vector'])
    nt = N.new('ShaderNodeTexNoise'); nt.noise_dimensions = '2D'; nt.inputs['Scale'].default_value = 1. / 140.; nt.inputs['Detail'].default_value = 1.
    L.new(cb.outputs[0], nt.inputs['Vector'])
    canal = M('GREATER_THAN', nz.outputs['Fac'], P['canal'])
    return dict(s=s, f=f, f2=f2, fm=fm, db=db, de=de, u=u, v=v, W=W, L=Ls, th=th, key=key, ox=ox, oy=oy, fu=fu, fv=fv, i=i, j=j,
                canal=canal, trees=nt.outputs['Fac'], bias=b)

# ---------------- the shader ----------------
def _mix(N, L, f, a, b, dt='RGBA'):
    mx = N.new('ShaderNodeMix'); mx.data_type = dt
    for sock, val in (('Factor', f), ('A', a), ('B', b)):
        i = mx.inputs[sock] if (dt != 'RGBA' or sock == 'Factor') else mx.inputs[6 if sock == 'A' else 7]
        if isinstance(val, (int, float)): i.default_value = float(val) if dt != 'RGBA' or sock == 'Factor' else LB.rgba('#000000')
        elif isinstance(val, tuple): i.default_value = val
        elif isinstance(val, str): i.default_value = LB.rgba(val)
        else: L.new(val, i)
    return mx.outputs['Result'] if dt != 'RGBA' else mx.outputs[2]

def _step(N, L, x, a, b):
    mr = N.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; L.new(x, mr.inputs[0])
    for i, q in ((1, a), (2, b)):
        if isinstance(q, (int, float)): mr.inputs[i].default_value = q
        else: L.new(q, mr.inputs[i])
    return mr.outputs[0]

def paddy_nodes(N, L, wp, season, P=None):
    """-> (color, roughness, height, water, ripple) sockets for the paddy land"""
    P = dict(P_DEF, **(P or {})); M = _M(N, L); X = lambda f, a, b, dt='RGBA': _mix(N, L, f, a, b, dt); ST = lambda x, a, b: _step(N, L, x, a, b)
    G = logic(N, L, wp, season, P)
    # view-dependent level of detail: rows and furrows fade to their average once a pixel covers more than ~8 cm of ground
    cam = N.new('ShaderNodeCameraData'); geo = N.new('ShaderNodeNewGeometry')
    dp = N.new('ShaderNodeVectorMath'); dp.operation = 'DOT_PRODUCT'; L.new(geo.outputs['Normal'], dp.inputs[0]); L.new(geo.outputs['Incoming'], dp.inputs[1])
    cosv = M('MAXIMUM', M('ABSOLUTE', dp.outputs['Value']), .03)
    foot = M('DIVIDE', M('MULTIPLY', cam.outputs['View Distance'], .00055), cosv)
    lod = M('SUBTRACT', 1., ST(foot, .04, .12))                     # 1 = draw rows, 0 = average
    graze = M('SUBTRACT', 1., ST(cosv, .05, .5))                    # 1 at grazing angles: blades hide the water
    fine = N.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 2.2; fine.inputs['Detail'].default_value = 8.; L.new(wp, fine.inputs['Vector'])
    mid = N.new('ShaderNodeTexNoise'); mid.inputs['Scale'].default_value = .09; mid.inputs['Detail'].default_value = 5.; L.new(wp, mid.inputs['Vector'])
    big = N.new('ShaderNodeTexNoise'); big.inputs['Scale'].default_value = .012; big.inputs['Detail'].default_value = 3.; L.new(wp, big.inputs['Vector'])
    ff, fmid = fine.outputs['Fac'], mid.outputs['Fac']
    # rows (along each plot's length) and clumps along the rows
    row = M('SUBTRACT', 1., ST(M('ABSOLUTE', M('SUBTRACT', M('FRACT', M('DIVIDE', G['u'], .25)), .5)), .12, .3))
    clp = M('SUBTRACT', 1., ST(M('ABSOLUTE', M('SUBTRACT', M('FRACT', M('DIVIDE', G['v'], .2)), .5)), .2, .42))
    pat = M('MULTIPLY', row, clp)
    pt = N.new('ShaderNodeTexNoise'); pt.inputs['Scale'].default_value = .35; pt.inputs['Detail'].default_value = 4.; pt.inputs['Roughness'].default_value = .6; L.new(wp, pt.inputs['Vector'])
    patch = M('SUBTRACT', pt.outputs['Fac'], .5)                       # -.5 .. .5: thinner and thicker rice inside a plot
    wn_ = N.new('ShaderNodeTexNoise'); wn_.inputs['Scale'].default_value = .045; wn_.inputs['Detail'].default_value = 2.; L.new(wp, wn_.inputs['Vector'])
    wind = ST(wn_.outputs['Fac'], .45, .62)                            # 1 = ruffled water (dull), 0 = calm (mirror)
    # where rice is instanced (within P['inst'] metres of the lens) the shader leaves the plants to the instances: water only
    instk = ST(cam.outputs['View Distance'], P['inst'] * .82, P['inst']) if P['inst'] > 0 else 1.
    def cov(avg):                                                    # coverage: the row pattern near, its average far, more toward the horizon
        c0 = X(lod, avg, M('MULTIPLY', pat, M('MINIMUM', 1., M('MULTIPLY', avg, 3.2))), 'FLOAT')
        c0 = M('MAXIMUM', 0., M('ADD', c0, M('MULTIPLY', patch, M('MULTIPLY', avg, 1.1))))
        return M('MULTIPLY', M('MINIMUM', 1., M('ADD', c0, M('MULTIPLY', graze, M('MULTIPLY', avg, 1.6)))), instk)
    tint = M('ADD', .93, M('MULTIPLY', G['f2'], .14))
    WAT = X(M('MULTIPLY', fmid, .7), '#6a6853', '#7f7b62')           # turbid silt water
    WAT = X(M('MULTIPLY', G['f2'], .5), WAT, '#4f5444')
    WAT = X(M('MULTIPLY', ST(pt.outputs['Fac'], .55, .7), .45), WAT, '#55603a')      # algae
    wrough = X(wind, .025, .14, 'FLOAT')
    GR = X(G['f2'], '#6f8b3e', '#8fa452'); GR = X(M('MULTIPLY', M('SUBTRACT', ff, .3), .7), GR, '#587636')
    cols = {}; rgh = {}; wat = {}
    c1 = cov(M('ADD', .3, M('MULTIPLY', G['f2'], .25)))
    c0 = cov(.1)
    cols[0] = X(c0, WAT, GR); rgh[0] = X(c0, wrough, .6, 'FLOAT'); wat[0] = M('SUBTRACT', 1., c0)
    cols[1] = X(c1, WAT, GR); rgh[1] = X(c1, wrough, .6, 'FLOAT'); wat[1] = M('SUBTRACT', 1., c1)
    c2 = M('MULTIPLY', M('ADD', .82, M('MULTIPLY', ff, .3)), instk)
    cols[2] = X(c2, WAT, X(M('MULTIPLY', ff, .5), X(G['f2'], '#577b31', '#6c8f3d'), '#47692c')); rgh[2] = X(c2, wrough, .62, 'FLOAT'); wat[2] = M('SUBTRACT', 1., c2)
    fur = M('SUBTRACT', 1., ST(M('ABSOLUTE', M('SUBTRACT', M('FRACT', M('DIVIDE', G['u'], .45)), .5)), .1, .35))
    mud = X(M('MULTIPLY', fur, lod), '#64594a', '#4c4436'); mud = X(M('MULTIPLY', ff, .4), mud, '#6f6552')
    mud = X(M('MULTIPLY', ST(fmid, .55, .65), .8), mud, WAT)                     # puddles in the ploughed mud
    cols[3] = mud; rgh[3] = X(M('MULTIPLY', ST(fmid, .55, .65), .8), X(ff, .3, .55, 'FLOAT'), .04, 'FLOAT'); wat[3] = M('MULTIPLY', ST(fmid, .55, .65), .8)
    stb = X(M('MULTIPLY', M('MULTIPLY', row, clp), lod), X(G['f2'], '#a8925c', '#c2ad72'), '#6e5f3c')
    cols[4] = X(M('MULTIPLY', M('SUBTRACT', fmid, .4), .8), stb, '#8a7a4c'); rgh[4] = .9; wat[4] = 0.
    cols[5] = X(M('MULTIPLY', M('SUBTRACT', ff, .35), .9), X(G['f2'], '#76813f', '#9a9558'), '#5f6b33'); rgh[5] = .85; wat[5] = 0.
    bed = M('SUBTRACT', 1., ST(M('ABSOLUTE', M('SUBTRACT', M('FRACT', M('DIVIDE', G['u'], 1.3)), .5)), .22, .32))
    cols[6] = X(X(lod, .55, bed, 'FLOAT'), '#5b4632', X(ff, '#3f6e25', '#6a9238')); rgh[6] = .75; wat[6] = 0.
    order = [s for s, _ in SEASONS[season]]
    return G, cols, rgh, wat, order, (X, M, ST, ff, fmid, big, tint, lod)

def paddy(N, L, wp, season, P=None):
    """-> (color, roughness, height, water) sockets for the paddy land, the whole layout included (bunds, paths, canals)"""
    P = dict(P_DEF, **(P or {})); M = _M(N, L); X = lambda f, a, b, dt='RGBA': _mix(N, L, f, a, b, dt); ST = lambda x, a, b: _step(N, L, x, a, b)
    G, cols, rgh, wat, order, (_, _, _, ff, fmid, big, tint, lod) = paddy_nodes(N, L, wp, season, P)
    col = cols[order[0]]; rg = rgh[order[0]]; wt = wat[order[0]]
    for k, stg in enumerate(order[1:]):
        m = M('GREATER_THAN', G['s'], k + .5)
        col = X(m, col, cols[stg]); rg = X(m, rg, rgh[stg], 'FLOAT'); wt = X(m, wt, wat[stg], 'FLOAT')
    # each plot a little lighter or darker
    tm = N.new('ShaderNodeMix'); tm.data_type = 'RGBA'; tm.blend_type = 'MULTIPLY'; tm.inputs['Factor'].default_value = 1.
    L.new(col, tm.inputs[6]); cc = N.new('ShaderNodeCombineXYZ'); L.new(tint, cc.inputs[0]); L.new(tint, cc.inputs[1]); L.new(tint, cc.inputs[2]); L.new(cc.outputs[0], tm.inputs[7])
    col = tm.outputs[2]
    # bunds between plots: grass with a trodden top
    bw = M('ADD', P['bund'], M('MULTIPLY', M('SUBTRACT', fmid, .5), .16))
    bund = M('SUBTRACT', 1., ST(G['db'], M('MULTIPLY', bw, .7), bw))
    btop = M('SUBTRACT', 1., ST(G['db'], .04, .12))
    bcol = X(M('MULTIPLY', btop, .3), X(M('MULTIPLY', ff, .8), '#5d6c38', '#747a46'), '#7d7256')
    if season == 'dry': bcol = X(.45, bcol, '#9a8c5e')
    col = X(bund, col, bcol); rg = X(bund, rg, .88, 'FLOAT'); wt = X(bund, wt, 0., 'FLOAT')
    # block borders: raised dirt paths with grass verges, or canals
    pw = M('ADD', P['path'], M('MULTIPLY', M('SUBTRACT', fmid, .5), .6))
    path = M('SUBTRACT', 1., ST(G['de'], pw, M('ADD', pw, .45)))
    core = M('SUBTRACT', 1., ST(G['de'], M('MULTIPLY', pw, .45), M('MULTIPLY', pw, .65)))
    pcol = X(core, X(M('MULTIPLY', ff, .8), '#5f6e34', '#7f8448'), X(ff, '#857558', '#9c8a6a'))
    ccol = X(core, '#5f6e34', '#262b20')
    pcol = X(G['canal'], pcol, ccol)
    col = X(path, col, pcol)
    rg = X(path, rg, X(G['canal'], .8, X(core, .8, .04, 'FLOAT'), 'FLOAT'), 'FLOAT')
    wt = X(path, wt, M('MULTIPLY', G['canal'], core), 'FLOAT')
    # large-scale variation: haze of silt, darker wet patches
    col = X(M('MULTIPLY', M('SUBTRACT', big.outputs['Fac'], .45), .35), col, '#6a6a45')
    hgt = M('ADD', M('MULTIPLY', bund, .25), M('MULTIPLY', path, X(G['canal'], .45, M('SUBTRACT', .45, M('MULTIPLY', core, .8)), 'FLOAT')))
    return col, rg, hgt, wt, G

def ground_mat(name, season, wood=False, P=None, dry=None):
    """the hero ground: attribute 'paddy' (1 = rice land: the field layout), 'air' (1 = short dry grass and bare soil),
    'wood' (far hills: canopy). Dry land is grass, bare soil and big soft patches of colour. season: 'wet' or 'dry'."""
    m = LB._nm(name); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    wp = N.new('ShaderNodeNewGeometry').outputs['Position']; tc = N.new('ShaderNodeTexCoord')
    _m = lambda N, L, *q: _M(N, L)(*q); _st = _step; X = lambda f, a, c, dt='RGBA': _mix(N, L, f, a, c, dt)
    def tex(ts, sc_, tint=None):
        mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (sc_,) * 3; L.new(tc.outputs['Object'], mp.inputs['Vector'])
        out = []
        for fn, nc in (('color.jpg', False), ('rough.jpg', True), ('normal.jpg', True)):
            t = N.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(LB.ASSETS + '/textures/%s/%s' % (ts, fn), check_existing=True); t.projection = 'FLAT'
            if nc: t.image.colorspace_settings.name = 'Non-Color'
            L.new(mp.outputs['Vector'], t.inputs['Vector']); out.append(t.outputs['Color'])
        if tint: mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.; L.new(out[0], mx.inputs[6]); mx.inputs[7].default_value = LB.rgba(tint); out[0] = mx.outputs[2]
        return out
    gA = tex('grass', .3, '#a9a47e'); gB = tex('dirt', .5, '#b08f74')
    big = N.new('ShaderNodeTexNoise'); big.inputs['Scale'].default_value = .012; big.inputs['Detail'].default_value = 6.; L.new(wp, big.inputs['Vector'])
    sm = N.new('ShaderNodeTexNoise'); sm.inputs['Scale'].default_value = .2; sm.inputs['Detail'].default_value = 8.; L.new(wp, sm.inputs['Vector'])
    air = N.new('ShaderNodeAttribute'); air.attribute_name = 'air'
    soil = _m(N, L, 'MULTIPLY', _st(N, L, _m(N, L, 'ADD', big.outputs['Fac'], _m(N, L, 'MULTIPLY', sm.outputs['Fac'], .35)), .7, .78), .8)
    dcol = X(soil, gA[0], gB[0])
    dcol = X(_m(N, L, 'MULTIPLY', air.outputs['Fac'], .25), dcol, '#9d9468')
    dcol = X(_m(N, L, 'MULTIPLY', _m(N, L, 'SUBTRACT', big.outputs['Fac'], .4), .5), dcol, '#7f8452')
    drs = N.new('ShaderNodeSeparateColor'); L.new(X(soil, gA[1], gB[1]), drs.inputs[0])
    dn = X(soil, gA[2], gB[2])
    m1 = N.new('ShaderNodeTexNoise'); m1.inputs['Scale'].default_value = .0035; m1.inputs['Detail'].default_value = 4.; L.new(wp, m1.inputs['Vector'])
    m2 = N.new('ShaderNodeTexNoise'); m2.inputs['Scale'].default_value = .03; m2.inputs['Detail'].default_value = 5.; L.new(wp, m2.inputs['Vector'])
    mv = _m(N, L, 'ADD', m1.outputs['Fac'], _m(N, L, 'MULTIPLY', _m(N, L, 'SUBTRACT', m2.outputs['Fac'], .5), .6))
    dcol = X(_st(N, L, mv, .52, .68), dcol, '#a59a62')
    dcol = X(_m(N, L, 'MULTIPLY', _st(N, L, mv, .42, .3), .7), dcol, '#56683a')
    drough = drs.outputs[0]
    dh = None
    if dry: dcol, drough, dn, dh = dry(N, L, wp, dcol, drough, dn, air.outputs['Fac'])
    pcol, prough, phgt, pwat, G = paddy(N, L, wp, season, P)
    pa = N.new('ShaderNodeAttribute'); pa.attribute_name = 'paddy'
    pk = _st(N, L, pa.outputs['Fac'], .45, .55)
    col_ = X(pk, dcol, pcol); rgh = X(pk, drough, prough, 'FLOAT')
    if wood:
        wa = N.new('ShaderNodeAttribute'); wa.attribute_name = 'wood'
        c1 = N.new('ShaderNodeTexVoronoi'); c1.inputs['Scale'].default_value = .09; L.new(wp, c1.inputs['Vector'])
        c2 = N.new('ShaderNodeTexNoise'); c2.inputs['Scale'].default_value = .02; c2.inputs['Detail'].default_value = 5.; L.new(wp, c2.inputs['Vector'])
        cr = N.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements; e[0].color = LB.rgba('#5d7a3a'); e[0].position = .0; e[1].color = LB.rgba('#22331a'); e[1].position = .55
        L.new(c1.outputs['Distance'], cr.inputs[0])
        ccol = X(_m(N, L, 'MULTIPLY', c2.outputs['Fac'], .5), cr.outputs['Color'], '#40582c')
        wk = _st(N, L, wa.outputs['Fac'], .35, .65)
        col_ = X(wk, col_, ccol); rgh = X(wk, rgh, .9, 'FLOAT')
    L.new(col_, b.inputs['Base Color']); L.new(rgh, b.inputs['Roughness'])
    # water: wind ripples (fine bump) only where there is water; dry land keeps its texture normals; bunds and paths raised
    rip = N.new('ShaderNodeTexNoise'); rip.inputs['Scale'].default_value = 3.5; rip.inputs['Detail'].default_value = 3.
    rmap = N.new('ShaderNodeMapping'); rmap.inputs['Scale'].default_value = (1., 2.6, 1.); L.new(wp, rmap.inputs['Vector']); L.new(rmap.outputs['Vector'], rip.inputs['Vector'])
    wk_ = _m(N, L, 'MULTIPLY', pk, pwat)
    nm = N.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = .8; L.new(dn, nm.inputs['Color'])
    nm_s = _m(N, L, 'MULTIPLY', _m(N, L, 'SUBTRACT', 1., pk), .8); L.new(nm_s, nm.inputs['Strength'])
    hb = N.new('ShaderNodeBump'); hb.inputs['Strength'].default_value = .7; hb.inputs['Distance'].default_value = .3
    hh_ = _m(N, L, 'MULTIPLY', phgt, pk)
    if dh is not None: hh_ = _m(N, L, 'ADD', hh_, _m(N, L, 'MULTIPLY', dh, _m(N, L, 'SUBTRACT', 1., pk)))
    L.new(hh_, hb.inputs['Height']); L.new(nm.outputs['Normal'], hb.inputs['Normal'])
    rb = N.new('ShaderNodeBump'); rb.inputs['Distance'].default_value = .004
    L.new(_m(N, L, 'MULTIPLY', wk_, .35), rb.inputs['Strength']); L.new(rip.outputs['Fac'], rb.inputs['Height']); L.new(hb.outputs['Normal'], rb.inputs['Normal'])
    L.new(rb.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Specular IOR Level'].default_value = .5
    L.new(_m(N, L, 'ADD', .5, _m(N, L, 'MULTIPLY', wk_, .6)), b.inputs['Specular IOR Level'])
    return m

# ---------------- the probe: the same layout evaluated on points, read back into numpy ----------------
_PROBE = {}
def probe(Pts, season, P=None, keys=('s', 'db', 'de', 'u', 'v', 'th', 'W', 'L', 'key', 'ox', 'oy', 'canal', 'trees', 'f2')):
    Pts = np.asarray(Pts, np.float32).reshape(-1, 3); n = len(Pts)
    if n == 0: return {k: np.zeros(0, np.float32) for k in keys}
    tk = (season, tuple(sorted((P or {}).items())))
    g = _PROBE.get(tk)
    if g is None:
        g = bpy.data.node_groups.new('fieldprobe', 'GeometryNodeTree')
        g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        N = g.nodes; L = g.links; gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput'); pos = N.new('GeometryNodeInputPosition')
        G = logic(N, L, pos.outputs['Position'], season, P)
        cur = gi.outputs[0]
        for k in keys:
            s = N.new('GeometryNodeStoreNamedAttribute'); s.data_type = 'FLOAT'; s.domain = 'POINT'; s.inputs['Name'].default_value = 'p_' + k
            L.new(cur, s.inputs['Geometry']); L.new(G[k], s.inputs['Value']); cur = s.outputs['Geometry']
        L.new(cur, go.inputs[0]); _PROBE[tk] = g
    me = bpy.data.meshes.new('probe'); me.vertices.add(n); me.vertices.foreach_set('co', Pts.ravel()); me.update()
    ob = bpy.data.objects.new('probe', me); bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('p', 'NODES'); md.node_group = g
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); em = ev.to_mesh()
    out = {}
    for k in keys:
        a = np.empty(len(em.vertices), np.float32); em.attributes['p_' + k].data.foreach_get('value', a); out[k] = a
    ev.to_mesh_clear(); bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me)
    return out

# ---------------- rice in rows, grass on the bunds and verges, trees along some borders, near the cameras ----------------
def near_rice(name, cams, season, inpaddy, zfn, c, full=72., far=76., P=None, seed=0):
    """rice clumps in their rows in the young/green plots the cameras see (state 1 full size, 0 seedlings, 2 dense)"""
    import cover as CV
    P_ = dict(P_DEF, **(P or {})); rg = np.random.default_rng(seed)
    # pass 1: which blocks are in view (coarse probe)
    C, D = CV.wedge_points(cams, rg, .25, full, far, inpaddy, zfn)
    if not len(C): return None
    pr = probe(C, season, P)
    keep = (pr['s'] >= 0)
    blocks = {}
    for kk, ox, oy, th in zip(pr['key'][keep], pr['ox'][keep], pr['oy'][keep], pr['th'][keep]):
        blocks.setdefault(int(kk), (float(ox), float(oy), float(th)))
    pts = []
    xs_c = C[:, 0]; ys_c = C[:, 1]
    for kk, (ox, oy, th) in blocks.items():
        sel = pr['key'] == kk; bx, by = C[sel, 0], C[sel, 1]
        ca, sa = math.cos(th), math.sin(th)
        U = (bx - ox) * ca + (by - oy) * sa; Vv = (by - oy) * ca - (bx - ox) * sa
        u0, u1 = U.min() - 3, U.max() + 3; v0, v1 = Vv.min() - 3, Vv.max() + 3
        uu = np.arange(math.floor(u0 / .25) * .25 + .125, u1, .25); vv = np.arange(v0, v1, .2)
        UU, VV = np.meshgrid(uu, vv); UU = UU.ravel(); VV = VV.ravel() + rg.normal(0, .025, UU.size)
        X_ = ox + UU * ca - VV * sa; Y_ = oy + UU * sa + VV * ca
        pts.append(np.stack([X_, Y_], -1))
    Q = np.concatenate(pts)
    # only what a camera sees, at full density near, thinning further out
    keep = np.zeros(len(Q), bool); dist = np.full(len(Q), 1e9)
    for key, pos, tgt, lens in cams:
        d = tgt - pos; yaw = math.atan2(d.y, d.x); hf = math.atan(18. * 9 / 16 / lens) + .3
        dx, dy = Q[:, 0] - pos.x, Q[:, 1] - pos.y; r = np.hypot(dx, dy); a = np.abs((np.arctan2(dy, dx) - yaw + math.pi) % (2 * math.pi) - math.pi)
        inw = (a < hf) | (pos.z > 30); keep |= inw & (r < far); dist = np.where(inw, np.minimum(dist, r), dist)
    Q = Q[keep]; dist = dist[keep]
    thin = rg.random(len(Q)) < np.clip((full / np.maximum(dist, 1.)) ** 2, 0, 1)
    Q = Q[thin]; dist = dist[thin]
    Q = Q[inpaddy(Q[:, 0], Q[:, 1])]
    Z = zfn(Q[:, 0], Q[:, 1]); Q3 = np.concatenate([Q, Z[:, None]], 1)
    pr = probe(Q3, season, P)
    st = np.round(pr['s']).astype(int); order = [s for s, _ in SEASONS[season]]
    stg = np.array(order)[np.clip(st, 0, len(order) - 1)]
    ok = ((stg == 0) | (stg == 1) | (stg == 2)) & (pr['db'] > P_['bund'] + .05) & (pr['de'] > P_['path'] + .6)
    Q3 = Q3[ok]; stg = stg[ok]
    sc = np.where(stg == 0, rg.uniform(.35, .55, len(Q3)), np.where(stg == 1, rg.uniform(.8, 1.15, len(Q3)), rg.uniform(1.1, 1.4, len(Q3))))
    R = CV.rice_variants()
    print('rice', name, len(Q3), 'clumps in', len(blocks), 'blocks')
    return CV.place(name, Q3 - [0, 0, .04], R, scl=sc, tilt=rg.uniform(0, .08, len(Q3)), c=c, seed=seed)

def near_bunds(name, cams, season, inpaddy, zfn, c, full=40., far=110., P=None, seed=0, density=7.):
    """grass clumps on the bunds and the path verges, weeds on the paths' edges"""
    import cover as CV
    P_ = dict(P_DEF, **(P or {})); rg = np.random.default_rng(seed)
    C, D = CV.wedge_points(cams, rg, density * 9, full, far, inpaddy, zfn)          # dense candidates, most fall in the plots
    if not len(C): return []
    pr = probe(C, season, P)
    onb = pr['db'] < P_['bund'] * .85
    verge = (pr['de'] > P_['path'] * .55) & (pr['de'] < P_['path'] + .55) & (pr['canal'] < .5)
    bank = (pr['canal'] > .5) & (pr['de'] > P_['path'] * .6) & (pr['de'] < P_['path'] + .7)
    sel = onb | verge | bank
    out = []
    Pb = C[sel]; Db = D[sel]
    if len(Pb):
        k = np.clip((Db - full) / (far - full), 0, 1)
        out.append(CV.place(name + '_g', Pb - [0, 0, .02], CV.grass(), scl=rg.uniform(1.1, 2.0, len(Pb)) * (1 + 1.2 * k), tilt=rg.uniform(0, .15, len(Pb)), c=c, seed=seed))
    Pw = C[(verge | bank) & (rg.random(len(C)) < .12)]
    if len(Pw):
        W_ = CV.weeds(); gi = [i for i, o in enumerate(W_.objects) if 'Grass' in o.name]
        out.append(CV.place(name + '_w', Pw - [0, 0, .03], W_, idx=rg.choice(gi, len(Pw)), scl=rg.uniform(.7, 1.3, len(Pw)), c=c, seed=seed + 1))
    print('bund cover', name, len(Pb), len(Pw))
    return out

def border_trees(name, region, season, inpaddy, zfn, c, models, P=None, seed=0, spacing=11., thresh=.56):
    """trees along the block borders where the tree-line noise is high: candidate points every ~3 m on the borders in region (x0, x1, y0, y1)"""
    import cover as CV
    P_ = dict(P_DEF, **(P or {})); rg = np.random.default_rng(seed)
    x0, x1, y0, y1 = region; n = int((x1 - x0) * (y1 - y0) / 9.)
    X_ = rg.uniform(x0, x1, n); Y_ = rg.uniform(y0, y1, n); m = inpaddy(X_, Y_); X_, Y_ = X_[m], Y_[m]
    pr = probe(np.stack([X_, Y_, np.zeros_like(X_)], -1), season, P)
    on = (pr['de'] > P_['path'] + .4) & (pr['de'] < P_['path'] + 2.6) & (pr['trees'] > thresh)
    X_, Y_ = X_[on], Y_[on]
    # thin to about one tree per `spacing` metres of border
    keyg = (np.floor(X_ / spacing).astype(np.int64) * 100003 + np.floor(Y_ / spacing).astype(np.int64)); _, first = np.unique(keyg, return_index=True)
    X_, Y_ = X_[first], Y_[first]
    Z = zfn(X_, Y_) - .3
    print('border trees', name, len(X_))
    return [LB.inst(models[int(rg.integers(0, len(models)))], (float(x), float(y), float(z)), (0, 0, float(rg.uniform(0, 6.3))), float(rg.uniform(.7, 1.25)), into=c)
            for x, y, z in zip(X_, Y_, Z)]
