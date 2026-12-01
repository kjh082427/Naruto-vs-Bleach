#!/usr/bin/env python3
"""MUGEN sprites on a BVN base fighter: the shared tooling of the One Piece fighters made this way (Shanks was the
first, work/shanks/mugen/build.py; Akainu, Aokiji, Kizaru, Marco, Blackbeard use this file).

The base fighter keeps its moves, timing, hit boxes and effects (tools/<name>.py builds the SWF with
fighter_builder.py); every character bitmap of its animation sprite is replaced by a MUGEN frame drawn with the MUGEN
axis (between the feet) on the base bitmap's feet origin. Sprites by Team One Piece OS, "One Piece Fighting Adventure"
(open source, credit asked: README).

  python3 tools/mugen_fighter.py prep    <name> <game/fighter/base.swf> <form sprite id>
        work/<name>/{label_map.json, shape_bitmaps.json, base/<id>.png, anchors.json}
  python3 tools/mugen_fighter.py extract <name> <MUGEN char dir>       -> work/<name>/mugen_png/ (git-ignored)
  python3 tools/mugen_fighter.py sheets  <name>                         -> work/<name>/sheets/*.png (for the mapping)
  python3 tools/mugen_fighter.py build   <name> [--ids 1,2] [--out DIR] [--board board.png]
        work/<name>/map.json -> work/<name>/sprites/<id>.png (2x) + sprites_pad.json

map.json
  "bitmaps": {"<base bitmap id>": ["<group>_<index>", ...]}      one MUGEN frame per figure (a sheet bitmap: one per
             or {"mugen": [...], "dx": 0, "dy": 0, "size": 1.0}  window, left to right); dx/dy in game px (+x = the
                                                                  way he faces), size scales this frame only,
                                                                  "fill": [r, g, b] draws him as a flat silhouette
                                                                  effect frames: "at": [x, y] puts the MUGEN axis on
                                                                  that base-bitmap px (not on the fighter origin),
                                                                  "glow": k fades dark pixels (MUGEN additive art:
                                                                  alpha x brightness x k)
  "size": 1.0                     MUGEN px -> game px for every frame (1.0 = MUGEN pixel size, like Shanks)
  "keep_fx": [ids]                body bitmaps with baked-in effects: the base character is cut out (strip_figure), the
                                  effects stay under the new figure, which stands where he stood ("erase": [[x0, y0,
                                  x1, y1]] in an entry clears more, "follow": false keeps the fighter origin)
  "blank": [ids]                  base bitmaps to make fully transparent (base-character pieces not worth a frame)
  "recolor": [{"ids": [...], "ramp": [[r,g,b], [r,g,b], ...]}]  effect bitmaps recoloured by luminance along the ramp
                                  (dark -> light), alpha kept; "ids": "effects" = every base bitmap not in "bitmaps" or
                                  "blank"
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
K = 2  # output px per base bitmap px


def wdir(name, *p):
    return os.path.join(ROOT, 'work', name, *p)


# --- prep -------------------------------------------------------------------------------------------------------------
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


def prep(name, swf_path, form):
    from swfdisplay import display_lists
    from swfpatch import Swf
    from swfbounds import read_rect
    sys.path.insert(0, os.path.join(ROOT, 'work/shanks/model'))
    from anchors import bitmap_fill_any  # noqa: E402 (shape -> first bitmap fill)
    out_dir = wdir(name)
    os.makedirs(out_dir, exist_ok=True)
    subprocess.run([sys.executable, os.path.join(ROOT, 'tools/label_map.py'), swf_path, str(form), out_dir], check=True)
    base = os.path.join(out_dir, 'base')
    subprocess.run(['java', '-jar', os.path.join(ROOT, 'tools/ffdec/ffdec.jar'), '-export', 'image', base, swf_path],
                   capture_output=True, check=True)
    labels = json.load(open(os.path.join(out_dir, 'label_map.json')))['labels']
    lists = display_lists(swf_path)
    root = [o['m'] for st in lists[0][:1] for o in st.values() if o['char'] == form]
    rm = root[0] if root else (1, 0, 0, 1, 0, 0)  # the form inside the fighter
    origin = inv_apply(rm, (0, 0))                # fighter origin (feet) in form coordinates
    swf = Swf.load(swf_path)
    fills, rects = {}, {}
    for t in swf.walk():
        tag = t[-1] if isinstance(t, tuple) else t
        if tag.type in (2, 22, 32, 83):
            f = bitmap_fill_any(tag)
            if f:
                fills[tag.char_id] = f
                rects[tag.char_id] = read_rect(tag.body, 2)

    def label_of(frame):
        for lab, v in labels.items():
            if v['frames'][0] <= frame <= v['frames'][1]:
                return lab
        return '?'

    out = {}

    def visit(char, m, frame, depth=0):
        if char in fills:
            bid, fm = fills[char]
            tot = compose(m, (fm[0] / 20, fm[1] / 20, fm[2] / 20, fm[3] / 20, fm[4], fm[5]))  # bitmap px -> form
            det = tot[0] * tot[3] - tot[1] * tot[2]
            if abs(det) < 1e-9:
                return
            bx, by = inv_apply(tot, origin)
            flip = det < 0
            rot = math.degrees(math.atan2(tot[1], tot[0] if not flip else -tot[0]))  # screen rotation of the bitmap
            e = out.setdefault(bid, {'uses': [], 'windows': {}})
            e['uses'].append({'frame': frame, 'label': label_of(frame), 'origin': [round(bx, 2), round(by, 2)],
                              'flip': flip, 'rot': round(rot, 1), 'depth': depth,
                              'scale': round(math.sqrt(abs(det)) * math.hypot(rm[0], rm[1]), 4)})
            x0, y0, x1, y1 = rects[char]
            wx0, _ = inv_apply(tot, (x0, y0))
            wx1, _ = inv_apply(tot, (x1, y1))
            e['windows'][char] = [round(min(wx0, wx1), 2), round(max(wx0, wx1), 2), round(bx, 2), round(by, 2)]
        elif char in lists:
            for st in lists[char]:
                for o in st.values():
                    visit(o['char'], compose(m, o['m']), frame, depth)

    for f, st in enumerate(lists[form]):
        for dep, o in st.items():
            if o.get('name'):  # named clips: hit boxes, AI areas, sub-fighters
                continue
            visit(o['char'], o['m'], f + 1, dep)
    for bid, e in out.items():
        u0 = e['uses'][0]
        e['origin'], e['flip'], e['scale'], e['rot'] = u0['origin'], u0['flip'], u0['scale'], u0['rot']
        e['labels'] = sorted({u['label'] for u in e['uses']})
        e['depths'] = sorted({u['depth'] for u in e['uses']})
        e['first'] = min(u['frame'] for u in e['uses'])
        e['first_label'] = label_of(e['first'])
        e['frames'] = sorted({u['frame'] for u in e['uses']})
        e['origin_spread'] = round(max(abs(u['origin'][0] - u0['origin'][0]) + abs(u['origin'][1] - u0['origin'][1])
                                       for u in e['uses']), 2)
        p = os.path.join(base, f'{bid}.png')
        if os.path.exists(p):
            e['size'] = list(Image.open(p).size)
        del e['uses']
        wins = sorted(e.pop('windows').values())
        w0 = e.get('size', [0, 0])[0]
        if len(wins) > 1 and any(w[1] - w[0] < w0 - 1 for w in wins):
            e['sheet'] = [{'x': [w[0], w[1]], 'origin': [w[2], w[3]]} for w in wins]
    json.dump({str(k): out[k] for k in sorted(out)}, open(os.path.join(out_dir, 'anchors.json'), 'w'), indent=1)
    print(f'{name}: {len(out)} bitmaps in form {form} (origin {origin[0]:.2f},{origin[1]:.2f}; form scale {rm[0]:.3f})')


# --- extract ------------------------------------------------------------------------------------------------------------
def extract(name, char_dir):
    fs = sorted(os.listdir(char_dir))
    sff = [f for f in fs if f.lower().endswith('.sff') and 'ending' not in f.lower()]
    sff.sort(key=lambda f: (f.lower() != os.path.basename(char_dir.rstrip('/')).lower() + '.sff', f))
    act = [f for f in fs if f.lower().endswith('01.act')] or [f for f in fs if f.lower().endswith('.act')]
    cmd = [sys.executable, '-I', os.path.join(ROOT, 'tools/mugen_sff.py'), os.path.join(char_dir, sff[0]),
           wdir(name, 'mugen_png')] + ([os.path.join(char_dir, act[0])] if act else [])
    subprocess.run(cmd, check=True)
    air = [f for f in fs if f.lower().endswith('.air')]
    air.sort(key=lambda f: (f.lower() != sff[0].lower()[:-4] + '.air', f))
    if air:
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        from mugen_sff import read_air
        acts = read_air(os.path.join(char_dir, air[0]))
        json.dump({str(k): [f"{f['group']}_{f['index']}" for f in v] for k, v in sorted(acts.items())},
                  open(wdir(name, 'mugen_air.json'), 'w'), indent=0)


# --- sheets ---------------------------------------------------------------------------------------------------------------
def _sheet(items, path, width=1900, maxw=320):
    rows, row, x = [], [], 0
    for lab, im in items:
        if im.width > maxw:
            im = im.resize((maxw, max(1, im.height * maxw // im.width)))
        w = max(im.width, 46)
        if x + w > width and row:
            rows.append(row); row, x = [], 0
        row.append((lab, im)); x += w + 6
    if row:
        rows.append(row)
    H = sum(max(i.height for _, i in r) + 12 for r in rows)
    sh = Image.new('RGBA', (width, max(H, 1)), (96, 112, 140, 255))
    d = ImageDraw.Draw(sh)
    y = 0
    for r in rows:
        x = 0
        for lab, im in r:
            sh.alpha_composite(im, (x, y + 12)); d.text((x, y), lab, fill=(255, 255, 0, 255)); x += max(im.width, 46) + 6
        y += max(i.height for _, i in r) + 12
    sh.save(path)
    return path


def sheets(name):
    od = wdir(name, 'sheets')
    os.makedirs(od, exist_ok=True)
    anc = json.load(open(wdir(name, 'anchors.json')))
    by_label = {}
    for bid, e in anc.items():
        by_label.setdefault(e['labels'][0], []).append(int(bid))
    items = []
    for lab in sorted(by_label, key=lambda l: min(anc[str(b)]['frames'][0] for b in by_label[l])):
        for b in sorted(by_label[lab]):
            items.append((f'{b} {lab}', Image.open(wdir(name, 'base', f'{b}.png')).convert('RGBA')))
    out = [_sheet(items[i:i + 90], os.path.join(od, f'base_{i // 90}.png')) for i in range(0, len(items), 90)]
    ax = json.load(open(wdir(name, 'mugen_png', 'axes.json')))
    names = sorted((k for k in ax if int(k.split('_')[0]) < 7000), key=lambda k: tuple(map(int, k.split('_'))))
    m = [(n, Image.open(wdir(name, 'mugen_png', n + '.png')).convert('RGBA')) for n in names]
    out += [_sheet(m[i:i + 110], os.path.join(od, f'mugen_{i // 110}.png')) for i in range(0, len(m), 110)]
    air = wdir(name, 'mugen_air.json')
    if os.path.exists(air):  # one strip per MUGEN action (character actions < 5000), frames at half size
        acts = json.load(open(air))
        strips = []
        for a, seq in acts.items():
            if not 0 <= int(a) < 5000:
                continue
            fr = [n for i, n in enumerate(seq) if n in ax and n not in seq[:i]][:12]
            if not fr:
                continue
            ims = [Image.open(wdir(name, 'mugen_png', n + '.png')).convert('RGBA') for n in fr]
            ims = [i.resize((max(1, i.width // 2), max(1, i.height // 2)), Image.NEAREST) for i in ims]
            st = Image.new('RGBA', (sum(i.width + 2 for i in ims), max(i.height for i in ims)), (0, 0, 0, 0))
            x = 0
            for i in ims:
                st.alpha_composite(i, (x, st.height - i.height)); x += i.width + 2
            strips.append((f'A{a} ({len(seq)})', st))
        out += [_sheet(strips[i:i + 60], os.path.join(od, f'actions_{i // 60}.png'), maxw=900)
                for i in range(0, len(strips), 60)]
    print('\n'.join(out))


# --- build ----------------------------------------------------------------------------------------------------------------
def _entry(v):
    return v if isinstance(v, dict) else {'mugen': v}


def rotate_about(im, p, deg):
    """rotate im by deg (counter-clockwise on screen, PIL convention) with expand; -> (image, where point p went)"""
    out = im.rotate(deg, resample=Image.NEAREST, expand=True)
    t = math.radians(deg)
    x, y = p[0] - im.width / 2, p[1] - im.height / 2
    return out, (out.width / 2 + x * math.cos(t) + y * math.sin(t), out.height / 2 - x * math.sin(t) + y * math.cos(t))


def fixed_size_ids(name, src_swf):
    """bitmaps whose shape is not a plain 1:1 bitmap rectangle (fighter_builder cannot pad or rescale them): they keep
    the original size at 1x"""
    from fighter_builder import bitmap_fill
    from swfbounds import read_rect
    from swfpatch import Swf
    swf = Swf.load(src_swf)
    out = set()
    for shape, bmps in json.load(open(wdir(name, 'shape_bitmaps.json'))).items():
        for bid in bmps:
            p = wdir(name, 'base', f'{bid}.png')
            if not os.path.exists(p):
                continue
            _, _, tag = swf.find_define(int(shape))
            fill = bitmap_fill(tag)
            if fill and fill[0] == bid:
                continue
            w0, h0 = Image.open(p).size
            x0, y0, x1, y1 = read_rect(tag.body, 2)
            if (round(x1 - x0), round(y1 - y0)) != (w0, h0):
                out.add(bid)
    return out


_PALETTE = {}


def figure_palette(name, anc):
    """the base character's colours: every colour of his stand bitmaps (first label of frame 1), as 0xRRGGBB ints"""
    if name not in _PALETTE:
        lab = next(e['first_label'] for e in anc.values() if 1 in e['frames'])
        cols = set()
        for bid, e in anc.items():
            if e['first_label'] == lab and 'size' in e:
                a = np.asarray(Image.open(wdir(name, 'base', f'{bid}.png')).convert('RGBA')).astype(np.int64)
                cols |= set(np.unique((a[..., 0] << 16 | a[..., 1] << 8 | a[..., 2])[a[..., 3] > 0]).tolist())
        _PALETTE[name] = np.array(sorted(cols))
    return _PALETTE[name]


def strip_figure(img, palette, erase=()):
    """base bitmap with the base character cut out, its baked-in effects kept:
    - the biggest blob of character pixels (dark non-blue clothes / outline, skin) -> that box (padded for hair) made
      transparent but for ice-blue pixels (the new figure is drawn over it);
    - elsewhere every pixel of his palette (sword, chain, cloth ends), near-white ones only next to a darker one (white
      is shared with the effects' highlights);
    - every "erase" box [x0, y0, x1, y1] (bitmap px).  -> (image, box or None)"""
    from scipy import ndimage
    a = np.asarray(img.convert('RGBA')).copy()
    r, g, b, al = (a[..., i].astype(int) for i in range(4))
    mx = np.maximum(np.maximum(r, g), b)
    char = (al > 100) & (((mx < 90) & (b - r < 30)) | ((r > 140) & (r - b > 50) & (g > 80)))
    pal = (al > 0) & np.isin(r << 16 | g << 8 | b, palette)
    core = pal & (np.minimum(np.minimum(r, g), b) < 240)
    clear = core | (pal & ndimage.binary_dilation(core, iterations=2))
    lab, n = ndimage.label(ndimage.binary_dilation(char, iterations=5))
    box = None
    if n:
        sizes = ndimage.sum(char, lab, range(1, n + 1))
        ys, xs = np.nonzero(char & (lab == 1 + int(np.argmax(sizes))))
        box = [max(0, xs.min() - 6), max(0, ys.min() - 12), xs.max() + 7, ys.max() + 3]
        icy = (b - r >= 25) & (b > 120)
        inbox = np.zeros_like(char)
        inbox[box[1]:box[3], box[0]:box[2]] = True
        clear |= inbox & ~icy
    a[clear, 3] = 0
    for x0, y0, x1, y1 in erase:
        a[max(0, y0):y1, max(0, x0):x1, 3] = 0
    return Image.fromarray(a, 'RGBA'), box


def render_bitmap(name, bid, entry, anc, ax, size, fixed=False):
    """-> (canvas at K x (w0 + l + r) by K x (h0 + t + b), pads [l, t, r, b] in base px)
    entry "keep_fx": the base bitmap's effects stay under the new figure (strip_figure), which stands where the base
    character stood in the bitmap (bottom centre of its box) instead of on the fighter origin"""
    e = anc[str(bid)]
    w0, h0 = e['size']
    scale, flip = e['scale'], e['flip']
    under = None
    if 'sheet' in e:
        slots = [(s['x'], s['origin']) for s in e['sheet']]
    else:
        slots = [(None, e['origin'])] * len(entry['mugen'])
        if entry.get('keep_fx'):
            under, box = strip_figure(Image.open(wdir(name, 'base', f'{bid}.png')), figure_palette(name, anc),
                                      entry.get('erase', ()))
            if box and entry.get('follow', True):
                slots = [(None, ((box[0] + box[2]) / 2, box[3] - 3))] * len(entry['mugen'])
    if 'at' in entry:  # effect frames: axis on this point of the base bitmap (base px), not on the fighter origin
        slots = [(None, tuple(entry['at']))] * len(entry['mugen'])
    k = K / scale * size * entry.get('size', 1.0)  # canvas px per MUGEN px (MUGEN px = game px x size)
    figs = []
    for n, (win, (ox, oy)) in zip(entry['mugen'], slots):
        im = Image.open(wdir(name, 'mugen_png', n + '.png')).convert('RGBA')
        axx, axy = ax[n]
        if entry.get('glow'):  # MUGEN additive effect: dark pixels fade out (alpha from brightness x glow)
            a = np.asarray(im).copy()
            br = a[..., :3].max(axis=-1).astype(float) / 255 * entry['glow']
            a[..., 3] = (a[..., 3] * np.clip(br, 0, 1)).astype(np.uint8)
            im = Image.fromarray(a, 'RGBA')
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.NEAREST)
        if entry.get('fill'):  # one flat colour (a flash silhouette), alpha kept
            im = Image.merge('RGBA', [Image.new('L', im.size, c) for c in entry['fill']] + [im.getchannel('A')])
        px, py = axx * k, axy * k
        if flip:  # the base shows this bitmap mirrored: draw him mirrored so he faces the right way on screen
            im = im.transpose(Image.FLIP_LEFT_RIGHT); px = im.width - px
        if abs(e.get('rot', 0)) > 0.5:  # the base shows this bitmap rotated: counter-rotate so he stands upright
            im, (px, py) = rotate_about(im, (px, py), e['rot'])
        dx = entry.get('dx', 0) / scale * (-1 if flip else 1)
        dy = entry.get('dy', 0) / scale
        figs.append((im, ox + dx - px / K, oy + dy - py / K, win))  # figure top-left in base px
    x0, y0, x1, y1 = 0.0, 0.0, float(w0), float(h0)
    for im, fx, fy, _ in figs:
        x0, y0 = min(x0, fx), min(y0, fy)
        x1, y1 = max(x1, fx + im.width / K), max(y1, fy + im.height / K)
    l, t, r, b = math.ceil(-x0), math.ceil(-y0), math.ceil(x1 - w0), math.ceil(y1 - h0)
    if fixed:  # drawn at 2x like the others, then cut to the original rectangle and reduced to 1x
        big, pads = render_bitmap(name, bid, entry, anc, ax, size)
        l, t = pads[0], pads[1]
        big = big.crop((l * K, t * K, (l + w0) * K, (t + h0) * K))
        return big.resize((w0, h0), Image.NEAREST), [0, 0, 0, 0]
    canvas = Image.new('RGBA', (int((w0 + l + r) * K), int((h0 + t + b) * K)), (0, 0, 0, 0))
    if under is not None:
        canvas.alpha_composite(under.resize((w0 * K, h0 * K), Image.NEAREST), (l * K, t * K))
    for im, fx, fy, win in figs:
        pos = (int(round((fx + l) * K)), int(round((fy + t) * K)))
        if win is None:
            canvas.alpha_composite(im, pos)
        else:  # sheet: this frame only inside its own window
            layer = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
            layer.alpha_composite(im, pos)
            mask = Image.new('L', canvas.size, 0)
            ImageDraw.Draw(mask).rectangle([int((l + win[0]) * K), 0, int((l + win[1]) * K) - 1, canvas.height], fill=255)
            canvas.paste(layer, (0, 0), Image.composite(layer.getchannel('A'), Image.new('L', canvas.size, 0), mask))
    return canvas, [l, t, r, b]


def recolor(img, ramp):
    a = np.asarray(img.convert('RGBA')).astype(float)
    lum = (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]) / 255.0
    stops = np.asarray(ramp, float)
    pos = lum * (len(stops) - 1)
    i = np.clip(pos.astype(int), 0, len(stops) - 2)
    f = (pos - i)[..., None]
    rgb = stops[i] * (1 - f) + stops[i + 1] * f
    out = np.concatenate([rgb, a[..., 3:4]], axis=-1)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')


# standard MUGEN actions for the moves every BVN fighter has (map.json "actions" overrides / adds the attacks)
DEFAULT_ACTIONS = {
    '站立': 0, '走': 20, '瞬步': 100, '跳': {'action': 41, 'to': 3}, '落': {'action': 41, 'from': 3},
    '跳2': {'action': 42, 'to': 4}, '落2': {'action': 42, 'from': 3}, '落地': 47,
    '防御': 130, '防御2': 132, '防住': 150, '被打': [5000, 5010], '击飞': [5030, 5050], '击落地': [5100, 5110],
    '起身': 5120, '开场': [190, 191], '胜利': 181, '失败': 170, '招换': 181,
}


def body_ids(m, anc):
    """character bitmaps: placed at the body depth (default: the depth of the stand bitmap in frame 1)"""
    d = m.get('body_depth')
    if d is None:
        d = min(e['depths'][0] for e in anc.values() if 1 in e['frames'])
    return sorted(int(b) for b, e in anc.items() if d in e['depths'] and 'size' in e)


def automap(m, anc, ax, name):
    """"actions": {base label: MUGEN action | [action, ...] | {"action": a, "from": i, "to": j}} -> every body bitmap
    first shown in that label (frame order) gets a MUGEN frame of the action(s), spread evenly"""
    acts = dict(DEFAULT_ACTIONS, **m.get('actions', {}))
    air = json.load(open(wdir(name, 'mugen_air.json')))
    out = {}
    by_label = {}
    for b in body_ids(m, anc):
        by_label.setdefault(anc[str(b)]['first_label'], []).append(b)
    for lab, spec in acts.items():
        if not isinstance(spec, dict):
            spec = {'action': spec}
        a = spec['action'] if isinstance(spec['action'], list) else [spec['action']]
        seq = []
        for x in a:
            for n in air.get(str(x), [x] if isinstance(x, str) else []):
                if n in ax and (not seq or seq[-1] != n):
                    seq.append(n)
        seq = seq[spec.get('from', 0):spec.get('to', len(seq))]
        bids = sorted(by_label.get(lab, []), key=lambda b: (anc[str(b)]['first'], b))
        if not seq or not bids:
            continue
        for i, b in enumerate(bids):
            j = 0 if len(bids) == 1 else round(i * (len(seq) - 1) / (len(bids) - 1))
            if 'sheet' in anc[str(b)]:
                k = len(anc[str(b)]['sheet'])
                out[b] = {'mugen': [seq[min(len(seq) - 1, j + q)] for q in range(k)]}
            else:
                out[b] = {'mugen': [seq[j]]}
    return out


def build(name, ids=None, out=None, board=None):
    m = json.load(open(wdir(name, 'map.json')))
    anc = json.load(open(wdir(name, 'anchors.json')))
    ax = json.load(open(wdir(name, 'mugen_png', 'axes.json')))
    size = m.get('size', 1.0)
    blank = set(m.get('blank', []))
    bm = automap(m, anc, ax, name)
    bm.update({int(k): _entry(v) for k, v in m.get('bitmaps', {}).items()})
    for k in m.get('keep_fx', []):
        bm[int(k)] = dict(bm[int(k)], keep_fx=True)
    out = out or wdir(name, 'sprites')
    os.makedirs(out, exist_ok=True)
    pad_file = os.path.join(out, 'sprites_pad.json') if out != wdir(name, 'sprites') else wdir(name, 'sprites_pad.json')
    pads = json.load(open(pad_file)) if os.path.exists(pad_file) else {}
    rows = []
    src = m.get('src') or json.load(open(wdir(name, 'fighter.json'))).get('base')
    fixed = fixed_size_ids(name, os.path.join(ROOT, 'game/fighter', src)) if src else set()
    for bid, entry in sorted(bm.items()):
        if ids and bid not in ids:
            continue
        canvas, pad = render_bitmap(name, bid, entry, anc, ax, size, bid in fixed)
        canvas.save(os.path.join(out, f'{bid}.png'))
        if pad != [0, 0, 0, 0]:
            pads[str(bid)] = pad
        else:
            pads.pop(str(bid), None)
        rows.append((bid, canvas, pad))
    for bid in blank:
        if ids and bid not in ids:
            continue
        w0, h0 = anc[str(bid)]['size'] if str(bid) in anc else Image.open(wdir(name, 'base', f'{bid}.png')).size
        Image.new('RGBA', (w0, h0), (0, 0, 0, 0)).save(os.path.join(out, f'{bid}.png'))
        pads.pop(str(bid), None)
    for rc in m.get('recolor', []):
        rid = rc['ids']
        if rid == 'effects':
            body = set(body_ids(m, anc))
            rid = [int(b) for b in anc if int(b) not in bm and int(b) not in blank and int(b) not in body]
        for bid in rid:
            if (ids and bid not in ids) or not os.path.exists(wdir(name, 'base', f'{bid}.png')):
                continue
            recolor(Image.open(wdir(name, 'base', f'{bid}.png')), rc['ramp']).save(os.path.join(out, f'{bid}.png'))
            pads.pop(str(bid), None)
    json.dump({k: pads[k] for k in sorted(pads, key=int)}, open(pad_file, 'w'))
    print(f'{name}: drew {len(rows)} figures, {len(blank)} blanked -> {out}')
    if board:
        items = []
        for bid, canvas, (l, t, r, b) in rows:
            base = Image.open(wdir(name, 'base', f'{bid}.png')).convert('RGBA')
            pair = Image.new('RGBA', (base.width * K + canvas.width + 8, max(base.height * K, canvas.height)), (0, 0, 0, 0))
            pair.alpha_composite(base.resize((base.width * K, base.height * K), Image.NEAREST), (0, t * K))
            pair.alpha_composite(canvas, (base.width * K + 8, 0))
            items.append((f'{bid} {anc[str(bid)]["labels"][0]}', pair))
        print(_sheet(items, board, width=2400, maxw=600))


def _selfcheck():
    im = Image.new('RGBA', (40, 20), (0, 0, 0, 0)); im.putpixel((30, 5), (255, 0, 0, 255))
    for deg in (90, -37, 180):
        r, (x, y) = rotate_about(im, (30.5, 5.5), deg)
        assert r.getpixel((int(x), int(y)))[0] == 255, (deg, x, y)


# --- SWF ------------------------------------------------------------------------------------------------------------------
def make_spec(name, base, form, controller=None, faces=(), **kw):
    """fighter_builder Spec of a MUGEN-sprite fighter: the base's moves as they are, its bitmaps from work/<name>/sprites.
    faces: [(base cut-in label, new label)] for _root.showFace (the new labels get work/<name>/ui art, fighter.json)"""
    from fighter_builder import Spec
    remap = [(f'"{a}"', f'"{b}"') for a, b in faces] + list(kw.pop('label_remap', []))
    return Spec(name=name, src=os.path.join(ROOT, 'game/fighter', base), form=form, controller=controller or form,
                work=wdir(name), label_remap=remap, marker=name.upper()[:4], **kw)


def build_swf(spec, out_swf, tmp):
    import fighter_builder as fb
    return fb.build(spec, out_swf, tmp, wdir(spec.name, 'base'))


def main():
    a = sys.argv[1:]
    if a == ['--selfcheck']:
        _selfcheck(); print('ok'); return
    if not a:
        print(__doc__); return
    cmd, name = a[0], a[1]
    if cmd == 'prep':
        prep(name, a[2], int(a[3]))
    elif cmd == 'extract':
        extract(name, a[2])
    elif cmd == 'sheets':
        sheets(name)
    elif cmd == 'build':
        opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
        ids = {int(x) for x in opt('--ids').split(',')} if opt('--ids') else None
        build(name, ids, opt('--out'), opt('--board'))


if __name__ == '__main__':
    main()
