# Looks and effects for Blender videos. Each one adds a Value node to the material that the video keys per frame
# with film.nval(material, '<node name>', f, value), so effects fade in and out on the voice.
#
#   mats = FX.xray([plane_objs], color='#6fd6ff')       # key 'xray' 0..1 on each material in mats
#   m = FX.outline(obj, '#ff3b2f', width=.06)           # glowing outline (inverted hull); key 'glow' 0..1 on m
#   FX.frost(mat)                                        # key 'frost' 0..1: ice crystals grow over the surface
#   a = FX.arrow('cold', '#5ec8ff', length=1.2, c=coll) # a 3D arrow along +Z (scale it to grow; emission so it reads)
#   m = FX.toon('#ffd23a')                               # clean bright prop material
import bpy, bmesh, math
from mathutils import Vector, Matrix

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]

def _value(nt, name, v=0.):
    n = nt.nodes.get(name)
    if n is None: n = nt.nodes.new('ShaderNodeValue'); n.name = n.label = name
    n.outputs[0].default_value = v; return n

def _out(nt):
    o = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    return o, (o.inputs['Surface'].links[0].from_socket if o.inputs['Surface'].links else None)

def xray(objs, color='#6fd6ff', edge=3.5, fill=.06):
    """See-through look: bright fresnel edges over a faint fill. Returns the materials touched (key 'xray' on each)."""
    mats = []
    for ob in objs:
        if ob.type != 'MESH': continue
        for m in ob.data.materials:
            if m is None or m in mats or m.get('_xray'): continue
            m['_xray'] = 1; mats.append(m); nt = m.node_tree; N = nt.nodes; L = nt.links
            o, src = _out(nt)
            if src is None: continue
            k = _value(nt, 'xray', 0.)
            lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = .25
            pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; L.new(lw.outputs['Facing'], pw.inputs[0]); pw.inputs[1].default_value = 1.6
            em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*lin(color), 1)
            st = N.new('ShaderNodeMath'); st.operation = 'MULTIPLY_ADD'; L.new(pw.outputs[0], st.inputs[0]); st.inputs[1].default_value = edge; st.inputs[2].default_value = fill
            L.new(st.outputs[0], em.inputs['Strength'])
            tr = N.new('ShaderNodeBsdfTransparent'); ad = N.new('ShaderNodeAddShader'); L.new(tr.outputs[0], ad.inputs[0]); L.new(em.outputs[0], ad.inputs[1])
            mx = N.new('ShaderNodeMixShader'); L.new(k.outputs[0], mx.inputs['Fac']); L.new(src, mx.inputs[1]); L.new(ad.outputs[0], mx.inputs[2])
            L.new(mx.outputs[0], o.inputs['Surface'])
            try: m.surface_render_method = 'BLENDED'
            except Exception: pass
            try: m.use_transparency_overlap = True
            except Exception: pass
    return mats

def outline(ob, color='#ff3b2f', width=.05, strength=6.):
    """A glowing outline around an object (inverted hull). Key 'glow' 0..1 on the returned material."""
    m = bpy.data.materials.new('glow_' + ob.name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    for n in list(N):
        if n.type != 'OUTPUT_MATERIAL': N.remove(n)
    o = N['Material Output']; k = _value(nt, 'glow', 0.)
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*lin(color), 1)
    ms = N.new('ShaderNodeMath'); ms.operation = 'MULTIPLY'; L.new(k.outputs[0], ms.inputs[0]); ms.inputs[1].default_value = strength; L.new(ms.outputs[0], em.inputs['Strength'])
    tr = N.new('ShaderNodeBsdfTransparent'); mx = N.new('ShaderNodeMixShader'); L.new(k.outputs[0], mx.inputs['Fac'])
    L.new(tr.outputs[0], mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], o.inputs['Surface'])
    m.use_backface_culling = True
    try: m.surface_render_method = 'BLENDED'
    except Exception: pass
    ob.data.materials.append(m); idx = len(ob.data.materials) - 1
    sd = ob.modifiers.new('outline', 'SOLIDIFY'); sd.thickness = -width; sd.use_flip_normals = True; sd.offset = 1.
    sd.material_offset = idx; sd.use_rim = False
    return m

def frost(m, color='#eaf6ff', coord='Object', scale=1.):
    """Ice crystals that grow over the surface as 'frost' goes 0 -> 1 (white, rough, sparkly)."""
    nt = m.node_tree; N = nt.nodes; L = nt.links
    bs = next(n for n in N if n.type == 'BSDF_PRINCIPLED'); k = _value(nt, 'frost', 0.)
    tc = N.new('ShaderNodeTexCoord'); vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 28. * scale
    try: vo.feature = 'DISTANCE_TO_EDGE'
    except Exception: pass
    L.new(tc.outputs[coord], vo.inputs['Vector'])                     # coord='UV' for characters (the pattern sticks to the skin as it moves)
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3. * scale; nz.inputs['Detail'].default_value = 5.; L.new(tc.outputs[coord], nz.inputs['Vector'])
    # coverage grows with the level through low-frequency noise (patches, soft edges); crystal edges sparkle brighter inside it
    cov = N.new('ShaderNodeMath'); cov.operation = 'MULTIPLY_ADD'; L.new(k.outputs[0], cov.inputs[0]); cov.inputs[1].default_value = 1.25; cov.inputs[2].default_value = -.35
    df = N.new('ShaderNodeMath'); df.operation = 'SUBTRACT'; L.new(cov.outputs[0], df.inputs[0]); L.new(nz.outputs['Fac'], df.inputs[1])
    mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = -.08; mr.inputs['From Max'].default_value = .18; mr.interpolation_type = 'SMOOTHSTEP'; L.new(df.outputs[0], mr.inputs['Value'])
    ed = N.new('ShaderNodeMapRange'); ed.inputs['From Min'].default_value = .0; ed.inputs['From Max'].default_value = .06; ed.inputs['To Min'].default_value = 1.; ed.inputs['To Max'].default_value = .55
    L.new(vo.outputs['Distance'], ed.inputs['Value'])
    fz = N.new('ShaderNodeMath'); fz.operation = 'MULTIPLY'; L.new(mr.outputs['Result'], fz.inputs[0]); L.new(ed.outputs['Result'], fz.inputs[1])
    fz2 = N.new('ShaderNodeMath'); fz2.operation = 'MULTIPLY'; L.new(fz.outputs[0], fz2.inputs[0]); fz2.inputs[1].default_value = .8
    def mix_in(inp, val, dtype='RGBA'):
        src = inp.links[0].from_socket if inp.links else None
        mx = N.new('ShaderNodeMix'); mx.data_type = dtype; L.new(fz2.outputs[0], mx.inputs['Factor'])
        if dtype == 'RGBA':
            if src is not None: L.new(src, mx.inputs['A'])
            else: mx.inputs['A'].default_value = tuple(inp.default_value)
            mx.inputs['B'].default_value = (*lin(color), 1)
        else:
            if src is not None: L.new(src, mx.inputs['A'])
            else: mx.inputs['A'].default_value = inp.default_value
            mx.inputs['B'].default_value = val
        L.new(mx.outputs['Result'], inp)
    mix_in(bs.inputs['Base Color'], None); mix_in(bs.inputs['Roughness'], .35, 'FLOAT')
    if 'Coat Weight' in bs.inputs: mix_in(bs.inputs['Coat Weight'], .6, 'FLOAT')
    return m

def toon(color, rough=.45, emit=0., name=None):
    m = bpy.data.materials.new(name or 'toon_' + color); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*lin(color), 1); b.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in b.inputs: b.inputs['Coat Weight'].default_value = .3
    if emit: b.inputs['Emission Color'].default_value = (*lin(color), 1); b.inputs['Emission Strength'].default_value = emit
    return m

def arrow(name, color, length=1., r=.06, head=.22, c=None, emit=1.2):
    """A 3D arrow from the origin along +Z (tip at z = length). Scale z to grow it, rotate it to aim."""
    bm = bmesh.new(); sh = length - head
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=r, radius2=r, depth=sh, matrix=Matrix.Translation((0, 0, sh / 2)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=r * 2.6, radius2=0., depth=head, matrix=Matrix.Translation((0, 0, sh + head / 2)))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); (c or bpy.context.scene.collection).objects.link(ob)
    me.materials.append(toon(color, emit=emit, name='arrow_' + name)); return ob

def aim(ob, frm, to):
    """Place an arrow (built along +Z) from point frm pointing at point to; returns its length."""
    d = Vector(to) - Vector(frm); ob.location = frm; ob.rotation_mode = 'QUATERNION'; ob.rotation_quaternion = d.to_track_quat('Z', 'Y')
    return d.length
