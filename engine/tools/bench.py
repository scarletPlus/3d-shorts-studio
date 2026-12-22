# Speed test: a small dressed scene (sky, textured ground, two people) at full size. Prints seconds per frame on this GPU.
#   blender -b --factory-startup --python engine/tools/bench.py -- <out_dir>
import bpy, sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'kit', 'blender'))
import stage as SG, cast as CA, core as K
from mathutils import Vector
OUT = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
SG.world(sc, 'golden'); SG.sun(sc, d=(-.7, -.3, .35)); c = SG.coll('set'); SG.ground('dirt', 200, c=c)
for i, (x, y, b, col) in enumerate([(-.6, 0, 'man', '#c8352b'), (.6, .8, 'woman', '#2f6f8f')]):
    a = CA.Actor('p%d' % i, b, outfit=dict(shirt=col, pants='#2c3e5c', shoes='#1d1d1f'), hair='parted' if b == 'man' else 'long', coll=c); a.play([(0, 'Idle_Loop')]); bk = K.Bake(); a.place(bk, 0, (x, y, 0), 0); bk.flush()
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -4.6, 1.5); cam.rotation_euler = (Vector((0, 0, 1.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 40; cam.data.sensor_fit = 'VERTICAL'
SG.eevee(sc, samples=32, res=1.); ts = []
for f in range(7):
    sc.frame_set(f); sc.render.filepath = os.path.join(OUT, 'bench_%d.jpg' % f); t = time.time(); bpy.ops.render.render(write_still=True); ts.append(time.time() - t)
try:
    import gpu; print('BENCH_GPU', gpu.platform.renderer_get())
except Exception as e: print('gpu name unavailable:', e)
ts = sorted(ts[2:]); print('BENCH %.3f' % ts[len(ts) // 2])       # the first frames also compile shaders
