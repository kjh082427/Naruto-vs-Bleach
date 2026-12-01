#!/usr/bin/env python3
"""Where Shanks' feet are in every Kenpachi bitmap (game/fighter/jianba.swf, animation sprite 514).

Run:  python3 work/shanks/model/anchors.py      -> work/shanks/model/anchors.json
For each bitmap id used by the animation: the fighter origin (between the feet on the floor; the animation sprite sits
at (-0.65, -23.9) in the fighter) in that bitmap's own pixel coordinates, the x scale sign (a mirrored placement), and
the frames / labels that show it. Bitmaps shown inside nested sprites (the stand sheet, bitmap 6 in sprite 11) are
followed down (every frame of the nested sprite). Also the bounding box of Kenpachi's figure relative to the origin (opaque pixels that are
not slash-trail white), as a guide for how far a pose reaches.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from swfdisplay import display_lists  # noqa: E402
from swfpatch import Swf  # noqa: E402
import fighter_builder as fb  # noqa: E402

SRC = os.path.join(ROOT, 'game/fighter/jianba.swf')
FORM = 514
ORIGIN = (0.65, 23.9)  # fighter origin in sprite 514 coordinates
BASE = os.path.join(ROOT, 'work/shanks/base/jianba')
LABELS = json.load(open(os.path.join(ROOT, 'work/shanks/label_map.json')))['labels']


def inv_apply(m, p):
    a, b, c, d, tx, ty = m
    x, y = p[0] - tx, p[1] - ty
    det = a * d - b * c
    return ((d * x - c * y) / det, (-b * x + a * y) / det)


def compose(m1, m2):  # m1 after m2 (child in parent)
    a1, b1, c1, d1, tx1, ty1 = m1
    a2, b2, c2, d2, tx2, ty2 = m2
    return (a1 * a2 + c1 * b2, b1 * a2 + d1 * b2, a1 * c2 + c1 * d2, b1 * c2 + d1 * d2,
            a1 * tx2 + c1 * ty2 + tx1, b1 * tx2 + d1 * ty2 + ty1)


def bitmap_fill_any(tag):
    """(bitmap id, matrix) of the first bitmap fill in the shape's initial fill style array (solid / gradient fills
    before it are skipped), or None."""
    from swfnames import Bits
    from swfdisplay import read_matrix
    import struct
    body = tag.body
    q = 2 + (5 + 4 * (body[2] >> 3) + 7) // 8
    if tag.type == 83:
        q += (5 + 4 * (body[q] >> 3) + 7) // 8 + 1
    count = body[q]; q += 1
    if count == 0xFF:
        count = struct.unpack_from('<H', body, q)[0]; q += 2
    rgba = tag.type in (32, 83)
    for _ in range(count):
        ft = body[q]
        if ft == 0x00:
            q += 1 + (4 if rgba else 3)
        elif 0x40 <= ft <= 0x43:
            bid = struct.unpack_from('<H', body, q + 1)[0]
            if bid != 0xFFFF:
                return bid, read_matrix(Bits(body, q + 3))[1]
            q, _ = read_matrix(Bits(body, q + 3))
        else:
            return None  # gradients: not in these bitmap shapes
    return None


def label_of(frame):
    for lab, v in LABELS.items():
        if v['frames'][0] <= frame <= v['frames'][1]:
            return lab
    return '?'


def main():
    swf = Swf.load(SRC)
    lists = display_lists(SRC)
    fills = {}
    for t in swf.walk():
        tag = t[-1] if isinstance(t, tuple) else t
        if tag.type in (2, 22, 32, 83):
            f = bitmap_fill_any(tag)
            if f:
                fills[tag.char_id] = f
    out = {}

    from swfbounds import read_rect
    rects = {}
    for t in swf.walk():
        tag = t[-1]
        if tag.type in (2, 22, 32, 83) and tag.char_id in fills:
            rects[tag.char_id] = read_rect(tag.body, 2)

    def visit(char, m, frame):
        if char in fills:
            bid, fm = fills[char]
            sx, sy = fm[0] / 20, fm[3] / 20
            px, py = inv_apply(m, ORIGIN)
            bx, by = (px - fm[4]) / sx, (py - fm[5]) / sy
            e = out.setdefault(bid, {'uses': [], 'windows': {}})
            e['uses'].append({'frame': frame, 'label': label_of(frame), 'origin': [round(bx, 2), round(by, 2)],
                              'flip': m[0] < 0, 'scale': [round(m[0], 3), round(m[3], 3)]})
            x0, y0, x1, y1 = rects[char]  # part of the bitmap this shape shows (a sheet frame), bitmap px
            e['windows'][char] = [round((x0 - fm[4]) / sx, 2), round((y0 - fm[5]) / sy, 2),
                                  round((x1 - fm[4]) / sx, 2), round((y1 - fm[5]) / sy, 2), round(bx, 2), round(by, 2)]
        elif char in lists:  # nested sprite (the stand sheet, the walk cycle ...): all of its frames
            for fr, st in enumerate(lists[char]):
                for o in st.values():
                    visit(o['char'], compose(m, o['m']), frame)

    for f, st in enumerate(lists[FORM]):
        for o in st.values():
            if o.get('name'):  # named clips are hit boxes / AI areas
                continue
            visit(o['char'], o['m'], f + 1)
    for bid, e in out.items():
        u0 = e['uses'][0]
        e['origin'], e['flip'] = u0['origin'], u0['flip']
        e['labels'] = sorted({u['label'] for u in e['uses']})
        e['frames'] = [u['frame'] for u in e['uses']]
        spread = max(abs(u['origin'][0] - u0['origin'][0]) + abs(u['origin'][1] - u0['origin'][1]) for u in e['uses'])
        e['origin_spread'] = round(spread, 2)  # >0: the same bitmap sits at different offsets in different frames
        p = os.path.join(BASE, f'{bid}.png')
        if os.path.exists(p):
            a = np.asarray(Image.open(p).convert('RGBA')).astype(int)
            body = (a[..., 3] > 40) & ~((a[..., 0] > 200) & (a[..., 1] > 200) & (a[..., 2] > 200))
            ys, xs = np.nonzero(body)
            e['size'] = [a.shape[1], a.shape[0]]
            if len(xs):
                ox, oy = e['origin']
                e['body_box'] = [round(xs.min() - ox, 1), round(ys.min() - oy, 1), round(xs.max() - ox, 1), round(ys.max() - oy, 1)]
        del e['uses']
        # a sheet: several shapes each showing their own part of the bitmap, each with its own feet origin
        wins = sorted(e.pop('windows').values())
        w0, h0 = e.get('size', [0, 0])
        if len(wins) > 1 and any(w[2] - w[0] < w0 - 1 for w in wins):
            e['sheet'] = [{'x': [w[0], w[2]], 'origin': [w[4], w[5]]} for w in wins]
    json.dump({str(k): out[k] for k in sorted(out)}, open(os.path.join(HERE, 'anchors.json'), 'w'), indent=1)
    print(len(out), 'bitmaps;', sum(1 for e in out.values() if e['origin_spread'] > 0.5), 'with several offsets')


if __name__ == '__main__':
    main()
