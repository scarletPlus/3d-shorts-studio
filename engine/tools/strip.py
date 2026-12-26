"""The swipe check: the video as rows of pictures, one every half second, and the stretches where the picture hardly changes.
    python strip.py <video_dir> rough|video      -> sheets/strip_1.jpg, strip_2.jpg ... (30 s each) and sheets/strip.json
How it measures: the picture is shrunk to 36 x 64 dots (what a glance sees) and compared with the picture half a second later, for every tenth
of a second. Where the pictures without captions are still there (rough/, frames/) it uses those; otherwise it covers the caption band."""
import sys, os, json, glob, shutil, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
D, SRC = os.path.abspath(sys.argv[1]), sys.argv[2]; EVERY, LOW, HOLD, COLS, ROWS, W, H = .5, 12., 1.5, 12, 5, 150, 267
MP4 = os.path.join(D, 'rough', 'rough.mp4') if SRC == 'rough' else os.path.join(D, os.path.basename(D) + '.mp4')
if not os.path.exists(MP4): sys.exit('that video is not there yet: ' + MP4)
if not shutil.which('ffmpeg'): sys.exit('ffmpeg is not installed: open the app, Setup, "Install what is missing"')

def small(im): return np.asarray(im.convert('RGB').resize((36, 64), Image.BOX), float)
with tempfile.TemporaryDirectory() as T:
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', MP4, '-vf', 'fps=10:round=down,scale=%d:%d' % (W, H), '-q:v', '3', os.path.join(T, '%05d.jpg')], check=True)
    shown = [Image.open(f).copy() for f in sorted(glob.glob(os.path.join(T, '*.jpg')))]
N = len(shown); raw = [os.path.join(D, 'rough' if SRC == 'rough' else 'frames', 'f_%04d.jpg' % (i * 3)) for i in range(N)]; bare = all(os.path.exists(f) for f in raw)
def load(f): im = Image.open(f); im.draft('RGB', (135, 240)); return small(im)
A = np.stack([load(f) for f in raw] if bare else [small(im) for im in shown])
if not bare: A[:, 39:48] = A[:, 39:40]                           # the caption band: words that change are not a picture that changes
S = 5; d = np.abs(A[S:] - A[:-S]).mean(axis=(1, 2, 3)) / np.maximum(14., A[:-S].std(axis=(1, 2)).mean(axis=1)) * 100 if N > S else np.zeros(0)

# the stretches: every moment whose picture half a second later is nearly the same, joined when they touch
runs = []
for i, x in enumerate(d):
    if x >= LOW: continue
    if runs and i - runs[-1][1] <= 1: runs[-1][1] = i
    else: runs.append([i, i])
tl = os.path.join(D, 'timeline.json'); lines = json.load(open(tl, encoding='utf8'))['lines'] if os.path.exists(tl) else []
line = lambda t: next((l['id'] for l in reversed(lines) if l['t0'] <= t + .3), lines[0]['id'] if lines else None)
holds = [dict(a=round(a / 10, 1), b=round(min(b + S, N) / 10, 1), line=line(a / 10)) for a, b in runs if (b + S - a) / 10 > HOLD]

out = os.path.join(D, 'sheets'); os.makedirs(out, exist_ok=True); [os.remove(f) for f in glob.glob(os.path.join(out, 'strip_*.jpg'))]
step = int(EVERY * 10); tiles = shown[::step]; font = ImageFont.load_default(17); sheets = []; per = COLS * ROWS; LH = 24
for k in range(0, len(tiles), per):
    part = tiles[k:k + per]; im = Image.new('RGB', (COLS * W, -(-len(part) // COLS) * (H + LH)), '#111'); dr = ImageDraw.Draw(im)
    for j, p in enumerate(part):
        x, y, t = j % COLS * W, j // COLS * (H + LH), (k + j) * EVERY; held = any(h['a'] <= t + .05 and t < h['b'] for h in holds); im.paste(p, (x, y))
        dr.rectangle((x, y + H, x + W - 1, y + H + LH - 1), fill='#c8352b' if held else '#111'); dr.text((x + 6, y + H + 2), '%.1f s' % t, fill='#fff', font=font)
    sheets.append('strip_%d.jpg' % (len(sheets) + 1)); im.save(os.path.join(out, sheets[-1]), quality=86)
json.dump(dict(source=SRC, made=int(os.path.getmtime(MP4) * 1000), every=EVERY, seconds=round(N / 10, 1), holds=holds, change=[int(min(999, x)) for x in d[::step]], sheets=sheets), open(os.path.join(out, 'strip.json'), 'w'))
text = {l['id']: l['text'] for l in lines}
for f in sheets: print('sheets/' + f)
if not holds: print('SWIPE CHECK: no stretch over %.1f s where the picture hardly changes' % HOLD)
for h in holds: print('SWIPE CHECK: %.1f-%.1f s (%.1f s) the picture hardly changes%s' % (h['a'], h['b'], h['b'] - h['a'], ' · line %s: %s' % (h['line'], text[h['line']][:60]) if h['line'] else ''))
