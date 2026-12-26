# Characters for Blender videos: rigged people (Quaternius Universal Base Characters + mannequins, CC0),
# dressed in code, animated with the 86 clips of the Universal Animation Library 1 + 2 (CC0, one shared 65-bone rig).
#
#   import cast as CA
#   CA.FPS = 30
#   a = CA.Actor('you', body='man', outfit=dict(shirt='#c8352b', pants='#2c3e5c', shoes='#1d1d1f'), hair='parted', coll=c)
#   a.play([(0, 'Walk_Loop'), (2.4, 'Idle_Talking_Loop', dict(blend=.3)), (5, 'Crouch_Idle_Loop')])
#   a.place(B, f, pos=(0, 0, 0), yaw=0)          # every frame from the video's state(): B is the video's Bake
#   a.attach(prop_obj, 'hand_r')                  # props follow a bone
#   a.head_world(f) / a.bone_world('hand_r')      # for cameras and anchors (after the frame is set)
#
# Bodies: man, woman (Superhero proportions, skin texture, face), dummy / dummy_f (smooth mannequins: crash-test look).
# Facing: yaw 0 = the character looks along -Y (Blender's glTF front). Height: scale with height=.
import bpy, os, math
import numpy as np
from mathutils import Vector, Matrix

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'assets')).replace('\\', '/') + '/characters/quaternius-universal'
UBC = ROOT + '/Universal Base Characters[Standard]'
UAL1 = ROOT + '/Universal Animation Library[Standard]/Unreal-Godot/UAL1_Standard.glb'
UAL2 = ROOT + '/Universal Animation Library 2[Standard]/Unreal-Godot/UAL2_Standard.glb'
BODIES = {
    'man': (UBC + '/Base Characters/Godot - UE/Superhero_Male_FullBody.gltf', 'SuperHero_Male'),
    'woman': (UBC + '/Base Characters/Godot - UE/Superhero_Female_FullBody.gltf', 'SuperHero_Female'),
    'dummy': (UAL1, 'Mannequin'),
    'dummy_f': (ROOT + '/Universal Animation Library 2[Standard]/Female Mannequin/Unreal-Godot/Mannequin_F.glb', 'Mannequin_F'),
}
HAIRS = {'parted': 'Hair_SimpleParted', 'long': 'Hair_Long', 'buns': 'Hair_Buns', 'buzz': 'Hair_Buzzed', 'buzz_f': 'Hair_BuzzedFemale', 'beard': 'Hair_Beard'}
HAIR_DIR = UBC + '/Hairstyles/Rigged to Head Bone/glTF (Godot -Unreal)'
FPS = 30

SHIRT = ('spine_01', 'spine_02', 'spine_03', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r')
SLEEVE = ('lowerarm_l', 'lowerarm_r')
PANTS = ('pelvis', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r')
SHOES = ('foot_l', 'foot_r', 'ball_l', 'ball_r', 'ball_leaf_l', 'ball_leaf_r')

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]

def _import(path, coll):
    before = set(bpy.data.objects); acts0 = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path, import_select_created_objects=False)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for c in list(o.users_collection): c.objects.unlink(o)
        coll.objects.link(o)
    return new, [a for a in bpy.data.actions if a not in acts0]

# ---------------- the clip library (both packs, loaded once) ----------------
CLIPS = {}
def library():
    if CLIPS: return CLIPS
    tmp = bpy.data.collections.new('_ual')
    for path in (UAL1, UAL2):
        obs, acts = _import(path, tmp)
        for a in acts:
            nm = a.name.split('|')[-1]
            if nm in CLIPS: bpy.data.actions.remove(a); continue
            a.use_fake_user = True; CLIPS[nm] = a
        for o in obs: bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(tmp)
    return CLIPS

def clip_len(name):
    a = library()[name]; r = a.frame_range; return (r[1] - r[0]) / FPS

# ---------------- clothes in code ----------------
def _region_attr(me, ob, sleeves):
    """Per-vertex weights for shirt / pants / shoes from the skin weights (rest pose), stored as colour attribute 'cloth'."""
    gi = {g.index: g.name for g in ob.vertex_groups}
    shirt = set(SHIRT + (SLEEVE if sleeves else ())); n = len(me.vertices)
    W = np.zeros((n, 3))
    zs = np.array([v.co.z for v in me.vertices]); ys = np.array([v.co.y for v in me.vertices])
    for i, v in enumerate(me.vertices):
        for g in v.groups:
            nm = gi.get(g.group, '')
            if nm in shirt: W[i, 0] += g.weight
            elif nm in PANTS: W[i, 1] += g.weight
            elif nm in SHOES: W[i, 2] += g.weight
    return W, zs

def _sstep(x, a, b):
    x = np.clip((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)

def dress(ob, outfit, sleeves=False, waist=None, fit=True):
    """Clothes in code: shirt, trousers and shoes painted from the skin weights. fit=True also smooths the
    muscles away under the cloth and puffs it out a little, so it reads as fabric, not body paint."""
    me = ob.data; W, zs = _region_attr(me, ob, sleeves)
    if waist is not None:                                           # shirt hangs over the belt line (smooth hem)
        k = _sstep(zs, waist - .03, waist + .03); W[:, 0] += W[:, 1] * k; W[:, 1] *= 1 - k
    W = np.clip(W, 0, 1)
    if fit:
        n = len(me.vertices); co = np.zeros(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); co0 = co.copy()
        nr = np.zeros(n * 3); me.vertices.foreach_get('normal', nr); nr = nr.reshape(-1, 3)
        ed = np.zeros(len(me.edges) * 2, int); me.edges.foreach_get('vertices', ed); ed = ed.reshape(-1, 2)
        # vertices split at UV seams sit on top of each other: weld them for the smoothing
        key = np.round(co / 1e-4).astype(np.int64); _, wid = np.unique(key, axis=0, return_inverse=True); wid = wid.ravel()
        m = _sstep(W.sum(1), .35, .65); nw = wid.max() + 1
        e0, e1 = wid[ed[:, 0]], wid[ed[:, 1]]; keep = e0 != e1; e0, e1 = e0[keep], e1[keep]
        P = np.zeros((nw, 3)); np.add.at(P, wid, co); cntw = np.bincount(wid, minlength=nw)[:, None]; P /= cntw
        mw = np.zeros(nw); np.maximum.at(mw, wid, m)
        for _ in range(8):
            acc = np.zeros_like(P); c = np.zeros(nw)
            np.add.at(acc, e0, P[e1]); np.add.at(acc, e1, P[e0]); np.add.at(c, e0, 1); np.add.at(c, e1, 1)
            avg = acc / np.maximum(c, 1)[:, None]; P = P + (avg - P) * (.5 * mw)[:, None]
        co = P[wid]
        Nw = np.zeros((nw, 3)); np.add.at(Nw, wid, nr); Nw /= np.maximum(np.linalg.norm(Nw, axis=1), 1e-9)[:, None]
        puff = .011 * W[:, 0] + .016 * W[:, 1] + .022 * W[:, 2]
        co = co + Nw[wid] * (puff * m)[:, None]
        d = co - co0
        if me.shape_keys:
            for kb in me.shape_keys.key_blocks:
                a = np.zeros(n * 3); kb.data.foreach_get('co', a); kb.data.foreach_set('co', (a.reshape(-1, 3) + d).ravel())
        me.vertices.foreach_set('co', co.ravel()); me.update()
    at = me.color_attributes.get('cloth') or me.color_attributes.new('cloth', 'FLOAT_COLOR', 'POINT')
    at.data.foreach_set('color', np.c_[W, np.ones(len(W))].ravel())
    for m_ in me.materials:
        if m_ is None or m_.get('_dressed'): continue
        _dress_mat(m_, outfit); m_['_dressed'] = 1

def _dress_mat(m, outfit):
    nt = m.node_tree; N = nt.nodes; L = nt.links
    bs = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
    # current skin colour (texture or flat), kept as the base under the clothes
    base_in = bs.inputs['Base Color']; base_src = base_in.links[0].from_socket if base_in.links else None
    rough_in = bs.inputs['Roughness']; rough_src = rough_in.links[0].from_socket if rough_in.links else None
    attr = N.new('ShaderNodeAttribute'); attr.attribute_name = 'cloth'; attr.attribute_type = 'GEOMETRY'
    sep = N.new('ShaderNodeSeparateColor'); L.new(attr.outputs['Color'], sep.inputs[0])
    def crisp(sock):                                                # sharp seam from the smooth weights
        mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = .42; mr.inputs['From Max'].default_value = .58
        mr.interpolation_type = 'SMOOTHSTEP'; L.new(sock, mr.inputs['Value']); return mr.outputs['Result']
    ks, kp, kf = crisp(sep.outputs[0]), crisp(sep.outputs[1]), crisp(sep.outputs[2])
    # fabric grain
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900.; nz.inputs['Detail'].default_value = 2.
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    col = base_src
    if col is None:
        rgb = N.new('ShaderNodeRGB'); rgb.outputs[0].default_value = tuple(base_in.default_value); col = rgb.outputs[0]
    rgh = rough_src
    if rgh is None:
        v_ = N.new('ShaderNodeValue'); v_.outputs[0].default_value = rough_in.default_value; rgh = v_.outputs[0]
    for k, key, r_ in ((kp, 'pants', .78), (ks, 'shirt', .86), (kf, 'shoes', .5)):
        if key not in outfit: continue
        c = N.new('ShaderNodeRGB'); c.outputs[0].default_value = (*lin(outfit[key]), 1)
        tex = N.new('ShaderNodeMix'); tex.data_type = 'RGBA'; tex.blend_type = 'MULTIPLY'; tex.inputs['Factor'].default_value = .07
        L.new(c.outputs[0], tex.inputs['A']); L.new(nz.outputs['Fac'], tex.inputs['B'])
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; L.new(k, mx.inputs['Factor']); L.new(col, mx.inputs['A']); L.new(tex.outputs['Result'], mx.inputs['B'])
        col = mx.outputs['Result']
        mr = N.new('ShaderNodeMix'); mr.data_type = 'FLOAT'; L.new(k, mr.inputs['Factor']); L.new(rgh, mr.inputs['A']); mr.inputs['B'].default_value = r_
        rgh = mr.outputs['Result']
    L.new(col, base_in); L.new(rgh, rough_in)
    # flatten the body's muscle normal map under the clothes
    nm = next((n for n in N if n.type == 'NORMAL_MAP'), None)
    if nm is not None:
        cov = N.new('ShaderNodeMath'); cov.operation = 'MAXIMUM'; L.new(ks, cov.inputs[0]); L.new(kp, cov.inputs[1])
        inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.; L.new(cov.outputs[0], inv.inputs[1])
        L.new(inv.outputs[0], nm.inputs['Strength'])
    for k in ('Specular IOR Level',):
        if k in bs.inputs: bs.inputs[k].default_value = .35

def tint(m, color, mult=True):
    """Tint a material's base colour (skin tone, hair colour, mannequin paint)."""
    nt = m.node_tree; N = nt.nodes; L = nt.links
    bs = next(n for n in N if n.type == 'BSDF_PRINCIPLED'); base_in = bs.inputs['Base Color']
    if not base_in.links or not mult: base_in.default_value = (*lin(color), 1); return
    src = base_in.links[0].from_socket
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.
    L.new(src, mx.inputs['A']); mx.inputs['B'].default_value = (*lin(color), 1); L.new(mx.outputs['Result'], base_in)

# ---------------- the actor ----------------
class Actor:
    def __init__(s, name, body='man', outfit=None, hair=None, hair_color=None, skin=None, paint=None, joints=None,
                 sleeves=False, height=None, coll=None):
        library()
        s.name = name; s.coll = coll or bpy.context.scene.collection
        path, mesh_name = BODIES[body]
        obs, acts = _import(path, s.coll)
        for a in acts:                                              # dummy bodies come with the clips again: drop the copies
            if a not in CLIPS.values(): bpy.data.actions.remove(a)
        s.arm = next(o for o in obs if o.type == 'ARMATURE'); s.arm.name = name
        for o in obs:
            if o.type == 'MESH' and o.parent is None: bpy.data.objects.remove(o, do_unlink=True)   # the stray icosphere
        s.meshes = [o for o in s.arm.children if o.type == 'MESH']
        s.body = max(s.meshes, key=lambda o: len(o.data.polygons))
        for o in s.meshes: o.name = '%s_%s' % (name, o.name.split('.')[0])
        ad = s.arm.animation_data_create(); ad.action = None
        for tr in list(ad.nla_tracks): ad.nla_tracks.remove(tr)
        s.arm.rotation_mode = 'QUATERNION'
        # own copies of the materials, so two actors can wear different clothes
        for o in s.meshes:
            for i, m in enumerate(o.data.materials):
                if m is not None: o.data.materials[i] = m.copy()
        if body.startswith('dummy'):
            for m in s.body.data.materials:
                if m is None: continue
                if 'Joint' in m.name: tint(m, joints or '#26282c', mult=False)
                else: tint(m, paint or '#f2c230', mult=False)
                bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); bs.inputs['Roughness'].default_value = .42
        elif skin: tint(s.body.data.materials[0], skin)
        if outfit:
            hz = s.arm.data.bones['pelvis'].head_local.z
            dress(s.body, outfit, sleeves=sleeves, waist=None if body.startswith('dummy') else hz + .1)
        brow = hair_color or '#3b2a1e'                               # eyebrows share the hair material: give them a colour
        for o in s.meshes:
            if o is not s.body and 'Eyebrow' in o.name:
                for m in o.data.materials:
                    if m is not None: tint(m, brow)
        if hair: s._hair(HAIRS.get(hair, hair), hair_color)
        if height:
            top = max((s.arm.matrix_world @ Vector(c)).z for c in s.body.bound_box)
            k = height / top; s.arm.scale = (k, k, k)
        s.k = s.arm.scale[0]

    def _hair(s, name, color):
        obs, _ = _import(HAIR_DIR + '/%s.gltf' % name, s.coll)
        hm = next(o for o in obs if o.type == 'MESH' and o.vertex_groups)
        src_arm = next(o for o in obs if o.type == 'ARMATURE')
        # move the hair to this body's head, then bind it to this skeleton
        d = s.arm.data.bones['Head'].head_local - src_arm.data.bones['Head'].head_local
        hm.data.transform(Matrix.Translation(d))
        mw = hm.matrix_world.copy(); hm.parent = s.arm; hm.matrix_world = mw
        for md in hm.modifiers:
            if md.type == 'ARMATURE': md.object = s.arm
        for o in obs:
            if o is not hm: bpy.data.objects.remove(o, do_unlink=True)
        hm.name = '%s_hair' % s.name
        for i, m in enumerate(hm.data.materials):
            if m is None: continue
            hm.data.materials[i] = m.copy()
            if color: tint(hm.data.materials[i], color)
        s.meshes.append(hm)

    def play(s, clips):
        """clips: [(t_start, 'Clip_Name', {speed, loop, blend, offset, hold})...], in time order.
        Each clip plays from t_start until the next one takes over, cross-fading over `blend` s (default .25).
        offset: seconds into the clip to start from. loop defaults to True for *_Loop clips."""
        ad = s.arm.animation_data
        for tr in list(ad.nla_tracks): ad.nla_tracks.remove(tr)
        for i, c in enumerate(clips):
            t0, nm = c[0], c[1]; o = c[2] if len(c) > 2 else {}
            act = CLIPS[nm]; a0, a1 = act.frame_range
            sp = o.get('speed', 1.); bl = o.get('blend', .25) if i else 0.
            loop = o.get('loop', nm.endswith('_Loop'))
            nxt = clips[i + 1][0] + (clips[i + 1][2].get('blend', .25) if len(clips[i + 1]) > 2 else .25) if i + 1 < len(clips) else None
            tr = ad.nla_tracks.new(); tr.name = '%02d %s' % (i, nm)
            st = tr.strips.new(nm, int(round(t0 * FPS)), act)
            try:
                if st.action_slot is None and len(act.slots): st.action_slot = act.slots[0]
            except Exception: pass
            st.action_frame_start = a0 + o.get('offset', 0.) * FPS; st.action_frame_end = a1
            st.scale = 1. / sp
            one = (st.action_frame_end - st.action_frame_start) / sp      # frames for one pass
            if loop and nxt is not None: st.repeat = max(1., (nxt * FPS - t0 * FPS) / max(one, 1.) + .01)
            elif loop: st.repeat = 400.
            st.frame_start = t0 * FPS
            st.blend_in = min(bl * FPS, (st.frame_end - st.frame_start) * .5)
            # the first clip also holds backwards: motion blur looks half a frame before frame 0, and would mix in the resting pose (a ghost in the hook)
            st.extrapolation = 'HOLD' if i == 0 else 'HOLD_FORWARD' if (not loop or i == len(clips) - 1 or o.get('hold')) else 'NOTHING'
            st.blend_type = 'REPLACE'
        s.clips = clips

    def place(s, B, f, pos, yaw=0., k=None):
        """Key the character's position (feet on the ground) and heading for frame f with the video's Bake B."""
        for i in range(3): B.key(s.arm, 'location', i, f, float(pos[i]))
        q = Matrix.Rotation(yaw, 4, 'Z').to_quaternion()
        for i in range(4): B.key(s.arm, 'rotation_quaternion', i, f, q[i])
        if k is not None:
            for i in range(3): B.key(s.arm, 'scale', i, f, max(1e-4, k * s.k))

    def show(s, B, f, on):
        for o in s.meshes: B.key(o, 'hide_render', None, f, not on, const=True)

    def bone_world(s, bone):
        pb = s.arm.pose.bones[bone]; return s.arm.matrix_world @ pb.head

    def head_world(s): return s.bone_world('Head') + Vector((0, 0, .1 * s.k))

    def attach(s, ob, bone='hand_r', offset=(0, 0, 0), rot=(0, 0, 0)):
        """Parent a prop to a bone; offset/rot are in the bone's space (metres, radians)."""
        ob.parent = s.arm; ob.parent_type = 'BONE'; ob.parent_bone = bone
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.location = Vector(offset) - Vector((0, s.arm.data.bones[bone].length, 0))
        ob.rotation_euler = rot
        return ob

def walk_path(points, t0, speed=1.35):
    """A path the character walks at a steady speed: returns pos(t), yaw(t) along straight segments."""
    P = [np.array(p, float) for p in points]; seg = [np.linalg.norm(P[i + 1] - P[i]) for i in range(len(P) - 1)]
    tot = sum(seg)
    def at(t):
        d = min(max(0., (t - t0) * speed), tot); i = 0
        while i < len(seg) - 1 and d > seg[i]: d -= seg[i]; i += 1
        v = (P[i + 1] - P[i]) / max(seg[i], 1e-9)
        return P[i] + v * min(d, seg[i]), math.atan2(v[0], -v[1])
    return at, tot / speed

# ---------------- animals and other rigged models with their own clips ----------------
class Creature:
    """Any rigged glTF with its own clips (the Quaternius animals in assets/models/animals).
    c = Creature(path, length=.7, coll=..., name='frog'); c.play([(t, 'Frog_Idle', {loop, speed, blend, offset, hold})]);
    hold = seconds into the clip to freeze on (an animal that sits quite still). c.place(B, f, pos, yaw, k) keys the root (yaw 0 = as imported).
    c.clips lists the clip names; c.meshes the mesh objects (tint with cast.tint)."""
    def __init__(s, path, length=1., coll=None, name='creature'):
        coll = coll or bpy.context.scene.collection
        new, acts = _import(path, coll)
        names = [o.name for o in new]
        for nm in [n for n in names if n.startswith('Icosphere') and bpy.data.objects[n].type == 'MESH']: bpy.data.objects.remove(bpy.data.objects[nm]); names.remove(nm)
        new = [bpy.data.objects[n] for n in names]
        s.arm = next(o for o in new if o.type == 'ARMATURE'); s.meshes = [o for o in new if o.type == 'MESH']
        s.clips = {a.name.split('|')[-1]: a for a in acts}
        for a in acts: a.use_fake_user = True
        ad = s.arm.animation_data or s.arm.animation_data_create(); ad.action = None
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(b) for o in s.meshes for b in o.bound_box]
        ext = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
        s.k = length / max(ext[0], ext[1]); s.zmin = -min(p.z for p in pts) * s.k
        s.root = bpy.data.objects.new(name, None); coll.objects.link(s.root); s.root.rotation_mode = 'QUATERNION'
        for o in new:
            if o.parent is None: o.parent = s.root
        s.root.scale = (s.k,) * 3
    def play(s, clips):
        ad = s.arm.animation_data
        for tr in list(ad.nla_tracks): ad.nla_tracks.remove(tr)
        for i, c in enumerate(clips):
            t0, nm = c[0], c[1]; o = c[2] if len(c) > 2 else {}
            act = s.clips[nm]; a0, a1 = act.frame_range
            sp = o.get('speed', 1.); bl = o.get('blend', .25) if i else 0.
            hold = o.get('hold'); loop = o.get('loop', hold is None and ('Idle' in nm or 'Walk' in nm or 'Run' in nm))
            nxt = clips[i + 1][0] if i + 1 < len(clips) else None
            tr = s.arm.animation_data.nla_tracks.new(); tr.name = '%02d %s' % (i, nm)
            st = tr.strips.new(nm, int(round(t0 * FPS)), act)
            try:
                if st.action_slot is None and len(act.slots): st.action_slot = act.slots[0]
            except Exception: pass
            if hold is not None:
                h = min(a1 - .5, a0 + hold * FPS); st.action_frame_start = h; st.action_frame_end = h + .5; loop = False
            else:
                st.action_frame_start = a0 + o.get('offset', 0.) * FPS; st.action_frame_end = a1
            st.scale = 1. / sp
            one = (st.action_frame_end - st.action_frame_start) / sp
            if loop and nxt is not None: st.repeat = max(1., (nxt - t0) * FPS / max(one, 1.) + .01)
            elif loop: st.repeat = 400.
            st.frame_start = t0 * FPS
            st.blend_in = min(bl * FPS, max(0., (st.frame_end - st.frame_start) * .5))
            st.extrapolation = 'HOLD' if i == 0 else 'HOLD_FORWARD'; st.blend_type = 'REPLACE'
    def place(s, B, f, pos, yaw=0., k=None):
        for i in range(3): B.key(s.root, 'location', i, f, float(pos[i]))
        q = Matrix.Rotation(yaw, 4, 'Z').to_quaternion()
        for i in range(4): B.key(s.root, 'rotation_quaternion', i, f, q[i])
        if k is not None:
            for i in range(3): B.key(s.root, 'scale', i, f, max(1e-4, k * s.k))
