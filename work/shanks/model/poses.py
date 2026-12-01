#!/usr/bin/env python3
"""Poses for every character bitmap of Shanks: fitted to Kenpachi's key points, then shaped per move.

Kenpachi's bitmaps (game/fighter/jianba.swf) set the timing and reach of every move (hit boxes, effects and fighter
movement are built on them, tools/shanks.py), so each new pose starts from his key points in that bitmap
(work/shanks/sprites_report.json: head centre, sword guard = hand, sword tip; anchors.json: where the feet are) and
fits the Shanks puppet (rig.py) to them with simple inverse kinematics:
  * head height above the floor -> how low he stands (hip lowered, knees bent) and how far he leans;
  * hand (guard) -> shoulder / elbow angles (two-bone IK, elbow bent down / back);
  * guard -> tip -> the sword angle.
MOVE_STYLE then adds what the move needs on top (cape blown back on dashes and big swings, wider stance on heavy
slashes, shout on the Haki burst ...), and OVERRIDES replaces whole poses where the move is redesigned.
"""
import json
import math
import os

import rig

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
REPORT = json.load(open(os.path.join(WORK, 'sprites_report.json')))
ANCHORS = json.load(open(os.path.join(HERE, 'anchors.json')))

STAND_HEAD = rig.HIP_Y + rig.B['torso'] + rig.B['neck'] + rig.B['head'] / 2  # head centre height standing straight
KEN_HEAD = 54.6   # Kenpachi's head centre height in his stand bitmap (6): Shanks is taller, heights scale by this
TALL = STAND_HEAD / KEN_HEAD
BACK_VIEWS = {227, 229, 285, 287}

# label -> extra pose keys (applied to every bitmap of the label)
MOVE_STYLE = {
    '站立': {}, '走': {'cape_wind': 0.35}, '瞬步': {'cape_wind': 1.0},
    '跳': {'cape_wind': 0.5}, '落': {'cape_wind': 0.6}, '跳2': {'cape_wind': 0.5}, '落2': {'cape_wind': 0.6},
    '跳砍': {'cape_wind': 0.6}, '跳招': {'cape_wind': 0.6}, '跳招20': {'cape_wind': 0.6}, '跳招3': {'cape_wind': 0.7},
    '砍1': {'cape_wind': 0.45}, '砍2': {'cape_wind': 0.55}, '砍3': {'cape_wind': 0.65},
    '砍技1': {'cape_wind': 0.9}, '砍技2': {'cape_wind': 0.9}, '砍技21': {'cape_wind': 0.9}, '砍技22': {'cape_wind': 0.7},
    '招1': {'cape_wind': 0.6}, '招2': {'cape_wind': 0.3}, '招21': {'cape_wind': 0.8}, '招3': {'cape_wind': 0.7},
    '必杀': {'cape_wind': 0.8}, '上必杀': {'cape_wind': 0.8}, '超必杀': {'cape_wind': 0.6}, '超必杀1': {'cape_wind': 0.7},
    '被打': {'cape_wind': 0.5, 'mouth': 'open', 'torso': -14.0, 'head': -12.0},  # recoils backward '击飞': {'cape_wind': 1.0, 'mouth': 'open'},
    '击落地': {'cape_wind': 0.4}, '起身': {}, '开场': {}, '胜利': {}, '失败': {},
    '防御': {}, '防御2': {}, '防住': {'cape_wind': 0.3}, '招换': {},
}

OVERRIDES = {}  # bitmap id -> list of pose dicts (one per figure in the bitmap), replacing the fitted ones

# Stand (bitmap 6: a sheet of 4 frames, each shown through a window only about 21 px behind / 16 px ahead of his
# feet): relaxed, Gryphon resting on his right shoulder with the blade over the back, breathing (torso, arm and cape
# move a little). Feet of frame k sit 0 / 38 / 76 / 117 px right of frame 0's.
STAND_BASE = {'thigh_f': 10.0, 'shin_f': -4.0, 'thigh_b': -9.0, 'shin_b': 3.0, 'torso': 3.0,
              'shoulder': 20.0, 'elbow': 130.0, 'sword': 235.0 - 150.0, 'sword_layer': 'back'}
OVERRIDES[6] = [dict(STAND_BASE, root=(fx, dy), torso=3.0 + dy, shoulder=20.0 + dy, elbow=130.0 - dy * 2,
                     sword=235.0 - 150.0 + dy, cape_wind=0.06 * dy)
                for fx, dy in ((0.0, 0.0), (38.0, 0.4), (76.0, 0.8), (117.0, 0.4))]
# Sheets: bitmaps that hold several frames side by side, each shown through its own window (bitmap px) with its own
# feet origin. 6: four shapes each showing a part (anchors.json 'sheet'); 474 (assist call / victory): one shape under
# a moving mask (sprite 514 depth 27 clips depth 28), windows computed from the mask rect and the placements.
# Knocked down (击飞 / 击落地 / 起身 / 失败): the puppet turned around the hip. Lying on his back the hip sits
# LIE px above the floor; legs out straight, the sword arm flung back, Gryphon still in his hand.
LIE = rig.HIP_Y - 3.0
LYING = {'torso': 0.0, 'head': -15.0, 'thigh_f': 4.0, 'shin_f': -3.0, 'thigh_b': -2.0, 'shin_b': 2.0,
         'shoulder': 150.0, 'elbow': 20.0, 'sword': 15.0, 'sword_layer': 'back', 'cape_wind': 0.2, 'mouth': 'open'}
OVERRIDES[489] = [dict(LYING, spin=-62.0, root=(-4.0, 6.0), thigh_f=25.0, shin_f=-30.0, thigh_b=10.0, shin_b=-25.0,
                       shoulder=170.0, elbow=10.0, cape_wind=1.0)]                      # flung back through the air
OVERRIDES[492] = [dict(LYING, spin=-125.0, root=(2.0, 14.0), thigh_f=40.0, shin_f=-60.0, thigh_b=20.0, shin_b=-50.0,
                       shoulder=120.0, elbow=40.0, cape_wind=0.8)]                      # crashing, legs over
OVERRIDES[494] = [dict(LYING, spin=-90.0, root=(6.0, LIE))]                            # lying on his back
OVERRIDES[496] = [dict(LYING, spin=-90.0, root=(6.0, LIE), head=-5.0, shoulder=140.0, mouth='closed')]

# Walk (走, bitmaps 14-28 = 8 phases): upright stride with Gryphon resting on his shoulder like the stand, legs
# swinging in opposition, a slight bob, the cape trailing.
def _walk(i):
    ph = i / 8.0 * 2 * math.pi
    sw = 22.0 * math.sin(ph)
    lift_f = max(0.0, -math.sin(ph)) * 26.0   # knee bends while the leg swings forward
    lift_b = max(0.0, math.sin(ph)) * 26.0
    return dict(STAND_BASE, root=(0.0, 1.2 * abs(math.cos(ph))), torso=5.0,
                thigh_f=sw + 4.0, shin_f=-lift_f - 2.0, thigh_b=-sw + 2.0, shin_b=-lift_b - 2.0,
                shoulder=22.0 + 2 * math.sin(ph), cape_wind=0.35)


for _i, _b in enumerate((14, 16, 18, 20, 22, 24, 26, 28)):
    OVERRIDES[_b] = [_walk(_i)]

SHEETS = {
    6: [((0.0, 47.65), 31.15), ((47.65, 85.15), 69.15), ((86.15, 125.15), 107.15), ((123.65, 172.0), 148.15)],
    474: [((4.0, 42.7), 25.2), ((59.0, 121.8), 84.2), ((102.0, 164.8), 127.2)],
}


def sheet_slot(bid, x):
    """(window, origin x) of the sheet frame whose window holds bitmap x"""
    for (x0, x1), ox in SHEETS[bid]:
        if x0 <= x <= x1:
            return (x0, x1), ox
    return min(((abs((w[0] + w[1]) / 2 - x), (w, o)) for w, o in SHEETS[bid]))[1]


def ik2(shoulder, target, l1, l2, bend=1):
    """two-bone IK in the rig's angle convention (0 = hanging down, positive = forward); returns (shoulder, elbow)"""
    dx, dy = target[0] - shoulder[0], target[1] - shoulder[1]
    d = max(1e-3, min(math.hypot(dx, dy), l1 + l2 - 1e-3))
    base = math.degrees(math.atan2(dx, dy))  # angle of the shoulder->target line, from straight down, toward +x
    c = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    a1 = math.degrees(math.acos(max(-1.0, min(1.0, c))))
    c2 = (l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2)
    a2 = 180 - math.degrees(math.acos(max(-1.0, min(1.0, c2))))
    return base - bend * a1, bend * a2


def dir_angle(a, b):
    """direction a -> b in the down-angle convention"""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))


def fit(bid, k):
    """pose for figure k of bitmap bid from Kenpachi's key points (game px relative to that bitmap's feet origin)"""
    rep, anc = REPORT[str(bid)], ANCHORS[str(bid)]
    ox, oy = anc['origin']
    h = rep['heads'][k]
    hx, hy = h['hc'][0] - ox, h['hc'][1] - oy
    fx = 0.0
    if bid in SHEETS:  # this figure's own feet origin
        fx = sheet_slot(bid, h['hc'][0])[1] - ox
    pose = {}
    # how low: hip lowered so the head reaches Kenpachi's head height; lean toward his head x
    head_up = -hy * TALL
    L = rig.B['torso'] + rig.B['neck'] + rig.B['head'] / 2
    lean = math.degrees(math.asin(max(-0.8, min(0.8, (hx - fx) / L))))
    lean = max(-25.0, min(45.0, lean))
    hip_h = head_up - L * math.cos(math.radians(lean))
    if rig.HIP_Y - hip_h > 9.0:  # too low for the legs alone: lean further instead of squatting
        extra = math.degrees(math.acos(max(0.5, min(1.0, (head_up - (rig.HIP_Y - 9.0)) / L))))
        lean = max(lean, min(50.0, extra))
        hip_h = head_up - L * math.cos(math.radians(lean))
    bottom = anc.get('body_box', [0, 0, 0, 0])[3]
    airborne = bottom < -4.0
    if airborne:  # jumps / falls: legs tucked a little, the whole body raised
        pose['root'] = (fx, rig.HIP_Y - hip_h)
        pose.update(thigh_f=35.0, shin_f=-50.0, thigh_b=5.0, shin_b=-40.0)
    else:
        # feet planted on the floor, front foot ahead and back foot behind (wider the lower he gets); knees found by
        # two-bone IK, bending forward
        drop = max(0.0, min(10.0, rig.HIP_Y - hip_h))
        pose['root'] = (fx, drop)
        hip = (fx, -rig.HIP_Y + drop)
        ankle_y = -1.8
        front = (fx + 7.0 + drop * 0.6, ankle_y)
        back = (fx - 10.0 - drop * 0.9, ankle_y)
        tf, sf = ik2(hip, front, rig.B['thigh'], rig.B['shin'], bend=-1)
        tb, sb = ik2(hip, back, rig.B['thigh'], rig.B['shin'], bend=-1)
        pose.update(thigh_f=tf, shin_f=sf, thigh_b=tb, shin_b=sb)
    pose['torso'] = lean
    # arm + sword
    sw = (rep.get('sword') or {}).get('swords') or []
    if k < len(sw):
        g, t = sw[k]['guard'], sw[k]['tip']
        G, T = (g[0] - ox, g[1] - oy), (t[0] - ox, t[1] - oy)
        p, J = rig.skeleton(pose)
        upper, elbow = ik2(J['shoulder'], G, rig.B['upper_arm'], rig.B['forearm'] + rig.B['hand'] * 0.6)
        pose['shoulder'], pose['elbow'] = upper, elbow
        pose['sword'] = dir_angle(G, T) - (upper + elbow)
    else:
        pose['sheathed'] = True
        pose.update(shoulder=6.0, elbow=10.0)
    return pose


def poses_for(bid):
    """[(pose, mirrored)] for the figures in bitmap bid"""
    if bid in OVERRIDES:
        return [(p, False) for p in OVERRIDES[bid]]
    rep = REPORT[str(bid)]
    style = {}
    for lab in ANCHORS[str(bid)]['labels']:
        style.update(MOVE_STYLE.get(lab, {}))
    out = []
    for k in range(len(rep.get('heads', []))):
        p = fit(bid, k)
        p.update(style)
        out.append((p, bid in BACK_VIEWS))
    return out


def character_ids():
    return sorted(int(b) for b, e in REPORT.items() if e['kind'] in ('character', 'combined') and e.get('heads'))
