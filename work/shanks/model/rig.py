#!/usr/bin/env python3
"""Shanks cut-out model: a jointed 2D puppet drawn from the reference pictures in refs/Shanks/ (see MODEL below).

Coordinates: game pixels (1x), origin between the feet on the floor, x forward (he faces +x), y down. A pose is a
dict of joint angles in degrees (0 = straight down for limbs, 0 = upright for the torso / head; positive = forward /
clockwise on screen, i.e. a limb swinging toward +x) plus a root offset. render(pose) draws the figure at SS
(supersampling) x OUT (2) px per game pixel, then box-reduces to 2x: anti-aliased 2x art like the rest of the game's
hi-res sprites, with a dark outline.

Character (refs/Shanks/description.txt + pictures): tall (199 cm) adult, about 7.3 heads; red hair parted near the
centre falling to the jaw, three scars over his LEFT eye, short stubble; black (navy-black) floor-length cape with a
standing collar and a wine lining, worn over both shoulders; white shirt open to the chest, sleeve rolled on the right
(sword) arm; red sash; grey-brown 3/4 pants with a gold leaf / cross pattern, bare shins, brown strap sandals; ONE arm
(the left one is lost: the left side of the cape hangs empty); Gryphon: sabre with a gold D-shaped knuckle-bow guard,
green grip, black scabbard at the left hip.
"""
import math

from PIL import Image, ImageDraw, ImageFilter

OUT = 2   # output px per game px
EDGE = 0.32     # dark cel line around every part (game px)
OUTLINE = 2     # outer outline width in output px (2 = 1 game px, like the other fighters)
SS = 8    # supersampling factor over OUT
K = OUT * SS

PAL = {
    'outline': (26, 14, 20),
    'hair': (168, 22, 30), 'hair_hi': (214, 62, 48), 'hair_lo': (98, 10, 20),
    'skin': (240, 184, 140), 'skin_lo': (186, 116, 84), 'scar': (150, 70, 60), 'stubble': (150, 96, 76),
    'eye': (40, 60, 110), 'brow': (90, 14, 20), 'mouth': (120, 50, 44),
    'shirt': (244, 244, 240), 'shirt_lo': (160, 166, 190),
    'sash': (196, 30, 40), 'sash_lo': (130, 16, 26),
    'pants': (104, 86, 82), 'pants_lo': (62, 48, 48), 'pattern': (222, 184, 78),
    'cape': (30, 32, 54), 'cape_hi': (70, 76, 116), 'cape_lo': (14, 14, 24), 'lining': (96, 22, 50),
    'sandal': (92, 58, 34),
    'blade': (220, 224, 232), 'blade_lo': (140, 148, 164), 'gold': (216, 176, 64), 'gold_lo': (138, 106, 32),
    'grip': (46, 107, 74), 'scabbard': (24, 24, 30),
}

# skeleton (game px): lengths of the bones
B = {
    'thigh': 15.0, 'shin': 14.0, 'foot': 5.0, 'torso': 22.0, 'neck': 2.5, 'head': 8.6,
    'upper_arm': 11.0, 'forearm': 10.0, 'hand': 3.0, 'blade': 30.0, 'grip': 4.2,
}
HIP_Y = 29.0  # hip height when standing straight


def rot(v, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def add(p, q):
    return (p[0] + q[0], p[1] + q[1])


def down(length, deg):
    """vector of a limb hanging down rotated by deg (positive swings it forward, toward +x)"""
    return rot((0.0, length), -deg)


def up(length, deg):
    """vector of the torso / neck pointing up, leaning forward by deg"""
    return rot((0.0, -length), deg)


DEFAULT = {
    'root': (0.0, 0.0),          # hip offset from the standing hip position (x, y), y > 0 lowers him
    'torso': 4.0,                # lean forward
    'head': 0.0,                 # head tilt relative to the torso
    'thigh_f': 17.0, 'shin_f': -6.0,   # front (near) leg: thigh angle, knee bend (relative)
    'thigh_b': -15.0, 'shin_b': 4.0,   # back (far) leg
    'foot_f': 0.0, 'foot_b': 0.0,
    'shoulder': 8.0,             # upper arm angle (0 = hanging; 90 = pointing forward; 180 = straight up)
    'elbow': 20.0,               # forearm relative to the upper arm
    'sword': 120.0,              # blade direction relative to the forearm (0 = continues the forearm)
    'sword_layer': 'front',      # 'front' or 'back' (behind the body)
    'cape_wind': 0.0,            # 0 calm .. 1 blown back by motion
    'cape_lift': 0.0,            # 0 hanging .. 1 spread out (Haki)
    'mouth': 'closed',           # closed / open (shout)
    'sheathed': False,           # scabbard only, sword hand empty
    'spin': 0.0,                 # whole body turned around the hip (screen degrees, + = clockwise): -90 = lying on
                                 # his back with the head toward -x (knocked down), -60 = flung back through the air
}


def skeleton(pose):
    p = dict(DEFAULT)
    p.update(pose)
    rx, ry = p['root']
    hip = (rx, -HIP_Y + ry)
    J = {'hip': hip}
    for side in 'fb':
        knee = add(hip, down(B['thigh'], p['thigh_' + side]))
        ankle = add(knee, down(B['shin'], p['thigh_' + side] + p['shin_' + side]))
        toe = add(ankle, rot((B['foot'], 0.0), p['foot_' + side]))
        J['knee_' + side], J['ankle_' + side], J['toe_' + side] = knee, ankle, toe
    neck = add(hip, up(B['torso'], p['torso']))
    head = add(neck, up(B['neck'] + B['head'] / 2, p['torso'] + p['head']))
    shoulder = add(hip, up(B['torso'] - 2.0, p['torso']))
    sh_a = p['shoulder']
    elbow = add(shoulder, down(B['upper_arm'], sh_a))
    fa = sh_a + p['elbow']
    wrist = add(elbow, down(B['forearm'], fa))
    hand = add(wrist, down(B['hand'] * 0.6, fa))
    sw = fa + p['sword']
    tip = add(hand, down(B['blade'], sw))
    pommel = add(hand, down(-B['grip'], sw))
    J.update(neck=neck, head=head, shoulder=shoulder, elbow=elbow, wrist=wrist, hand=hand, tip=tip, pommel=pommel)
    J['angles'] = {'torso': p['torso'], 'head': p['torso'] + p['head'], 'sword': sw, 'forearm': fa, 'upper': sh_a}
    return p, J


class Canvas:
    """Draw in game px on a supersampled RGBA image; ox, oy = where the origin sits (game px from the top left)."""

    def __init__(self, w, h, ox, oy):
        self.w, self.h, self.ox, self.oy = w, h, ox, oy
        self.im = Image.new('RGBA', (int(w * K), int(h * K)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def P(self, p):
        return ((p[0] + self.ox) * K, (p[1] + self.oy) * K)

    def poly(self, pts, col, edge=True):
        c = PAL[col]
        e = tuple(int(v * 0.42) for v in c) + (255,) if edge else None
        self.d.polygon([self.P(q) for q in pts], fill=c + (255,), outline=e, width=int(EDGE * K) if edge else 0)

    def line(self, a, b, col, w):
        if col.endswith('#edge'):
            c = tuple(int(v * 0.42) for v in PAL[col[:-5]]) + (255,)
            self.d.line([self.P(a), self.P(b)], fill=c, width=max(1, int(w * K)))
            return
        c = PAL[col] + (255,)
        self.d.line([self.P(a), self.P(b)], fill=c, width=max(1, int(w * K)))
        for q in (a, b):  # round caps
            self.circle(q, w / 2, col)

    def circle(self, c, r, col, edge=False):
        x, y = self.P(c)
        e = tuple(int(v * 0.42) for v in PAL[col]) + (255,) if edge else None
        self.d.ellipse([x - r * K, y - r * K, x + r * K, y + r * K], fill=PAL[col] + (255,), outline=e,
                       width=int(EDGE * K) if edge else 0)

    def ellipse(self, c, rx, ry, col):
        x, y = self.P(c)
        self.d.ellipse([x - rx * K, y - ry * K, x + rx * K, y + ry * K], fill=PAL[col] + (255,))

    def finish(self):
        """box-reduce to 2x, then a 1 px (2x) dark outline around the silhouette"""
        im = self.im.reduce(SS)
        a = im.getchannel('A')
        solid = a.point(lambda v: 255 if v > 96 else 0)
        ring = solid.filter(ImageFilter.MaxFilter(OUTLINE * 2 + 1))
        out = Image.new('RGBA', im.size, PAL['outline'] + (0,))
        out.putalpha(ring)
        out.alpha_composite(im)
        return out


def limb(cv, a, b, wa, wb, col):
    """tapered limb from a (width wa) to b (width wb)"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / n, dx / n
    cv.circle(a, wa / 2, col, edge=True)
    cv.circle(b, wb / 2, col, edge=True)
    cv.poly([(a[0] + nx * wa / 2, a[1] + ny * wa / 2), (b[0] + nx * wb / 2, b[1] + ny * wb / 2),
             (b[0] - nx * wb / 2, b[1] - ny * wb / 2), (a[0] - nx * wa / 2, a[1] - ny * wa / 2)], col, edge=False)
    for s_ in (1, -1):  # side edges only, so joints stay open
        cv.line((a[0] + s_ * nx * wa / 2, a[1] + s_ * ny * wa / 2), (b[0] + s_ * nx * wb / 2, b[1] + s_ * ny * wb / 2),
                col + '#edge', EDGE)


def along(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def offset(p, deg, d):
    """point d px from p, perpendicular to a bone whose direction (down-angle convention) is deg"""
    v = rot((1.0, 0.0), -deg)
    return (p[0] + v[0] * d, p[1] + v[1] * d)


# ---- parts ----------------------------------------------------------------------------------------------------------
def draw_leg(cv, J, side, front):
    hip, knee, ankle, toe = J['hip'], J['knee_' + side], J['ankle_' + side], J['toe_' + side]
    pants, pants_lo = ('pants', 'pants_lo') if front else ('pants_lo', 'pants_lo')
    # thigh + 3/4 pants (end a bit below the knee, slightly flared)
    cuff = along(knee, ankle, 0.3)
    limb(cv, hip, knee, 6.4, 5.4, pants)
    limb(cv, knee, cuff, 5.4, 6.0, pants)
    cv.line(offset(cuff, 0, -3.0), offset(cuff, 0, 3.0), 'pants_lo', 0.8)  # rolled hem
    if front:  # gold leaf crosses of the pattern
        for t, dd in ((0.3, 0.8), (0.75, -1.2), (1.15, 0.9)):
            c = along(hip, knee, t)
            c = (c[0] + dd, c[1])
            cv.line((c[0] - 1.2, c[1]), (c[0] + 1.2, c[1]), 'pattern', 0.6)
            cv.line((c[0], c[1] - 1.2), (c[0], c[1] + 1.2), 'pattern', 0.6)
    # bare shin + foot in a sandal
    skin = 'skin' if front else 'skin_lo'
    limb(cv, cuff, ankle, 3.4, 2.7, skin)
    heel = (ankle[0] - 1.2, ankle[1] + 1.4)
    cv.poly([heel, (toe[0], toe[1] + 0.2), (toe[0], toe[1] + 1.6), (heel[0], heel[1] + 0.6)], 'sandal')
    cv.poly([(ankle[0] - 1.4, ankle[1] - 0.2), (toe[0] - 0.3, toe[1] - 0.3), (toe[0] - 0.2, toe[1] + 0.6),
             (ankle[0] - 1.4, ankle[1] + 1.2)], skin)
    cv.line((ankle[0] + 0.4, ankle[1] - 0.2), (ankle[0] + 0.4, ankle[1] + 1.2), 'sandal', 0.6)


def cape_shape(J, p):
    """back layer of the cape: from the collar over the back shoulder, flaring back down to the calves; blown back
    by cape_wind, spread wide by cape_lift"""
    sh, hip, neck = J['shoulder'], J['hip'], J['neck']
    t = J['angles']['torso']
    wind, lift = p['cape_wind'], p['cape_lift']
    hem_y = -7.0 - 8 * wind - 16 * lift
    return [offset(add(neck, up(2.0, t)), t, -1.5),
            offset(sh, t, -6.0),
            offset(along(sh, hip, 0.5), t, -8.0 - 5 * wind - 6 * lift),
            (hip[0] - 12.0 - 18 * wind - 14 * lift, hem_y - 2 * wind),
            (hip[0] - 7.0 - 12 * wind - 6 * lift, hem_y + 1.5),
            (hip[0] - 1.0 - 6 * wind, hem_y - 0.5),
            (hip[0] + 3.5 - 6 * wind + 12 * lift, hem_y + 1.0 - 4 * wind),
            offset(hip, t, 3.0),
            offset(sh, t, 3.0)]


def draw_cape_back(cv, J, p):
    pts = cape_shape(J, p)
    cv.poly(pts, 'lining')                     # the wine inside shows on the far half
    t = J['angles']['torso']
    shell = [pts[0], pts[1], pts[2], pts[3], pts[4], (pts[4][0] + 1.0, pts[4][1] - 2.0), offset(J['hip'], t, -3.0),
             offset(J['shoulder'], t, -2.0)]
    cv.poly(shell, 'cape_lo')


def draw_cape_front(cv, J, p):
    """near side of the cape: hangs from the collar over the shoulder and down past the hip behind the sword arm
    (the arm comes out from under it); standing collar; rim light on the shoulder"""
    sh, neck, hip = J['shoulder'], J['neck'], J['hip']
    t = J['angles']['torso']
    wind, lift = p['cape_wind'], p['cape_lift']
    collar_top = offset(add(neck, up(3.0, t)), t, -0.8)
    collar_back = offset(add(neck, up(2.0, t)), t, -3.6)
    low = add(hip, down(9.0 - 3 * wind - 6 * lift, t))
    drape = [collar_top, collar_back, offset(sh, t, -6.2), offset(along(sh, hip, 0.6), t, -7.0 - 4 * wind - 5 * lift),
             offset(low, t, -6.5 - 8 * wind - 8 * lift), offset(low, t, -1.0 - 4 * wind), offset(along(sh, hip, 0.55), t, 0.4),
             offset(sh, t, 2.4), offset(neck, t, 1.6)]
    cv.poly(drape, 'cape')
    cv.poly([offset(along(sh, hip, 0.6), t, 0.0), offset(low, t, -1.0 - 4 * wind), offset(low, t, -2.2 - 4 * wind),
             offset(along(sh, hip, 0.6), t, -1.4)], 'lining')                       # lining at the open edge
    cv.line(collar_top, offset(sh, t, -5.6), 'cape_hi', 0.8)                          # rim light
    cv.line(offset(sh, t, -1.0), offset(low, t, -3.5 - 6 * wind), 'cape_lo', 0.6)    # fold
    cv.poly([collar_top, collar_back, offset(add(neck, up(0.6, t)), t, -1.6)], 'cape_lo')  # standing collar


def draw_torso(cv, J, p):
    hip, neck, sh = J['hip'], J['neck'], J['shoulder']
    t = J['angles']['torso']
    # white open shirt
    chest_f, chest_b = offset(sh, t, 4.4), offset(sh, t, -4.0)
    waist_f, waist_b = offset(hip, t, 3.6), offset(hip, t, -3.8)
    cv.poly([chest_b, chest_f, waist_f, waist_b], 'shirt')
    cv.poly([chest_b, offset(along(sh, hip, 0.5), t, -3.9), waist_b, offset(hip, t, 0.6),
             offset(along(sh, hip, 0.35), t, 0.2)], 'shirt_lo')
    cv.line(offset(along(sh, hip, 0.2), t, 2.6), offset(along(sh, hip, 0.8), t, 2.0), 'shirt_lo', 0.35)  # fold
    # bare chest V (open to the sternum)
    v_top_b, v_top_f = offset(neck, t, -0.6), offset(add(neck, down(0.6, 180 + t)), t, 3.0)
    v_bottom = offset(along(sh, hip, 0.55), t, 1.8)
    cv.poly([v_top_b, v_top_f, offset(along(neck, v_bottom, 0.5), t, 2.8), v_bottom], 'skin')
    cv.line(offset(along(neck, v_bottom, 0.35), t, 1.4), offset(along(neck, v_bottom, 0.75), t, 1.6), 'skin_lo', 0.4)
    # red sash, knot at the front
    s0, s1 = offset(along(sh, hip, 0.84), t, -4.0), offset(along(sh, hip, 0.84), t, 3.8)
    s2, s3 = offset(add(hip, down(0.6, t)), t, 3.8), offset(add(hip, down(0.6, t)), t, -4.0)
    cv.poly([s0, s1, s2, s3], 'sash')
    cv.line(s0, s1, 'sash_lo', 0.35)
    knot = offset(add(hip, down(0.2, t)), t, 3.4)
    cv.poly([knot, (knot[0] + 1.6, knot[1] + 4.0), (knot[0] + 0.2, knot[1] + 4.6)], 'sash_lo')
    # neck
    cv.line(neck, add(neck, up(2.4, t)), 'skin_lo', 2.6)


def draw_head(cv, J, p):
    """3/4 view facing +x: red hair parted near the centre, locks to the jaw, stern eyes, scars over his left
    (far) eye, stubble on the jaw"""
    c = J['head']
    a = J['angles']['head']

    def H(x, y):  # head-local -> world (x forward, y down), head radius about 4.3
        return add(c, rot((x, y), a))

    # back hair mass (falls to the jaw / nape)
    cv.poly([H(-4.8, -3.4), H(-2.0, -5.8), H(2.4, -5.4), H(4.6, -2.8), H(3.0, 0.0), H(-0.6, 4.4), H(-2.6, 6.4),
             H(-4.6, 5.6), H(-5.8, 2.6), H(-5.8, -0.6)], 'hair_lo')
    # face (jaw toward +x)
    cv.poly([H(-1.8, -3.0), H(3.6, -3.4), H(4.5, -0.6), H(4.4, 1.6), H(3.4, 3.6), H(1.4, 4.6), H(-0.6, 4.2),
             H(-1.8, 2.0)], 'skin')
    cv.poly([H(-1.8, -1.0), H(0.2, -1.4), H(0.4, 3.0), H(-0.6, 4.2), H(-1.8, 2.0)], 'skin_lo')  # cheek shadow
    # ear
    cv.ellipse(H(-0.8, 0.6), 0.9, 1.3, 'skin_lo')
    # stubble along the jaw and chin
    cv.poly([H(1.2, 3.4), H(3.6, 2.8), H(3.6, 3.8), H(1.4, 4.7)], 'stubble')
    # eyes: near (right) eye and the scarred far (left) eye
    cv.line(H(2.0, -0.6), H(3.1, -0.9), 'brow', 0.55)
    cv.ellipse(H(2.7, 0.3), 0.55, 0.45, 'eye')
    cv.line(H(3.6, -1.0), H(4.4, -0.7), 'brow', 0.5)
    cv.ellipse(H(4.05, 0.25), 0.35, 0.4, 'eye')
    for dx in (-0.25, 0.25, 0.75):  # three scars over his left eye, top to cheek
        cv.line(H(3.8 + dx, -2.0), H(4.2 + dx, 2.0), 'scar', 0.28)
    # nose + mouth
    cv.line(H(4.3, 0.6), H(4.7, 1.6), 'skin_lo', 0.4)
    if p['mouth'] == 'open':
        cv.ellipse(H(3.5, 2.9), 0.8, 0.7, 'mouth')
    else:
        cv.line(H(2.9, 2.8), H(4.0, 2.7), 'mouth', 0.35)
    # front hair: parted near the centre, locks sweeping down both sides of the face
    cv.poly([H(-3.8, -3.0), H(-1.0, -5.6), H(2.8, -5.4), H(4.8, -3.6), H(4.6, -2.0), H(3.2, -3.0), H(1.6, -2.6),
             H(0.0, -3.0), H(-2.4, -1.6)], 'hair')
    cv.poly([H(3.4, -3.4), H(4.8, -2.4), H(5.0, 0.6), H(4.4, 1.0), H(4.2, -1.2)], 'hair')     # lock over the far eye
    cv.poly([H(-0.6, -3.2), H(1.0, -2.4), H(0.6, 1.8), H(-0.4, 4.8), H(-1.8, 5.4), H(-2.2, 1.2)], 'hair')  # lock over the ear
    cv.poly([H(-3.0, -2.6), H(-1.6, -2.0), H(-2.2, 3.0), H(-3.4, 5.8), H(-4.6, 4.6), H(-4.4, 0.4)], 'hair')  # back lock
    cv.line(H(-1.6, -4.4), H(2.4, -4.8), 'hair_hi', 0.6)                                    # sheen
    cv.line(H(1.0, -5.4), H(0.6, -3.2), 'hair_lo', 0.35)                                     # parting


def draw_arm(cv, J, p):
    sh, el, wr, hand = J['shoulder'], J['elbow'], J['wrist'], J['hand']
    # rolled white sleeve to the elbow, bare forearm
    limb(cv, sh, el, 4.6, 4.0, 'shirt')
    fa = J['angles']['upper']
    limb(cv, offset(sh, fa, -1.0), offset(el, fa, -0.9), 2.2, 1.8, 'shirt_lo')   # shade on the back of the sleeve
    cuff = along(el, wr, 0.18)
    limb(cv, el, cuff, 4.4, 4.4, 'shirt_lo')
    limb(cv, cuff, wr, 3.4, 2.8, 'skin')
    cv.circle(hand, 1.8, 'skin')


def draw_sword(cv, J, p):
    hand, tip, pommel = J['hand'], J['tip'], J['pommel']
    a = J['angles']['sword']
    # blade: slightly curved sabre, back edge darker
    mid = along(hand, tip, 0.5)
    bend = offset(mid, a, 0.9)
    base_f, base_b = offset(hand, a, 0.85), offset(hand, a, -0.55)
    cv.poly([base_b, base_f, offset(bend, a, 0.7), tip, offset(bend, a, -0.4)], 'blade')
    cv.line(base_b, offset(bend, a, -0.4), 'blade_lo', 0.35)
    cv.line(offset(bend, a, -0.4), tip, 'blade_lo', 0.3)
    # grip (green) + pommel
    limb(cv, pommel, hand, 1.4, 1.4, 'grip')
    cv.circle(pommel, 0.9, 'gold')
    # gold guard: a cross guard plate and the D-shaped knuckle bow from the guard to the pommel
    guard = add(hand, down(1.4, a))
    cv.line(offset(guard, a, -1.6), offset(guard, a, 2.2), 'gold', 0.9)
    bow_out = offset(along(guard, pommel, 0.5), a, 2.8)
    cv.line(offset(guard, a, 2.2), bow_out, 'gold', 0.6)
    cv.line(bow_out, offset(pommel, a, 0.6), 'gold', 0.6)


def draw_scabbard(cv, J, p):
    hip = J['hip']
    t = J['angles']['torso']
    top = offset(add(hip, down(1.0, t)), t, -2.0)
    end = add(top, (-9.0, 12.0))
    cv.line(top, end, 'scabbard', 1.5)
    cv.circle(end, 0.9, 'gold_lo')


def render(pose, box=(-40, -80, 60, 6)):
    """pose -> RGBA at OUT x game px; box = (x0, y0, x1, y1) game px around the origin. Returns (image, origin px)."""
    p, J = skeleton(pose)
    x0, y0, x1, y1 = box
    cv = Canvas(x1 - x0, y1 - y0, -x0, -y0)
    draw_cape_back(cv, J, p)
    draw_scabbard(cv, J, p)
    if p['sword_layer'] == 'back' and not p['sheathed']:
        draw_sword(cv, J, p)
    draw_leg(cv, J, 'b', False)
    draw_torso(cv, J, p)
    draw_leg(cv, J, 'f', True)
    draw_cape_front(cv, J, p)
    draw_head(cv, J, p)
    draw_arm(cv, J, p)
    if p['sword_layer'] == 'front' and not p['sheathed']:
        draw_sword(cv, J, p)
    if p['spin']:
        cv.im = cv.im.rotate(-p['spin'], resample=Image.BICUBIC, center=cv.P(J['hip']))
    return cv.finish(), (-x0 * OUT, -y0 * OUT)


if __name__ == '__main__':
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else 'rig_test.png'
    im, o = render({})
    big = Image.new('RGBA', (im.width * 4, im.height * 4), (70, 80, 100, 255))
    big.alpha_composite(im.resize((im.width * 4, im.height * 4), Image.NEAREST))
    big.save(out)
    print(out, im.size, o)
