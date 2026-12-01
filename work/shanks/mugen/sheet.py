"""contact sheet: python3 -I mugen/sheet.py out.png name name ... (rows wrap at 1800 px); names g_i or 'base:<id>'"""
import sys
from PIL import Image, ImageDraw
out, names = sys.argv[1], sys.argv[2:]
ims = []
for n in names:
    p = f'base/jianba/{n[5:]}.png' if n.startswith('base:') else f'mugen_png/{n}.png'
    ims.append((n, Image.open(p).convert('RGBA')))
rows, row, x = [], [], 0
for n, i in ims:
    if x + i.width > 1800 and row:
        rows.append(row); row, x = [], 0
    row.append((n, i)); x += i.width + 8
rows.append(row)
H = sum(max(i.height for _, i in r) + 12 for r in rows)
sh = Image.new('RGBA', (1800, H), (96, 112, 140, 255)); d = ImageDraw.Draw(sh); y = 0
for r in rows:
    x = 0
    for n, i in r:
        sh.alpha_composite(i, (x, y + 12)); d.text((x, y), n.replace('base:', 'K'), fill=(255, 255, 0, 255)); x += i.width + 8
    y += max(i.height for _, i in r) + 12
sh.save(out)
