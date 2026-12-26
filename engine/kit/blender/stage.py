# Places for Blender videos: sky + sun + render settings, grounds (snow, sand, grass, dirt, concrete...),
# a cut-open block of earth (the cross-section look) with holes dug by booleans, water.
#
#   import stage as SG
#   SG.world(sc, 'day'); SG.sun(sc); SG.eevee(sc, samples=32)   # fast renderer; SG.cycles(sc, samples=48) = the slow, exact one for a few hard shots (smoke, water, glass)
#   g = SG.ground('snow', size=200)
#   blk = SG.cutaway('soil', (-4, 4, -1, 6, -5, 0))          # x0 x1 y0 y1 z0 z1; the -Y face is the clean cut, facing the camera
#   SG.dig(blk, cutter_obj)                                    # a hole shaped like cutter_obj (animate its scale to dig)
import bpy, bmesh, math, os
from mathutils import Vector

ASSETS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'assets')).replace('\\', '/')   # <repo>/assets
SKIES = {'day': 'kloofendal_48d_partly_cloudy_puresky_2k.hdr', 'dusk': 'qwantani_dusk_2_puresky_2k.hdr', 'golden': 'industrial_sunset_puresky_2k.hdr'}

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]

def coll(name):
    c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); return c

def world(sc, sky='day', strength=1., rot=-120, tint=None, clamp=3.):
    """HDRI sky. sky: day | dusk | golden | a .hdr file name in assets/hdri | '#rrggbb' for a plain studio colour."""
    wo = bpy.data.worlds.new('sky'); sc.world = wo
    try: wo.use_nodes = True
    except Exception: pass
    N = wo.node_tree.nodes; L = wo.node_tree.links; bg = N.get('Background')
    if sky.startswith('#'):
        bg.inputs['Color'].default_value = (*lin(sky), 1); bg.inputs['Strength'].default_value = strength; return wo
    env = N.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(os.path.join(ASSETS, 'hdri', SKIES.get(sky, sky)))
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value[2] = math.radians(rot)
    L.new(tc.outputs['Generated'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], env.inputs['Vector'])
    mn = N.new('ShaderNodeVectorMath'); mn.operation = 'MINIMUM'; mn.inputs[1].default_value = (clamp,) * 3; L.new(env.outputs['Color'], mn.inputs[0])
    out = mn.outputs['Vector']
    if tint:
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.
        L.new(out, mx.inputs['A']); mx.inputs['B'].default_value = (*lin(tint), 1); out = mx.outputs['Result']
    L.new(out, bg.inputs['Color']); bg.inputs['Strength'].default_value = strength
    return wo

def sun(sc, d=(-.45, -.6, .66), energy=3.5, color=(1, .97, .92), angle=1.5):
    s = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sc.collection.objects.link(s)
    s.data.energy = energy; s.data.angle = math.radians(angle); s.data.color = color
    D = Vector(d).normalized(); s.rotation_mode = 'QUATERNION'; s.rotation_quaternion = (-D).to_track_quat('-Z', 'Y')
    return s

def _set(o, k, v):
    try: setattr(o, k, v)
    except Exception as e: print('skip', k, e)

def eevee(sc, samples=32, res=1., fps=30, bloom=.4, size=(1080, 1920), mblur=True):
    """The fast renderer, on the graphics card. Call it in render_setup.
    With the environment variable STUDIO_ENGINE=cpu the same scene is drawn by Cycles on the processor instead: slow, for a test picture while the graphics card is busy."""
    if os.environ.get('STUDIO_ENGINE') == 'cpu': return cycles(sc, samples, res, fps, bloom, size, mblur, device='CPU')
    r = sc.render; r.engine = 'BLENDER_EEVEE'
    ee = sc.eevee
    for k, v in dict(taa_render_samples=samples, use_raytracing=True, ray_tracing_method='SCREEN', use_shadows=True, shadow_ray_count=2, shadow_step_count=6,
                     use_fast_gi=True, fast_gi_method='GLOBAL_ILLUMINATION', motion_blur_steps=1, volumetric_tile_size='8').items(): _set(ee, k, v)
    try: ee.ray_tracing_options.resolution_scale = '1'; ee.ray_tracing_options.use_denoise = True
    except Exception as e: print('skip rt opts', e)
    _set(ee, 'shadow_pool_size', '1024')
    _output(sc, res, fps, bloom, size, mblur)

def cycles(sc, samples=48, res=1., fps=30, bloom=.4, size=(1080, 1920), mblur=True, device='GPU', threads=None):
    """The exact renderer: real light inside smoke, fire, water and glass, 3 to 20 times slower than eevee(). Use it for a set with few seconds in it.
    device 'GPU' takes the best card it finds and falls back to the processor. threads: how many processor threads (default: Blender's -t, or all)."""
    r = sc.render; r.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
    if device == 'GPU':
        pr = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try: pr.compute_device_type = kind; pr.get_devices_for_type(kind)
            except Exception: continue
            on = [d for d in pr.devices if d.type == kind]
            if on: [setattr(d, 'use', d.type == kind) for d in pr.devices]; cy.device = 'GPU'; print('cycles on', kind, on[0].name); break
    for k, v in dict(samples=samples, use_adaptive_sampling=True, adaptive_threshold=.03, use_denoising=True, denoiser='OPENIMAGEDENOISE', sample_clamp_indirect=6., max_bounces=8, diffuse_bounces=3, glossy_bounces=3,
                     transmission_bounces=6, transparent_max_bounces=24, volume_bounces=2, volume_biased=True, volume_step_rate=1., volume_max_steps=256, caustics_reflective=False, caustics_refractive=False).items(): _set(cy, k, v)
    r.use_persistent_data = False                                     # keeping the scene between frames is faster, but things that change shape (water) went missing in some frames
    if threads: r.threads_mode = 'FIXED'; r.threads = threads
    _output(sc, res, fps, bloom, size, mblur)

def _output(sc, res, fps, bloom, size, mblur):
    """picture size, motion blur, colours and glow: the same for both renderers"""
    r = sc.render; r.resolution_x, r.resolution_y = size; r.resolution_percentage = int(res * 100); r.fps = fps
    r.use_motion_blur = mblur; r.motion_blur_shutter = .5
    r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 93
    vs = sc.view_settings; vs.view_transform = 'AgX'
    for lk in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try: vs.look = lk; break
        except Exception: pass
    if bloom:
        ng = bpy.data.node_groups.new('comp', 'CompositorNodeTree'); ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl = ng.nodes.new('CompositorNodeRLayers'); gl = ng.nodes.new('CompositorNodeGlare'); go = ng.nodes.new('NodeGroupOutput')
        gl.inputs['Type'].default_value = 'Bloom'; gl.inputs['Quality'].default_value = 'High'
        gl.inputs['Threshold'].default_value = 1.2; gl.inputs['Strength'].default_value = bloom; gl.inputs['Size'].default_value = .7
        ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], go.inputs[0])
        sc.compositing_node_group = ng; _set(sc.render, 'use_compositing', True)

# ---------------- materials ----------------
def principled(name, color, rough=.5, metal=0., coat=0., emit=None, estr=0., alpha=1.):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(color), 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if coat: b.inputs['Coat Weight'].default_value = coat
    if emit: b.inputs['Emission Color'].default_value = (*lin(emit), 1); b.inputs['Emission Strength'].default_value = estr
    if alpha < 1: b.inputs['Alpha'].default_value = alpha
    return m

def textured(name, tex_set, scale=1., tint=None):
    """ambientCG set from assets/textures/<set> (color/rough/normal), mapped in world space (no stretching)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale,) * 3
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    def img(fn, non_color=False):
        n = N.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(os.path.join(ASSETS, 'textures', tex_set, fn), check_existing=True)
        n.projection = 'BOX'; n.projection_blend = .25
        if non_color: n.image.colorspace_settings.name = 'Non-Color'
        L.new(mp.outputs['Vector'], n.inputs['Vector']); return n
    c = img('color.jpg'); col = c.outputs['Color']
    if tint:
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.
        L.new(col, mx.inputs['A']); mx.inputs['B'].default_value = (*lin(tint), 1); col = mx.outputs['Result']
    L.new(col, b.inputs['Base Color'])
    L.new(img('rough.jpg', True).outputs['Color'], b.inputs['Roughness'])
    nm = N.new('ShaderNodeNormalMap'); L.new(img('normal.jpg', True).outputs['Color'], nm.inputs['Color']); L.new(nm.outputs['Normal'], b.inputs['Normal'])
    return m

def procedural(name, kind):
    """snow | sand | ice | mud: made in nodes (noise colour + bump)."""
    P = dict(snow=('#f4f7fb', '#cfdcea', .55, 14., .25), sand=('#e2c79a', '#c9a56f', .9, 6., .5), ice=('#cfe6f5', '#9cc6e2', .08, 3., .1),
             mud=('#5a4532', '#3e2f22', .6, 5., .5))[kind]
    m = principled(name, P[0], rough=P[2]); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = P[3]; nz.inputs['Detail'].default_value = 6.
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['A'].default_value = (*lin(P[0]), 1); mx.inputs['B'].default_value = (*lin(P[1]), 1)
    L.new(nz.outputs['Fac'], mx.inputs['Factor']); L.new(mx.outputs['Result'], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = P[4]; bp.inputs['Distance'].default_value = .05
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = P[3] * 9; L.new(tc.outputs['Object'], n2.inputs['Vector'])
    L.new(n2.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    if kind == 'snow':
        b.inputs['Subsurface Weight'].default_value = .25; b.inputs['Subsurface Radius'].default_value = (.4, .6, 1.)
        b.inputs['Specular IOR Level'].default_value = .6
    if kind == 'ice': b.inputs['Transmission Weight'].default_value = .4
    return m

GROUND_TEX = dict(grass=('grass', .5), dirt=('dirt', .5), concrete=('concrete', .35), asphalt=('asphalt', .4), gravel=('gravel', .6), rock=('rock', .4), tiles=('tiles', .8))

def ground_mat(kind):
    if kind in GROUND_TEX: t, k = GROUND_TEX[kind]; return textured('g_' + kind, t, scale=k)
    return procedural('g_' + kind, kind)

def ground(kind='concrete', size=300., z=0., c=None, subdiv=0):
    me = bpy.data.meshes.new('ground'); bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=max(1, subdiv), y_segments=max(1, subdiv), size=size / 2); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('ground_' + kind, me); (c or bpy.context.scene.collection).objects.link(ob); ob.location.z = z
    me.materials.append(ground_mat(kind)); return ob

# ---------------- the cut-open block ----------------
LAYERS = {
    'soil': [(0., '#6b4a2b'), (-.35, '#8a6a45'), (-1.6, '#a07b4f'), (-3.2, '#7d6a5a'), (-99, '#5f5a55')],      # topsoil, earth, clay, rock
    'sand': [(0., '#e0c08c'), (-1.2, '#cfa86e'), (-3., '#b48d5a'), (-99, '#8c7457')],
    'snow': [(0., '#f4f8fc'), (-.5, '#dfe9f4'), (-1.7, '#c3d6ea'), (-3.4, '#9dbbdb'), (-99, '#7fa3cc')],                          # fresh snow, packed, firn, blue ice
    'rock': [(0., '#7b746c'), (-99, '#5c5751')],
}
def strata_mat(name, kind, top=None, wobble=.12):
    """Colour by height (layers), with a wavy boundary, rough and slightly bumpy; `top` = the surface material colour band."""
    m = principled(name, LAYERS[kind][0][1], rough=.92); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sep.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.6; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    wob = N.new('ShaderNodeMath'); wob.operation = 'MULTIPLY_ADD'; L.new(nz.outputs['Fac'], wob.inputs[0]); wob.inputs[1].default_value = wobble; wob.inputs[2].default_value = -wobble / 2
    zz = N.new('ShaderNodeMath'); zz.operation = 'ADD'; L.new(sep.outputs['Z'], zz.inputs[0]); L.new(wob.outputs[0], zz.inputs[1])
    ramp = N.new('ShaderNodeValToRGB'); cr = ramp.color_ramp; cr.interpolation = 'CONSTANT'
    lay = LAYERS[kind]; zmin = -12.
    # layer i runs from lay[i][0] down to lay[i+1][0]; a constant ramp element holds a colour from its position upward
    pos = sorted(((max(lay[i + 1][0] if i + 1 < len(lay) else zmin, zmin) - zmin) / -zmin, lay[i][1]) for i in range(len(lay)))
    while len(cr.elements) < len(pos): cr.elements.new(.5)
    for e, (p_, c_) in zip(cr.elements, pos): e.position = p_; e.color = (*lin(c_), 1)
    mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = zmin; mr.inputs['From Max'].default_value = 0.; mr.clamp = True
    L.new(zz.outputs[0], mr.inputs['Value']); L.new(mr.outputs['Result'], ramp.inputs['Fac'])
    gr = N.new('ShaderNodeTexNoise'); gr.inputs['Scale'].default_value = 40.; gr.inputs['Detail'].default_value = 4.; L.new(tc.outputs['Object'], gr.inputs['Vector'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'OVERLAY'; mx.inputs['Factor'].default_value = .35
    L.new(ramp.outputs['Color'], mx.inputs['A']); L.new(gr.outputs['Fac'], mx.inputs['B']); L.new(mx.outputs['Result'], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .35; L.new(gr.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def cutaway(kind, box, c=None, top_kind=None, name='block'):
    """A block of ground cut open on its -Y face. box = (x0, x1, y0, y1, z0, z1), z1 = ground level.
    Its top uses the ground material of `top_kind` (default: same as kind when it is snow/sand, else grass-less soil)."""
    x0, x1, y0, y1, z0, z1 = box
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.)
    for v in bm.verts: v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); (c or bpy.context.scene.collection).objects.link(ob)
    me.materials.append(strata_mat(name + '_cut', kind))
    tk = top_kind or {'snow': 'snow', 'sand': 'sand'}.get(kind, 'dirt')
    me.materials.append(ground_mat(tk))
    for p in me.polygons: p.material_index = 1 if p.normal.z > .9 else 0
    return ob

def dig(block, cutter, solver='EXACT'):
    """Cut a hole shaped like `cutter` (hidden in renders) into the block. Animate cutter scale/location to dig."""
    md = block.modifiers.new('dig_' + cutter.name, 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.object = cutter
    try: md.solver = solver
    except Exception: pass
    cutter.hide_render = True; cutter.display_type = 'WIRE'
    return md

def water(size=400., z=0., color='#2d5873', c=None):
    m = principled('water', color, rough=.06, coat=.6); nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = .6; nz.inputs['Detail'].default_value = 8.
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .25; L.new(nz.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], b.inputs['Normal'])
    ob = ground('concrete', size, z, c); ob.name = 'water'; ob.data.materials.clear(); ob.data.materials.append(m)
    return ob

def night_sky(sc, stars=.05, glow=(0.006, 0.010, 0.026), hdri='rogland_clear_night_8k.hdr', rot_z=0., mask=(.10, .24), strength=None):
    """Moonless sky: real stars (photo HDRI, scaled to night levels) high above the horizon only, so the photo's own
    horizon/land never shows; a faint navy glow along the horizon; black below."""
    wo = bpy.data.worlds.new('night'); sc.world = wo
    N = wo.node_tree.nodes; L = wo.node_tree.links; bg = N.get('Background')
    env = N.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(ASSETS + '/hdri/' + hdri, check_existing=True)
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
    mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, rot_z); L.new(tc.outputs['Generated'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], env.inputs['Vector'])
    up = N.new('ShaderNodeMapRange'); up.inputs['From Min'].default_value = mask[0]; up.inputs['From Max'].default_value = mask[1]; L.new(sep.outputs['Z'], up.inputs['Value'])
    sk = N.new('ShaderNodeMath'); sk.operation = 'MULTIPLY'; sk.inputs[1].default_value = stars; L.new(up.outputs['Result'], sk.inputs[0])
    hz = N.new('ShaderNodeMapRange'); hz.inputs['From Min'].default_value = .35; hz.inputs['From Max'].default_value = -.05; L.new(sep.outputs['Z'], hz.inputs['Value'])
    st = N.new('ShaderNodeMix'); st.data_type = 'RGBA'; st.blend_type = 'MULTIPLY'; st.inputs['Factor'].default_value = 1.
    L.new(env.outputs['Color'], st.inputs['A'])
    cmb = N.new('ShaderNodeCombineColor'); L.new(sk.outputs[0], cmb.inputs[0]); L.new(sk.outputs[0], cmb.inputs[1]); L.new(sk.outputs[0], cmb.inputs[2]); L.new(cmb.outputs[0], st.inputs['B'])
    g = N.new('ShaderNodeMix'); g.data_type = 'RGBA'; g.blend_type = 'ADD'; L.new(hz.outputs['Result'], g.inputs['Factor'])
    L.new(st.outputs['Result'], g.inputs['A']); g.inputs['B'].default_value = (*glow, 1)
    L.new(g.outputs['Result'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1. if strength is None else strength
    return wo
