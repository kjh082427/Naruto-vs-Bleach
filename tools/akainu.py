"""Akainu (아카이누): MUGEN sprites (Team One Piece OS) on Chad's moves (game/fighter/chad.swf, form 607).
Sprites: tools/mugen_fighter.py build akainu (work/akainu/map.json); UI: tools/mugen_ui.py akainu.

Magma moves (Magu Magu no Mi), all from the MUGEN Akainu's own effect sprites (groups 7000+):
  map.json "bitmaps" replaces Chad's effect bitmaps picture for picture (same timing and hit boxes):
    air J   small magma splash               air U  falling magma drop
    U       lava eruption dome around him    S+U    Dai Funka: magma arm with a giant fist
    W+J     rising magma fist                W+U    eruption in front + lava ring / pool on the ground
    I       Inugami Guren: magma hound       W+I    Ryusei Kazan launch: magma fists flying up
    S+I     magma blobs on the dash, Meigo burst on the hit
  fx below (work/akainu/fx, made by `python3 tools/akainu.py fx` from work/akainu/mugen_png) are injected into Chad's
  existing frames: S+J magma fist burst, J3 magma splash, W+I meteor magma rain (+ a second hit box where it lands),
  S+I Meigo magma arm thrust.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mugen_fighter import build_swf, make_spec, wdir  # noqa: E402
from fighter_builder import Inject  # noqa: E402

FEET = (0.5, 24.25)  # fighter origin (feet) in animation-sprite coordinates (form 607 sits at (-0.5, -24.25))
HB_W, HB_H = 65.95, 40.5  # attack-box clip (char 2)


def seq(*actions, lo=0, hi=None, step=1):
    """unique frames of MUGEN action(s), in order"""
    air = json.load(open(wdir('akainu', 'mugen_air.json')))
    out = []
    for a in actions:
        for f in air[str(a)]:
            if f not in out and not f.startswith('-1'):
                out.append(f)
    return out[lo:hi:step]


def fx_art():
    """{fx name: [layer]}; layer: frames (one per game frame), t (start frame), x/y (axis, game px from his feet, +x =
    forward), s (scale), glow (MUGEN additive frame: alpha from brightness)"""
    rain = []
    for i, x in enumerate((70, 150, 235, 120, 300)):
        t = 2 + 5 * i
        rain.append(dict(frames=seq(7067, lo=2, hi=12), t=t, x=x, y=0, s=0.55))
        rain.append(dict(frames=seq(7057, step=1), t=t + 9, x=x, y=0, s=0.5, glow=1.6))
        rain.append(dict(frames=seq(7063, lo=2, step=1), t=t + 10, x=x, y=0, s=0.6))
    return {
        'sj_burst': [dict(frames=seq(70742, 70743), x=30, y=-40, s=0.6)],
        'j_splash': [dict(frames=seq(7051, lo=3, hi=20), x=55, y=-45, s=0.35, glow=1.5)],
        'rain': rain,
        'meigo': [dict(frames=seq(70761, hi=9) + ['7076_8'] * 6 + seq(70761, lo=9), x=10, y=-55, s=0.7)],
    }


def make_fx():
    import numpy as np
    from PIL import Image
    ax = json.load(open(wdir('akainu', 'mugen_png', 'axes.json')))
    layout = {}
    for name, layers in fx_art().items():
        d = wdir('akainu', 'fx', name)
        os.makedirs(d, exist_ok=True)
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        n = max(L.get('t', 0) + len(L['frames']) for L in layers)
        offs = []
        for k in range(n):
            parts = []
            for L in layers:
                i = k - L.get('t', 0)
                if not 0 <= i < len(L['frames']):
                    continue
                fn = L['frames'][i]
                im = Image.open(wdir('akainu', 'mugen_png', fn + '.png')).convert('RGBA')
                if L.get('glow'):
                    a = np.asarray(im).copy()
                    a[..., 3] = (a[..., 3] * np.clip(a[..., :3].max(-1) / 255 * L['glow'], 0, 1)).astype(np.uint8)
                    im = Image.fromarray(a, 'RGBA')
                s = L.get('s', 1.0)
                im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
                parts.append((im, FEET[0] + L['x'] - ax[fn][0] * s, FEET[1] + L['y'] - ax[fn][1] * s))
            if not parts:
                Image.new('RGBA', (1, 1)).save(os.path.join(d, f'{k:02d}.png'))
                offs.append([0, 0])
                continue
            x0 = int(min(p[1] for p in parts)); y0 = int(min(p[2] for p in parts))
            x1 = int(max(p[1] + p[0].width for p in parts)) + 1; y1 = int(max(p[2] + p[0].height for p in parts)) + 1
            c = Image.new('RGBA', (x1 - x0, y1 - y0))
            for im, x, y in parts:
                c.alpha_composite(im, (int(round(x - x0)), int(round(y - y0))))
            bb = c.getbbox() or (0, 0, 1, 1)
            c.crop(bb).save(os.path.join(d, f'{k:02d}.png'))
            offs.append([x0 + bb[0], y0 + bb[1]])
        layout[name] = offs
    layout['_doc'] = 'made by tools/akainu.py fx: top-left of each frame in animation-sprite coordinates'
    json.dump(layout, open(wdir('akainu', 'fx', 'layout.json'), 'w'))
    print({k: len(v) for k, v in layout.items() if k != '_doc'})


def span(a, b, m=(1, 0, 0, 1, 0, 0)):
    return [(f, m) for f in range(a, b + 1)]


def box(x0, y0, x1, y1):
    """attack-box matrix covering [x0, x1] x [y0, y1] (game px from his feet)"""
    return ((x1 - x0) / HB_W, 0, 0, (y1 - y0) / HB_H, FEET[0] + x0, FEET[1] + y0)


INJECT = [
    Inject(span(258, 280), 40, fx='sj_burst'),                    # S+J (砍技11): magma fist burst on the punch
    Inject(span(224, 236), 40, fx='j_splash'),                    # J3 (砍3)
    Inject(span(572, 612), 40, fx='rain'),                        # W+I (上必杀): Ryusei Kazan, meteors land
    Inject(span(586, 594, box(40, -70, 330, 10)), 41, char=2, name='sbsatm'),  # where the meteors land
    Inject(span(673, 697), 40, fx='meigo'),                       # S+I hit (超必杀1): Meigo magma arm
]

NEUTRAL = ((256, 256, 256), (0, 0, 0))
# Chad's placements tint his white effect bitmaps cyan / blue; the magma frames (map.json "bitmaps") keep their colours
TINTS = {((256, 256, 256), (0, 255, 255)): NEUTRAL, ((0, 256, 256), (-255, 100, 255)): NEUTRAL,
         ((256, 256, 256), (0, 0, 255)): NEUTRAL, ((256, 256, 256), (0, 127, 255)): NEUTRAL}
SPEC = make_spec('akainu', 'chad.swf', 607, faces=[('茶渡', '赤犬1')], tints=TINTS, inject=INJECT,
                 fx_once={'sj_burst', 'j_splash', 'rain', 'meigo'})


def build(out_swf, tmp):
    return build_swf(SPEC, out_swf, tmp)


if __name__ == '__main__':
    if sys.argv[1:] == ['fx']:
        make_fx()
    else:
        print(build(sys.argv[1], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work/build')))
