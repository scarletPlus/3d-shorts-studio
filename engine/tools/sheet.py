"""A contact sheet: python sheet.py <out.jpg> <columns> <image> ...   (tiles 270 px wide, the file name under each)"""
import sys, os
from PIL import Image, ImageDraw
out, cols, fs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]; W = 270; ims = []
for f in fs:
    im = Image.open(f).convert('RGB'); ims.append((os.path.splitext(os.path.basename(f))[0], im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)))
H = max(i.height for _, i in ims) + 22; rows = -(-len(ims) // cols); S = Image.new('RGB', (cols * W, rows * H), '#111'); D = ImageDraw.Draw(S)
for k, (n, im) in enumerate(ims): x, y = k % cols * W, k // cols * H; S.paste(im, (x, y)); D.text((x + 6, y + H - 18), n, fill='#fff')
S.save(out, quality=88); print(out)
