#!/usr/bin/env python3
"""3인 대전 select-screen cursor label "Player3" (green), made from the game's red "Player2" label (bitmap 1474).

Run:   python3 work/design/render_p3_cursor.py      (reads game/game.swf, Pillow + numpy)
Out:   work/design/out/cursor_player3.png  78x38 RGBA (tools/build.py adds it as the player3 cursor; not a
       numbered file, so the bitmap-replacement step leaves it alone)
How:   red <-> green channels swapped (red glow -> green, pink-white letters -> pale green), the "2" (x >= 58) erased,
       a Lato Semibold Italic "3" drawn in its place with the same kind of glow.
"""
import io
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from swfpatch import Swf  # noqa: E402

FONT = '/usr/share/fonts/truetype/lato/Lato-SemiboldItalic.ttf'
DIGIT_BOX = (58, 13, 24)  # left x, top / bottom row of the letters (cap height of "Player2")


def jpeg3(swf, cid):
    _, _, t = swf.find_define(cid)
    off = struct.unpack_from('<I', t.body, 2)[0]
    im = Image.open(io.BytesIO(t.body[6:6 + off])).convert('RGB')
    im.putalpha(Image.frombytes('L', im.size, zlib.decompress(t.body[6 + off:])))
    return im


def main():
    src = np.asarray(jpeg3(Swf.load(str(ROOT / 'game/game.swf')), 1474)).copy()
    g = src.copy()
    g[..., 0], g[..., 1] = src[..., 1], src[..., 0]
    g[:, DIGIT_BOX[0]:, :] = 0
    im = Image.fromarray(g.astype('uint8'), 'RGBA')
    left, top, bottom = DIGIT_BOX
    size = 8
    while True:  # digit as tall as the letters
        f = ImageFont.truetype(FONT, size + 1)
        b = f.getbbox('3')
        if b[3] - b[1] > bottom - top:
            break
        size += 1
    f = ImageFont.truetype(FONT, size)
    b = f.getbbox('3')
    m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).text((left - b[0], top - b[1]), '3', font=f, fill=255)
    glow = m.filter(ImageFilter.GaussianBlur(2.0)).point(lambda v: min(255, int(v * 2.4)))
    gl = Image.new('RGBA', im.size, (40, 225, 60, 0))
    gl.putalpha(glow)
    core = Image.new('RGBA', im.size, (225, 255, 225, 0))
    core.putalpha(m)
    out = Image.alpha_composite(Image.alpha_composite(im, gl), core)
    path = ROOT / 'work/design/out/cursor_player3.png'
    out.save(path)
    print(path.relative_to(ROOT), out.size)


if __name__ == '__main__':
    main()
