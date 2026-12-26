# The small moving version: builds a video's own scene file, then draws every 3rd frame at a quarter of the size.
#   blender -b --factory-startup --python engine/tools/rough.py -- <blender/build.py> --events --samples 8 --res .25 --want 0-90,240-300 --every 3 [--cpu]
# The scene file runs unchanged: without --still and --frames it bakes, writes its anchors and sound cues, and hands over. --cpu draws with Cycles
# on the processor (Eevee needs a graphics card): light and smoke look a little different there, movement and framing do not.
import bpy, sys, os, runpy
argv = sys.argv[sys.argv.index('--') + 1:]; arg = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
g = runpy.run_path(os.path.abspath(argv[0]), run_name='__main__'); film = next(v for v in g.values() if type(v).__name__ == 'Film')
sc = film.sc; r = sc.render; every = int(arg('--every', 3)); out = os.path.join(film.DIR, 'rough'); os.makedirs(out, exist_ok=True)
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, int(float(arg('--res', .25)) * 100); r.use_motion_blur = False; r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 88
if '--cpu' in argv:
    r.engine = 'CYCLES'; c = sc.cycles; c.device = 'CPU'; c.samples = int(arg('--samples', 8)); c.max_bounces = 3; c.volume_bounces = 0; c.caustics_reflective = c.caustics_refractive = False; r.use_persistent_data = False
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = False
want = [f for a, b in (map(int, x.split('-')) for x in arg('--want', '0-99999').split(',')) for f in range(-(-a // every) * every, min(b, film.NF - 1) + 1, every) if film.own(f)]
for f in want:
    p = os.path.join(out, 'f_%04d.jpg' % f)
    if os.path.exists(p): continue                              # a second try after a crash goes on where it stopped
    sc.frame_set(f); r.filepath = p; bpy.ops.render.render(write_still=True)
print('ROUGH %d pictures' % len(want))
