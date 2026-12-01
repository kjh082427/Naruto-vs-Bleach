#!/usr/bin/env python3
"""Draw every Shanks character bitmap from the new model (rig.py + poses.py) into work/shanks/sprites/<id>.png.

Run:  python3 work/shanks/model/build_sprites.py [--ids 139,141 ...] [--sheet out.png]
For each character / combined bitmap of Kenpachi (game/fighter/jianba.swf): the figures of poses.poses_for(id) are
drawn at 2x with their feet on the bitmap's fighter origin (anchors.json); combined bitmaps keep their slash trail
(the trail pixels of the previous Haki-coloured sprite, saved once in model/trails/<id>.png by --save-trails, under
the figure). The canvas grows where the figure leaves Kenpachi's bitmap rectangle: pads in sprites_pad.json
([left, top, right, bottom] in original pixels; the build keeps original pixel positions, tools/fighter_builder.py
apply_padding). Effect-only bitmaps are not touched.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import poses  # noqa: E402
import rig  # noqa: E402

BASE = os.path.join(WORK, 'base/jianba')
SPRITES = os.path.join(WORK, 'sprites')
TRAILS = os.path.join(HERE, 'trails')
PADS = os.path.join(WORK, 'sprites_pad.json')
K = rig.OUT


def save_trails():
    """Keep the slash trails of the current (Haki-coloured) combined sprites before they are redrawn: trail pixels of
    Kenpachi's bitmap (render_sprites.classify), grown by 1 px, cut out of the 2x sprite."""
    sys.path.insert(0, WORK)
    import render_sprites as rs
    pads = json.load(open(PADS))
    os.makedirs(TRAILS, exist_ok=True)
    n = 0
    for bid in poses.character_ids():
        if poses.REPORT[str(bid)]['kind'] != 'combined':
            continue
        a = np.asarray(Image.open(os.path.join(BASE, f'{bid}.png')).convert('RGBA'))
        tm = rs.classify(a, bid)['trail']
        tm = rs.dilate(tm, 1)
        l, t, r, b = pads.get(str(bid), (0, 0, 0, 0))
        old = Image.open(os.path.join(SPRITES, f'{bid}.png')).convert('RGBA')
        k = old.width / (a.shape[1] + l + r)
        m = np.zeros((old.height, old.width), bool)
        big = np.kron(tm, np.ones((int(k), int(k)), bool))
        m[int(t * k):int(t * k) + big.shape[0], int(l * k):int(l * k) + big.shape[1]] = big
        o = np.asarray(old).copy()
        o[~m] = 0
        Image.fromarray(o, 'RGBA').save(os.path.join(TRAILS, f'{bid}.png'))
        json.dump({'pad': [l, t, r, b], 'k': k}, open(os.path.join(TRAILS, f'{bid}.json'), 'w'))
        n += 1
    print('saved', n, 'trails')


def render_bitmap(bid):
    """-> (2x RGBA canvas, pads [l, t, r, b] in original px)"""
    w0, h0 = Image.open(os.path.join(BASE, f'{bid}.png')).size
    ox, oy = poses.ANCHORS[str(bid)]['origin']
    figs = []
    poses_list = poses.poses_for(bid)
    for pose, mirror in poses_list:
        rx, ry = pose.get('root', (0.0, 0.0))
        im, (px, py) = rig.render(pose, box=(int(rx) - 45, int(min(0, ry)) - 85, int(rx) + 65, 8))
        if mirror:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
            px = im.width - px
        bb = im.getbbox()
        figs.append((im, px, py, bb))
    trail = None
    tj = os.path.join(TRAILS, f'{bid}.json')
    if os.path.exists(tj):
        info = json.load(open(tj))
        trail = (Image.open(os.path.join(TRAILS, f'{bid}.png')), info['pad'], info['k'])
    # extent in original px around the bitmap rectangle
    x0, y0, x1, y1 = 0.0, 0.0, float(w0), float(h0)
    for im, px, py, bb in figs:
        if bb:
            x0 = min(x0, ox + (bb[0] - px) / K)
            y0 = min(y0, oy + (bb[1] - py) / K)
            x1 = max(x1, ox + (bb[2] - px) / K)
            y1 = max(y1, oy + (bb[3] - py) / K)
    l, t = math.ceil(-x0), math.ceil(-y0)
    r, b = math.ceil(x1 - w0), math.ceil(y1 - h0)
    if trail:
        tl, tt, tr, tb = trail[1]
        l, t, r, b = max(l, tl), max(t, tt), max(r, tr), max(b, tb)
    W, H = int((w0 + l + r) * K), int((h0 + t + b) * K)
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if trail:
        tim, (tl, tt, _, _), tk = trail
        if tk != K:
            tim = tim.resize((round(tim.width * K / tk), round(tim.height * K / tk)), Image.NEAREST)
        canvas.alpha_composite(tim, (int((l - tl) * K), int((t - tt) * K)))
    sheet = bid in poses.SHEETS
    for i, (im, px, py, bb) in enumerate(figs):
        x, y = int(round((ox + l) * K - px)), int(round((oy + t) * K - py))
        if sheet:  # each frame only inside its own window (that part of the bitmap is what the game shows)
            fx = poses_list[i][0].get('root', (0.0, 0.0))[0]
            (w0x, w1x), _ = poses.sheet_slot(bid, ox + fx)
            layer = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
            layer.alpha_composite(im, (x, y))
            mask = Image.new('L', canvas.size, 0)
            ImageDraw.Draw(mask).rectangle([int((l + w0x) * K), 0, int((l + w1x) * K) - 1, canvas.height], fill=255)
            canvas.paste(layer, (0, 0), Image.composite(layer.getchannel('A'), Image.new('L', canvas.size, 0), mask))
        else:
            canvas.alpha_composite(im, (x, y))
    return canvas, [l, t, r, b]


def main():
    args = sys.argv[1:]
    if '--save-trails' in args:
        save_trails()
        return
    ids = poses.character_ids()
    if '--ids' in args:
        ids = [int(x) for x in args[args.index('--ids') + 1].split(',')]
    sheet = args[args.index('--sheet') + 1] if '--sheet' in args else None
    out = args[args.index('--out') + 1] if '--out' in args else SPRITES
    os.makedirs(out, exist_ok=True)
    pads = json.load(open(PADS)) if out == SPRITES else {}
    done = []
    for bid in ids:
        canvas, pad = render_bitmap(bid)
        canvas.save(os.path.join(out, f'{bid}.png'))
        if pad != [0, 0, 0, 0]:
            pads[str(bid)] = pad
        else:
            pads.pop(str(bid), None)
        done.append((bid, canvas, pad))
    if out == SPRITES:
        json.dump({k: pads[k] for k in sorted(pads, key=int)}, open(PADS, 'w'))
    print('drew', len(done), 'bitmaps ->', out)
    if sheet:
        contact_sheet(done, sheet)


def contact_sheet(done, path):
    """Kenpachi | new (shown at game size x2), one row per bitmap"""
    rows = []
    for bid, canvas, (l, t, r, b) in done:
        ken = Image.open(os.path.join(BASE, f'{bid}.png')).convert('RGBA')
        k2 = ken.resize((ken.width * 2, ken.height * 2), Image.NEAREST)
        rows.append((bid, k2, canvas, int(l * 2), int(t * 2)))
    cols = 4
    cw = max(k.width + c.width for _, k, c, _, _ in rows) + 30
    ch = max(max(k.height, c.height) for _, k, c, _, _ in rows) + 20
    sh = Image.new('RGBA', (cw * cols, ch * math.ceil(len(rows) / cols)), (96, 112, 140, 255))
    d = ImageDraw.Draw(sh)
    for i, (bid, k2, c, lpx, tpx) in enumerate(rows):
        x, y = (i % cols) * cw, (i // cols) * ch
        d.text((x + 2, y + 2), str(bid), fill=(255, 255, 0, 255))
        sh.alpha_composite(k2, (x + 4, y + 14 + tpx))
        sh.alpha_composite(c, (x + 10 + k2.width, y + 14))
    sh.save(path)
    print('sheet', path)


if __name__ == '__main__':
    main()
