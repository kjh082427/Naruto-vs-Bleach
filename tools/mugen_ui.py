#!/usr/bin/env python3
"""BVN select / loading / cut-in bitmaps of a MUGEN-sprite fighter from its MUGEN portraits (group 9000).

  python3 tools/mugen_ui.py <name> [--portrait 9000_2] [--strip 9000_5] [--strip2 9000_4] [--icon 9000_0]
        [--face-box x0,y0,x1,y1]      (part of the portrait used for the cut-in face, portrait px; default: top third)
  -> work/<name>/ui/{icon, portrait, banner, face1, face2}.png + layout.json + preview.png  (as work/shanks/ui)

Picks by size when not given: icon = 9000_0 (42x42 small portrait), portrait = the tallest 9000 picture that is not a
120 px strip, strip = the widest 120 px tall 9000 picture (versus banner), strip2 = another 120 px strip (cut-in eyes).
"""
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX_PORTRAIT = (-3, 73, 150, 456)     # sprite 1346 standing-art box (local px)
BOX_FACE1 = (-90, -64, 121.5, 70)     # sprite 1676 cut-in box
FACE2 = (224, 104, -96.25, -49.0)     # eyes panel size and place


def fit(im, w, h):
    k = min(w / im.width, h / im.height)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


def cover(im, w, h, fy=0.5):
    k = max(w / im.width, h / im.height)
    im = im.resize((max(w, round(im.width * k)), max(h, round(im.height * k))), Image.LANCZOS)
    x, y = (im.width - w) // 2, int((im.height - h) * fy)
    return im.crop((x, y, x + w, y + h))


def trim(im):
    bb = im.getbbox()
    return im.crop(bb) if bb else im


def main():
    a = sys.argv[1:]
    name = a[0]
    opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
    src = os.path.join(ROOT, 'work', name, 'mugen_png')
    ax = json.load(open(os.path.join(src, 'axes.json')))
    pics = {k: Image.open(os.path.join(src, k + '.png')).convert('RGBA') for k in ax if k.startswith('9000_')
            and k not in ('9000_1', '9000_21')}  # 9000_1: win quote picture (caption), 9000_21: faction logo
    strips = sorted((k for k, i in pics.items() if i.height == 120 and i.width >= 300), key=lambda k: -pics[k].width)
    tall = sorted((k for k, i in pics.items() if i.height >= 300 and i.height != 120 and i.width < i.height * 1.6
                   and i.width >= 200), key=lambda k: -pics[k].height)
    pk = opt('--portrait') or tall[0]
    sk = opt('--strip') or strips[0]
    s2 = opt('--strip2') or (strips[1] if len(strips) > 1 else sk)
    ik = opt('--icon') or '9000_0'
    out = os.path.join(ROOT, 'work', name, 'ui')
    os.makedirs(out, exist_ok=True)
    layout = {}
    # icon: the small MUGEN portrait on an opaque dark tile
    icon = Image.new('RGBA', (50, 48), (24, 20, 28, 255))
    ic = fit(trim(pics[ik]), 50, 48)
    icon.alpha_composite(ic, ((50 - ic.width) // 2, (48 - ic.height) // 2))
    icon.save(os.path.join(out, 'icon.png')); layout['icon'] = [0, 0]
    # standing art: bottom-aligned, centred in the box
    por = trim(pics[pk])
    x0, y0, x1, y1 = BOX_PORTRAIT
    p = fit(por, min(165, x1 - x0 + 12), y1 - y0)
    p.save(os.path.join(out, 'portrait.png'))
    layout['portrait'] = [round(x0 + (x1 - x0 - p.width) / 2, 2), y1 - p.height]
    # versus banner: the wide strip, opaque
    ban = Image.new('RGBA', (510, 85), (16, 12, 18, 255))
    ban.alpha_composite(cover(pics[sk], 510, 85, 0.35))
    ban.save(os.path.join(out, 'banner.png')); layout['banner'] = [0, 0]
    # cut-in face: head and shoulders of the standing art
    fb = opt('--face-box')
    if fb:
        face = por.crop(tuple(int(v) for v in fb.split(',')))
    else:
        face = por.crop((0, 0, por.width, max(1, por.height // 3)))
    x0, y0, x1, y1 = BOX_FACE1
    f1 = fit(trim(face), x1 - x0, y1 - y0)
    f1.save(os.path.join(out, 'face1.png'))
    layout['face1'] = [round(x0 + (x1 - x0 - f1.width) / 2, 2), round(y0 + (y1 - y0 - f1.height) / 2, 2)]
    # cut-in eyes panel: the second strip
    w, h, fx, fy = FACE2
    f2 = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    f2.alpha_composite(cover(pics[s2], w, h, 0.4))
    f2.save(os.path.join(out, 'face2.png')); layout['face2'] = [fx, fy]
    json.dump(layout, open(os.path.join(out, 'layout.json'), 'w'))
    # preview
    ims = [Image.open(os.path.join(out, f + '.png')) for f in ('icon', 'portrait', 'banner', 'face1', 'face2')]
    pv = Image.new('RGBA', (sum(i.width for i in ims) + 50, max(i.height for i in ims)), (96, 112, 140, 255))
    x = 0
    for i in ims:
        pv.alpha_composite(i.convert('RGBA'), (x, 0)); x += i.width + 10
    pv.save(os.path.join(out, 'preview.png'))
    print(name, 'ui from', pk, sk, s2, ik, '->', out)


if __name__ == '__main__':
    main()
