# High above the clouds: a photographed sky turned so that its sun stands where you want it, a warm haze at the horizon, a cloud deck seen from above.
# The aircraft stays at the origin and flies towards +X; the deck below scrolls past.
#   import sky; W = sky.world(sc); SUN = W['sun']; DECK, M = sky.deck(z=-1400.); sky.key_deck(film, f, M, speed * t)
import bpy, math, os
import numpy as np
from mathutils import Vector
HDRI_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'assets')).replace('\\', '/') + '/hdri'
HZ = .12                                                            # horizon haze: the sky colour at this height (z of the unit direction)

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)

def hdri_sun(img):
    """direction of the brightest spot of an equirect image (Blender's world mapping), and its elevation in degrees"""
    w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    lum = px[..., 0] * .2126 + px[..., 1] * .7152 + px[..., 2] * .0722
    lum = lum.copy(); lum[: h // 2 - 2] = 0                       # upper half only (rows from the bottom in Blender)
    j, i = np.unravel_index(np.argmax(lum), lum.shape)
    u = (i + .5) / w; v = (j + .5) / h
    az = (u - .5) * 2 * math.pi; el = (v - .5) * math.pi
    d = Vector((-math.cos(el) * math.cos(az), -math.cos(el) * math.sin(az), math.sin(el)))   # inverse of u = atan2(y, -x)/2pi + .5
    return d, math.degrees(el)

def horizon_cols(img, sun_az_img):
    """average colour of the image's horizon band (2-10 deg up), overall and within 25 deg of the sun's azimuth (image space)"""
    w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)[..., :3]
    j0 = int((.5 + math.radians(2) / math.pi) * h); j1 = int((.5 + math.radians(10) / math.pi) * h)
    band = px[j0:j1].mean(0)                                            # (w, 3)
    base = band.mean(0)
    az = (np.arange(w) + .5) / w * 2 * math.pi - math.pi
    d = np.abs((az - sun_az_img + math.pi) % (2 * math.pi) - math.pi)
    sunc = band[d < math.radians(25)].mean(0) if (d < math.radians(25)).any() else base
    return tuple(float(x) for x in base), tuple(float(x) for x in sunc)

def haze_nodes(N, L, dir_out, sun_dir, base, sunc, tint=(1, 1, 1), power=5.):
    """colour node for the horizon haze in direction dir_out (a vector socket): base + (sunc-base) * max(0, cos to the sun)^power"""
    sp = N.new('ShaderNodeSeparateXYZ'); L.new(dir_out, sp.inputs[0])
    c = N.new('ShaderNodeCombineXYZ'); L.new(sp.outputs['X'], c.inputs[0]); L.new(sp.outputs['Y'], c.inputs[1])
    nm = N.new('ShaderNodeVectorMath'); nm.operation = 'NORMALIZE'; L.new(c.outputs[0], nm.inputs[0])
    sh = Vector((sun_dir.x, sun_dir.y, 0)).normalized()
    dt = N.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; L.new(nm.outputs[0], dt.inputs[0]); dt.inputs[1].default_value = tuple(sh)
    mx = N.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'; L.new(dt.outputs['Value'], mx.inputs[0]); mx.inputs[1].default_value = 0.
    pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; L.new(mx.outputs[0], pw.inputs[0]); pw.inputs[1].default_value = power
    cm = N.new('ShaderNodeMix'); cm.data_type = 'RGBA'; L.new(pw.outputs[0], cm.inputs[0])
    cm.inputs[6].default_value = (*[b * t for b, t in zip(base, tint)], 1); cm.inputs[7].default_value = (*[b * t for b, t in zip(sunc, tint)], 1)
    return cm.outputs[2]

def world(sc, hdri='industrial_sunset_puresky_2k.hdr', sun_az=150., strength=1., sun_energy=4.5, sun_col='#ffc48a', tint='#ffffff', sun_el=None):
    """HDRI sky turned so its sun sits at azimuth sun_az (degrees, from +X toward +Y), and a sun lamp exactly there"""
    wd = bpy.data.worlds.new('evening'); sc.world = wd; nt = wd.node_tree; N = nt.nodes; L = nt.links
    bg = N['Background']; img = bpy.data.images.load(os.path.join(HDRI_DIR, hdri), check_existing=True)
    d, el = hdri_sun(img)
    az0 = math.degrees(math.atan2(d.y, d.x)); rot = math.radians(sun_az - az0)
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, rot)
    L.new(tc.outputs['Generated'], mp.inputs['Vector'])
    env = N.new('ShaderNodeTexEnvironment'); env.image = img; L.new(mp.outputs['Vector'], env.inputs['Vector'])
    # near the horizon the sky melts into one haze colour: the sky's own colour HZ above the horizon in that direction
    # (the cloud deck's far haze uses the same colour, so there is no seam where they meet)
    sp_ = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sp_.inputs[0])
    az_img = math.atan2(d.y, d.x)
    base, sunc = horizon_cols(img, az_img)
    a_, e_ = math.radians(sun_az), math.radians(el if sun_el is None else sun_el)
    sdir = Vector((math.cos(e_) * math.cos(a_), math.sin(e_) * 0 + math.cos(e_) * math.sin(a_), math.sin(e_)))
    hzc = haze_nodes(N, L, tc.outputs['Generated'], sdir, base, sunc)
    fz = N.new('ShaderNodeMapRange'); fz.interpolation_type = 'SMOOTHSTEP'; fz.inputs[1].default_value = HZ; fz.inputs[2].default_value = -.01
    L.new(sp_.outputs['Z'], fz.inputs[0])
    hm = N.new('ShaderNodeMix'); hm.data_type = 'RGBA'; L.new(fz.outputs[0], hm.inputs[0]); L.new(env.outputs['Color'], hm.inputs[6]); L.new(hzc, hm.inputs[7])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1.
    L.new(hm.outputs[2], mx.inputs[6]); mx.inputs[7].default_value = (*lin(tint), 1)
    L.new(mx.outputs[2], bg.inputs['Color']); bg.inputs['Strength'].default_value = strength
    el = el if sun_el is None else sun_el
    a, e = math.radians(sun_az), math.radians(el)
    sd = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    ld = bpy.data.lights.new('sun', 'SUN'); ld.energy = sun_energy; ld.color = lin(sun_col); ld.angle = math.radians(.8)
    so = bpy.data.objects.new('sun', ld); sc.collection.objects.link(so)
    so.rotation_mode = 'QUATERNION'; so.rotation_quaternion = (-sd).to_track_quat('-Z', 'Y')
    print('HDRI sun elevation %.1f deg, turned %.0f deg' % (el, math.degrees(rot)))
    return dict(world=wd, sun=so, sun_dir=sd, bg=bg, el=el, tint=tint, strength=strength, base=base, sunc=sunc)

def deck(z=-1400., top='#fbf3ea', shadow='#6f7891', scale=1., name='deck', world=None, patch=34000., res=420, lumps=170.):
    """the overcast seen from above: a displaced grid patch around the jet (real lumps that catch the low sun and cast shadows)
    plus a flat far plane; both fade into the sky's own horizon colour (sampled from the HDRI in the view direction)"""
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=res, y_segments=res, size=patch / 2); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = (0, 0, z)
    for p_ in me.polygons: p_.use_smooth = True
    bpy.ops.mesh.primitive_plane_add(size=1200000., location=(0, 0, z - lumps * .6)); far = bpy.context.object; far.name = name + '_far'
    m = bpy.data.materials.new(name); nt = m.node_tree; N = nt.nodes; L = nt.links; N.clear()
    try: m.displacement_method = 'BOTH'
    except Exception as e: print('disp', e)
    tc = N.new('ShaderNodeTexCoord'); off = N.new('ShaderNodeValue'); off.name = 'off'
    gw = N.new('ShaderNodeNewGeometry')
    sp = N.new('ShaderNodeSeparateXYZ'); L.new(gw.outputs['Position'], sp.inputs[0])
    cv = N.new('ShaderNodeCombineXYZ'); ox = N.new('ShaderNodeMath'); ox.operation = 'ADD'; L.new(sp.outputs['X'], ox.inputs[0]); L.new(off.outputs[0], ox.inputs[1])
    L.new(ox.outputs[0], cv.inputs[0]); L.new(sp.outputs['Y'], cv.inputs[1]); cv.inputs[2].default_value = 0.
    # domain warp: a big slow noise pushes the sample point around, so the lumps vary in size and line up in rolls, not an egg crate
    wn_ = N.new('ShaderNodeTexNoise'); wn_.noise_dimensions = '2D'; wn_.inputs['Scale'].default_value = .00045 * scale; wn_.inputs['Detail'].default_value = 2.
    L.new(cv.outputs[0], wn_.inputs['Vector'])
    wc = N.new('ShaderNodeVectorMath'); wc.operation = 'SUBTRACT'; L.new(wn_.outputs['Color'], wc.inputs[0]); wc.inputs[1].default_value = (.5, .5, .5)
    ws = N.new('ShaderNodeVectorMath'); ws.operation = 'SCALE'; ws.inputs['Scale'].default_value = 900.; L.new(wc.outputs[0], ws.inputs[0])
    wa = N.new('ShaderNodeVectorMath'); wa.operation = 'ADD'; L.new(cv.outputs[0], wa.inputs[0]); L.new(ws.outputs[0], wa.inputs[1])
    stretch = N.new('ShaderNodeMapping'); stretch.inputs['Scale'].default_value = (.75, 1.25, 1.); L.new(wa.outputs[0], stretch.inputs['Vector'])
    P = stretch.outputs[0]
    def noise(sc_, det, rough=.55):
        n = N.new('ShaderNodeTexNoise'); n.noise_dimensions = '2D'; n.inputs['Scale'].default_value = sc_; n.inputs['Detail'].default_value = det; n.inputs['Roughness'].default_value = rough
        L.new(P, n.inputs['Vector']); return n.outputs['Fac']
    def mul(a, k):
        n = N.new('ShaderNodeMath'); n.operation = 'MULTIPLY'; L.new(a, n.inputs[0]); n.inputs[1].default_value = k; return n.outputs[0]
    def add(a, b):
        n = N.new('ShaderNodeMath'); n.operation = 'ADD'; L.new(a, n.inputs[0]); L.new(b, n.inputs[1]); return n.outputs[0]
    big = noise(.00022 * scale, 2.); mid = noise(.0011 * scale, 4., .55); fine = noise(.006 * scale, 6., .6)
    vo = N.new('ShaderNodeTexVoronoi'); vo.voronoi_dimensions = '2D'; vo.feature = 'SMOOTH_F1'; vo.inputs['Scale'].default_value = .0024 * scale; vo.inputs['Smoothness'].default_value = 1.
    L.new(P, vo.inputs['Vector'])
    vi = N.new('ShaderNodeMath'); vi.operation = 'SUBTRACT'; vi.inputs[0].default_value = 1.; L.new(vo.outputs['Distance'], vi.inputs[1])
    pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 1.6; L.new(vi.outputs[0], pw.inputs[0])
    vo2 = N.new('ShaderNodeTexVoronoi'); vo2.voronoi_dimensions = '2D'; vo2.feature = 'SMOOTH_F1'; vo2.inputs['Scale'].default_value = .0009 * scale; vo2.inputs['Smoothness'].default_value = 1.
    L.new(P, vo2.inputs['Vector'])
    vi2 = N.new('ShaderNodeMath'); vi2.operation = 'SUBTRACT'; vi2.inputs[0].default_value = 1.; L.new(vo2.outputs['Distance'], vi2.inputs[1])
    # where the big noise is low the deck thins out: darker, flatter valleys between the cloud fields
    gate = N.new('ShaderNodeMapRange'); gate.inputs[1].default_value = .32; gate.inputs[2].default_value = .62; L.new(big, gate.inputs[0])
    lumpy = add(mul(pw.outputs[0], .7), mul(vi2.outputs[0], .9))
    gl_ = N.new('ShaderNodeMath'); gl_.operation = 'MULTIPLY'; L.new(lumpy, gl_.inputs[0]); L.new(gate.outputs[0], gl_.inputs[1])
    hgt = add(add(mul(big, 1.0), gl_.outputs[0]), add(mul(mid, .5), mul(fine, .2)))
    hn = N.new('ShaderNodeMapRange'); hn.inputs[1].default_value = .7; hn.inputs[2].default_value = 2.3; L.new(hgt, hn.inputs[0])
    dsp = N.new('ShaderNodeDisplacement'); dsp.inputs['Scale'].default_value = lumps; dsp.inputs['Midlevel'].default_value = .5; L.new(hn.outputs[0], dsp.inputs['Height'])
    cr = N.new('ShaderNodeMix'); cr.data_type = 'RGBA'; L.new(hn.outputs[0], cr.inputs[0]); cr.inputs[6].default_value = (*lin(shadow), 1); cr.inputs[7].default_value = (*lin(top), 1)
    df = N.new('ShaderNodeBsdfDiffuse'); df.inputs['Roughness'].default_value = 1.; L.new(cr.outputs[2], df.inputs['Color'])
    tl = N.new('ShaderNodeBsdfTranslucent'); tl.inputs['Color'].default_value = (*lin('#ffcfa0'), 1)
    ms = N.new('ShaderNodeMixShader'); ms.inputs[0].default_value = .22; L.new(df.outputs[0], ms.inputs[1]); L.new(tl.outputs[0], ms.inputs[2])
    # haze = the HDRI's own colour just above the horizon in this view direction
    hz_col = None
    if world is not None:
        inc = N.new('ShaderNodeVectorMath'); inc.operation = 'SCALE'; inc.inputs['Scale'].default_value = -1.; L.new(gw.outputs['Incoming'], inc.inputs[0])
        hz_col = haze_nodes(N, L, inc.outputs[0], world['sun_dir'], world['base'], world['sunc'], tint=lin(world.get('tint', '#ffffff')))
    cd = N.new('ShaderNodeCameraData'); hz = N.new('ShaderNodeMapRange'); hz.inputs[1].default_value = 2500.; hz.inputs[2].default_value = 15000.
    hz.interpolation_type = 'SMOOTHSTEP'; L.new(cd.outputs['View Distance'], hz.inputs[0])
    hp = N.new('ShaderNodeMath'); hp.operation = 'POWER'; hp.inputs[1].default_value = .55; L.new(hz.outputs[0], hp.inputs[0])
    em = N.new('ShaderNodeEmission'); em.name = 'haze'; em.inputs[1].default_value = world['strength'] if world else 1.
    if hz_col is not None: L.new(hz_col, em.inputs[0])
    else: em.inputs[0].default_value = (*lin('#c9a184'), 1)
    mh = N.new('ShaderNodeMixShader'); L.new(hp.outputs[0], mh.inputs[0]); L.new(ms.outputs[0], mh.inputs[1]); L.new(em.outputs[0], mh.inputs[2])
    out = N.new('ShaderNodeOutputMaterial'); L.new(mh.outputs[0], out.inputs['Surface']); L.new(dsp.outputs[0], out.inputs['Displacement'])
    o.data.materials.append(m); far.data.materials.append(m)
    o.visible_shadow = True; far.visible_shadow = False
    return o, m

def key_deck(film, f, m, x):
    """scroll the deck texture by x metres (the jet flies +X, so the clouds move -X under it)"""
    film.B.key(m.node_tree, 'nodes["off"].outputs[0].default_value', None, f, x)
