#!/usr/bin/env python3
"""Minimal MUGEN .sff reader (v1 PCX and v2 raw/RLE8/RLE5/LZ5/PNG) + .air parser.

  python3 -I sff.py <char.sff> <outdir> [palette_no]   -> <outdir>/<group>_<index>.png (RGBA) + axes.json
  python3 -I sff.py --air <char.air>                    -> prints action -> frames summary
Pixels with colour index 0 are transparent.
"""
import io
import json
import os
import re
import struct
import sys

from PIL import Image


def _rle8(d, n):
    out, i = bytearray(), 0
    while i < len(d) and len(out) < n:
        b = d[i]; i += 1
        if b & 0xC0 == 0x40:
            out += bytes([d[i]]) * (b & 0x3F); i += 1
        else:
            out.append(b)
    return bytes(out)


def _rle5(d, n):
    out, i = bytearray(), 0
    while i < len(d) and len(out) < n:
        run = d[i]; dl = d[i + 1]; i += 2
        if dl & 0x80:
            col = d[i]; i += 1
        else:
            col = 0
        out += bytes([col]) * (run + 1)
        for _ in range(dl & 0x7F):
            b = d[i]; i += 1
            out += bytes([b & 0x1F]) * ((b >> 5) + 1)
    return bytes(out)


def _lz5(d, n):
    """port of Ikemen GO's Lz5Decode"""
    p = bytearray(n)
    i = j = 0
    L = len(d)
    ct, cts, rb, rbc = d[0], 0, 0, 0
    if L > 1:
        i += 1
    while j < n:
        x = d[i]
        if i < L - 1:
            i += 1
        if ct & (1 << cts):
            if x & 0x3F == 0:
                x = (x << 2 | d[i]) + 1
                if i < L - 1:
                    i += 1
                c = d[i] + 2
                if i < L - 1:
                    i += 1
            else:
                rb |= (x & 0xC0) >> rbc
                rbc += 2
                c = x & 0x3F
                if rbc < 8:
                    x = d[i] + 1
                    if i < L - 1:
                        i += 1
                else:
                    rbc = 0
                    x = rb + 1
                    rb = 0
            while True:
                if j < n:
                    p[j] = p[j - x]; j += 1
                c -= 1
                if c < 0:
                    break
        else:
            if x & 0xE0 == 0:
                c = d[i] + 8
                if i < L - 1:
                    i += 1
            else:
                c = x >> 5
                x &= 0x1F
            for _ in range(c):
                if j < n:
                    p[j] = x; j += 1
        cts += 1
        if cts >= 8:
            ct, cts = d[i], 0
            if i < L - 1:
                i += 1
    return bytes(p)


def _pcx(pcx):
    """8-bit PCX -> P image; tolerant of short / overlong RLE data (some MUGEN sprites overrun their rows)"""
    try:
        im = Image.open(io.BytesIO(pcx)); im.load()
        return im
    except OSError:
        pass
    x0, y0, x1, y1 = struct.unpack_from('<4H', pcx, 4)
    w, h, bpl = x1 - x0 + 1, y1 - y0 + 1, struct.unpack_from('<H', pcx, 66)[0]
    out, i, n = bytearray(), 128, bpl * h
    while len(out) < n and i < len(pcx):
        b = pcx[i]; i += 1
        if b & 0xC0 == 0xC0 and i < len(pcx):
            out += bytes([pcx[i]]) * (b & 0x3F); i += 1
        else:
            out.append(b)
    out = out[:n].ljust(n, b'\0')
    im = Image.frombytes('P', (w, h), b''.join(bytes(out[r * bpl: r * bpl + w]) for r in range(h)))
    pal = pcx[-768:] if len(pcx) > 769 and pcx[-769] == 12 else bytes(768)
    im.putpalette(pal)
    return im


def read_sff(path):
    """-> list of dict(group, index, axis=(x, y), img=PIL image RGBA or P, pal) ; v2 palettes applied (pal 0 / own)"""
    f = open(path, 'rb').read()
    assert f[:11] == b'ElecbyteSpr', 'not an sff'
    ver = f[15]
    sprites = []
    if ver == 1:
        ngroups, nimg, off, _hs = struct.unpack_from('<4I', f, 16)
        shared_pal = None
        prev = []
        for k in range(nimg):
            nxt, ln, ax, ay, grp, idx, link, same = struct.unpack_from('<IIhhHHHB', f, off)
            if ln == 0 and link < len(prev):
                im = prev[link]['img']
            else:
                pcx = f[off + 32: off + 32 + ln]
                if same and shared_pal is not None:
                    pcx = pcx + b'\x0c' + shared_pal
                im = _pcx(pcx)
                if im.mode == 'L':  # no palette in the file: the values are colour indices
                    im = Image.frombytes('P', im.size, im.tobytes())
                    im.putpalette(shared_pal if shared_pal is not None else bytes(768))
                if not same and len(pcx) > 769 and pcx[-769] == 12:
                    shared_pal = pcx[-768:]
            sprites.append(dict(group=grp, index=idx, axis=(ax, ay), img=im, same=same,
                                pal=bytes(im.getpalette()[:768]) if im.mode == 'P' else None))
            prev.append(sprites[-1])
            if nxt == 0:
                break
            off = nxt
        return sprites
    # v2
    spr_off, nspr, pal_off, npal, lofs, _ll, tofs = struct.unpack_from('<7I', f, 36)
    pals = []
    for k in range(npal):
        g, n, ncol, link, o, ln = struct.unpack_from('<HHHHII', f, pal_off + 16 * k)
        if ln == 0:
            pals.append(pals[link]); continue
        raw = f[lofs + o: lofs + o + ln]
        pals.append([tuple(raw[4 * c: 4 * c + 3]) for c in range(ln // 4)])
    for k in range(nspr):
        g, n, w, h, ax, ay, link, fmt, depth, o, ln, pi, flags = struct.unpack_from('<HHHHhhHBBIIHH', f, spr_off + 28 * k)
        if ln == 0:
            s = dict(sprites[link]); s.update(group=g, index=n, axis=(ax, ay)); sprites.append(s); continue
        base = tofs if flags & 1 else lofs
        d = f[base + o: base + o + ln]
        if fmt in (10, 11, 12):
            im = Image.open(io.BytesIO(d[4:])); im.load()
            if fmt == 10 and im.mode == 'P':
                im = _apply(im.tobytes(), w, h, pals[pi])
        else:
            raw = d if fmt == 0 else {2: _rle8, 3: _rle5, 4: _lz5}[fmt](d[4:], w * h)
            im = _apply(raw, w, h, pals[pi])
        sprites.append(dict(group=g, index=n, axis=(ax, ay), img=im, pal=pi))
    return sprites


def _apply(raw, w, h, pal):
    raw = raw[:w * h].ljust(w * h, b'\0')
    im = Image.frombytes('P', (w, h), raw)
    flat = []
    for c in range(256):
        flat += list(pal[c]) if c < len(pal) else [0, 0, 0]
    im.putpalette(flat)
    a = Image.frombytes('L', (w, h), bytes(0 if b == 0 else 255 for b in raw))
    out = im.convert('RGB').convert('RGBA'); out.putalpha(a)
    return out


def to_rgba(im):
    if im.mode == 'RGBA':
        return im
    if im.mode == 'P':
        idx = im.tobytes()
        a = Image.frombytes('L', im.size, bytes(0 if b == 0 else 255 for b in idx))
        out = im.convert('RGB').convert('RGBA'); out.putalpha(a)
        return out
    return im.convert('RGBA')


def read_air(path):
    """-> {action: [dict(group, index, x, y, time, flip)]}"""
    acts, cur = {}, None
    for line in open(path, encoding='latin-1'):
        line = line.split(';')[0].strip()
        m = re.match(r'\[\s*begin\s+action\s+(-?\d+)\s*\]', line, re.I)
        if m:
            cur = acts.setdefault(int(m.group(1)), []); continue
        if cur is None or not line or ':' in line or '=' in line or line.lower().startswith('loopstart'):
            continue
        p = [x.strip() for x in line.split(',')]
        if len(p) >= 5 and re.match(r'-?\d+$', p[0]):
            try:
                cur.append(dict(group=int(p[0]), index=int(p[1]), x=int(p[2]), y=int(p[3]), time=int(p[4]),
                                flip=p[5] if len(p) > 5 else ''))
            except ValueError:
                pass
    return acts


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == '--air':
        for k, v in sorted(read_air(a[1]).items()):
            print(k, len(v), ' '.join(f"{x['group']},{x['index']}" for x in v[:12]))
        sys.exit()
    src, out = a[0], a[1]
    act = open(a[2], 'rb').read() if len(a) > 2 else None  # character palette (.act, stored in reverse order)
    os.makedirs(out, exist_ok=True)
    axes = {}
    spr = read_sff(src)
    ref = next((s for s in spr if (s['group'], s['index']) == (0, 0)), spr[0])  # the stand frame: character palette
    char_pal = ref.get('pal')
    for s in spr:
        name = f"{s['group']}_{s['index']}"
        im = s['img']
        if act and im.mode == 'P' and s['group'] < 9000 and (s.get('same') or s.get('pal') == char_pal):
            im = im.copy()
            im.putpalette(b''.join(act[3 * (255 - c): 3 * (255 - c) + 3] for c in range(256)))
        to_rgba(im).save(os.path.join(out, name + '.png'))
        axes[name] = list(s['axis'])
    json.dump(axes, open(os.path.join(out, 'axes.json'), 'w'))
    print(len(axes), 'sprites ->', out)
