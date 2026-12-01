#!/usr/bin/env python3
"""Shanks sprites from the hand-pixelled MUGEN Shanks (Team One Piece OS, "One Piece Fighting Adventure",
sprites by Intoxicados && Wenchu; open source, credit asked) instead of a redraw of Kenpachi.

Every character bitmap of Kenpachi (game/fighter/jianba.swf) keeps its timing, hit boxes and effects (tools/shanks.py);
its picture becomes the MUGEN frame listed in MAP, drawn at 2x with the MUGEN axis (feet) on the bitmap's feet origin
(model/anchors.json). Combined bitmaps keep their slash trail (model/trails). Canvas growth -> sprites_pad.json.

  python3 -I work/shanks/mugen/sff.py <Shanks.sff> work/shanks/mugen_png <Shanks01.act>   (once: PNGs + axes.json)
  tools/venv/bin/python work/shanks/mugen/build.py [--ids 6,139] [--out DIR] [--sheet board.png]
"""
import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(WORK, 'model'))
import build_sprites as bs  # noqa: E402
import poses  # noqa: E402
import rig  # noqa: E402

PNG = os.path.join(WORK, 'mugen_png')
AXES = json.load(open(os.path.join(PNG, 'axes.json')))

# Kenpachi bitmap -> MUGEN sprite(s) "group_index" (one per figure; sheets: one per window, left to right)
MAP = {
    # stand (sheet of 4 breathing frames), walk/run, flash step, jump, fall, land
    6: ['0_0', '0_2', '0_4', '0_6'],
    14: ['100_0'], 16: ['100_1'], 18: ['100_2'], 20: ['100_3'], 22: ['100_4'], 24: ['100_5'], 26: ['100_6'],
    28: ['100_7'],
    31: ['1600_0'], 33: ['1600_1'],
    37: ['41_0'], 39: ['41_1'], 42: ['41_3'], 44: ['41_5'], 46: ['41_6'],
    48: ['41_7'], 50: ['6_2'], 52: ['6_2'],
    # jump slash
    56: ['600_0'], 58: ['600_1'], 61: ['600_2'], 63: ['600_3'], 65: ['600_4'], 67: ['600_4'],
    # air specials
    69: ['610_0'], 71: ['610_1'], 74: ['610_2'], 77: ['610_3'], 79: ['610_4'],
    102: ['1620_0'], 119: ['1620_4'], 137: ['3300_7'],
    # J chain 1-2-3
    139: ['201_0'], 141: ['205_2'], 144: ['1200_5'], 146: ['201_5'], 148: ['201_5'], 150: ['200_8'], 152: ['200_9'],
    154: ['220_2'], 156: ['220_3'], 158: ['1200_7'], 160: ['215_2'], 162: ['215_3'], 164: ['215_4'], 166: ['215_5'],
    168: ['220_0'], 171: ['220_3'], 173: ['220_4'], 175: ['220_5'], 177: ['220_6'], 179: ['220_7'], 181: ['5_0'],
    # W+J rising crescent, S+J dash slash / air slash
    183: ['1630_2'], 185: ['1630_3'],
    201: ['1100_0'], 203: ['1100_1'], 205: ['1100_3'], 207: ['1100_9'],
    209: ['1110_0'], 211: ['1110_1'], 213: ['1110_2'], 217: ['1110_3'], 219: ['1100_5'], 221: ['1100_6'],
    223: ['3330_4'], 225: ['3330_5'],
    # U heavy slash
    195: ['3100_1'], 227: ['3100_2'], 229: ['3100_3'], 231: ['3100_5'], 236: ['3100_7'],
    # S+U Haki: stand up, then the Haoshoku pose
    245: ['0_10'], 247: ['0_11'], 441: ['3200_1'], 443: ['3200_2'],
    # W+U rising slash
    285: ['3210_0'], 287: ['3210_1'], 289: ['3210_2'], 312: ['3210_3'], 314: ['3210_4'], 316: ['3210_5'],
    318: ['3200_0'],
    # I / W+I
    320: ['3330_0'], 322: ['3000_3'], 327: ['3000_4'], 331: ['3000_5'], 337: ['3000_6'], 341: ['3000_8'],
    344: ['3000_9'],
    349: ['1500_0'], 351: ['1300_3'], 353: ['1500_2'], 355: ['1500_3'], 408: ['1500_6'], 410: ['1500_7'],
    412: ['1500_8'],
    # S+I Kamusari
    435: ['3300_4'], 437: ['3300_5'], 439: ['3300_6'], 445: ['3310_0'], 447: ['3310_1'], 469: ['3310_2'],
    471: ['3320_0'],
    # intro, assist call / victory (sheet of 3), guard, hit, knocked down, get up
    250: ['180_5'], 507: ['180_6'], 509: ['180_7'], 511: ['180_8'],
    474: ['181_0', '181_1', '181_2'],
    477: ['120_0'], 479: ['120_1'], 481: ['120_2'],
    483: ['5000_10'], 485: ['5000_20'], 487: ['5010_20'],
    489: ['5030_20'], 492: ['5030_40'], 494: ['5042_10'], 496: ['5040_20'],
    498: ['5040_11'], 500: ['5040_12'], 502: ['5040_15'], 504: ['6_2'],
}
K = rig.OUT
_cache = {}


def figure(name):
    if name not in _cache:
        im = Image.open(os.path.join(PNG, name + '.png')).convert('RGBA')
        _cache[name] = im.resize((im.width * K, im.height * K), Image.NEAREST)
    return _cache[name]


def poses_for(bid):
    anc = poses.ANCHORS[str(bid)]
    names = MAP[bid]
    if bid in poses.SHEETS:
        fxs = [o - anc['origin'][0] for _, o in poses.SHEETS[bid]]
    else:
        fxs = [0.0] * len(names)
    return [({'mugen': n, 'root': (fx, 0.0)}, False) for n, fx in zip(names, fxs)]


def render(pose, box=None):
    """stand-in for rig.render: the MUGEN frame at 2x, (px, py) = where the bitmap's feet origin falls on it"""
    ax, ay = AXES[pose['mugen']]
    rx, ry = pose['root']
    return figure(pose['mugen']), (ax * K - rx * K, ay * K - ry * K)


bs.poses.poses_for = poses_for
bs.poses.character_ids = lambda: sorted(MAP)
bs.rig.render = render

if __name__ == '__main__':
    bs.main()
