"""Icone dell'app installabile (issue #38): sfera di cristallo su base d'ottone, sul panno verde scuro (DESIGN.md).

Scrive frontend/icons/icon.svg e i PNG da 192 e 512 px richiesti dal manifest, senza librerie esterne
(rasterizzazione con sovracampionamento 3x3). Il disegno sta nel cerchio centrale dell'80%: va bene anche come
icona "maskable" (Android la ritaglia in un cerchio o in un quadrato arrotondato).

Uso: python scripts/build_icons.py
"""
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'frontend' / 'icons'

FELT = (0x08, 0x37, 0x2b)
BALL_IN = (0xc9, 0xec, 0xe2)
BALL_OUT = (0x1f, 0x7a, 0x66)
BRASS = (0xe2, 0xb5, 0x4d)
BRASS_DARK = (0xa8, 0x7e, 0x24)

# Coordinate su 512
BALL = (256, 232, 124)          # centro x, y, raggio
SHINE = (210, 186, 30)          # riflesso
STAND = (348, 396, 84, 120)     # y alto, y basso, mezza larghezza in alto e in basso
BASE = (396, 414, 124)          # y alto, y basso, mezza larghezza


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def color_at(x, y):
    c = FELT
    bx, by, br = BALL
    d = math.hypot(x - bx, y - by)
    if d <= br:
        # sfumatura radiale con il centro verso il riflesso
        t = min(1.0, math.hypot(x - (bx - 40), y - (by - 40)) / (br + 40))
        c = mix(BALL_IN, BALL_OUT, t ** 1.4)
        sx, sy, sr = SHINE
        s = math.hypot(x - sx, (y - sy) * 1.3)
        if s <= sr:
            c = mix(c, (255, 255, 255), 0.75 * (1 - (s / sr) ** 2))
    y0, y1, w0, w1 = STAND
    if y0 <= y <= y1:
        w = w0 + (w1 - w0) * (y - y0) / (y1 - y0)
        if abs(x - 256) <= w and d > br - 6:
            c = BRASS
    b0, b1, bw = BASE
    if b0 <= y <= b1 and abs(x - 256) <= bw:
        c = BRASS_DARK
    return c


def render(size, ss=3):
    scale = 512 / size
    rows = []
    for py in range(size):
        row = bytearray([0])  # filtro PNG "none"
        for px in range(size):
            acc = [0.0, 0.0, 0.0]
            for sy in range(ss):
                for sx in range(ss):
                    c = color_at((px + (sx + 0.5) / ss) * scale, (py + (sy + 0.5) / ss) * scale)
                    acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]
            row += bytes(round(v / (ss * ss)) for v in acc)
        rows.append(bytes(row))
    return png(size, size, b''.join(rows))


def png(w, h, raw):
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def hexc(c):
    return '#%02x%02x%02x' % tuple(round(v) for v in c)


def svg():
    bx, by, br = BALL
    sx, sy, sr = SHINE
    y0, y1, w0, w1 = STAND
    b0, b1, bw = BASE
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<defs><radialGradient id="g" cx="{(bx - 40 - (bx - br)) / (2 * br):.3f}" cy="{(by - 40 - (by - br)) / (2 * br):.3f}" r="{(br + 40) / (2 * br):.3f}">
<stop offset="0" stop-color="{hexc(BALL_IN)}"/><stop offset="1" stop-color="{hexc(BALL_OUT)}"/></radialGradient></defs>
<rect width="512" height="512" fill="{hexc(FELT)}"/>
<path d="M{256 - w0} {y0}H{256 + w0}L{256 + w1} {y1}H{256 - w1}Z" fill="{hexc(BRASS)}"/>
<circle cx="{bx}" cy="{by}" r="{br}" fill="url(#g)"/>
<ellipse cx="{sx}" cy="{sy}" rx="{sr}" ry="{sr / 1.3:.1f}" fill="#fff" fill-opacity=".6"/>
<rect x="{256 - bw}" y="{b0}" width="{2 * bw}" height="{b1 - b0}" fill="{hexc(BRASS_DARK)}"/>
</svg>
'''


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'icon.svg').write_text(svg(), encoding='utf-8')
    for size in (192, 512):
        (OUT / f'icon-{size}.png').write_bytes(render(size))
    print('icone scritte in', OUT)


if __name__ == '__main__':
    main()
