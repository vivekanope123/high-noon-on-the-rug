"""High Noon on the Rug: a wordless western standoff, drawn with the stdlib only.

A round robot vacuum and one stubborn sock face off on a living-room rug.
Everything is rasterised by hand into a 1024x1024 RGB buffer (supersampled
shapes, soft shadows, painterly grain) and written as a PNG via zlib+struct,
so it runs on a bare python3.13 with no third-party libraries.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)
rng = random.Random(20261226)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(x, y, rgb, a):
    if 0 <= x < W and 0 <= y < H and a > 0:
        i = (y * W + x) * 3
        if a >= 1:
            buf[i], buf[i + 1], buf[i + 2] = rgb
        else:
            buf[i] = clamp(buf[i] + (rgb[0] - buf[i]) * a)
            buf[i + 1] = clamp(buf[i + 1] + (rgb[1] - buf[i + 1]) * a)
            buf[i + 2] = clamp(buf[i + 2] + (rgb[2] - buf[i + 2]) * a)


def mix(c1, c2, t):
    return tuple(clamp(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def shade(rgb, f):
    return tuple(clamp(c * f) for c in rgb)


# --- shape rasterisers (bounding-box scan with a soft edge) -------------------

def ellipse(cx, cy, rx, ry, rgb, a=1.0, rot=0.0, grad=None):
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry) + 2
    for y in range(max(0, int(cy - ext)), min(H, int(cy + ext) + 1)):
        for x in range(max(0, int(cx - ext)), min(W, int(cx + ext) + 1)):
            dx, dy = x - cx, y - cy
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            d = u * u + v * v
            if d < 1.04:
                edge = min(1.0, max(0.0, (1.0 - d) * 14))
                col = mix(grad[0], grad[1], min(1, max(0, (v + 1) / 2))) if grad else rgb
                blend(x, y, col, a * edge)


def polygon(points, rgb, a=1.0, grad=None):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    top, bot = min(ys), max(ys)
    for y in range(max(0, int(top)), min(H, int(bot) + 1)):
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        col = mix(grad[0], grad[1], (y - top) / max(1, bot - top)) if grad else rgb
        for i in range(0, len(nodes) - 1, 2):
            for x in range(max(0, int(nodes[i])), min(W, int(nodes[i + 1]) + 1)):
                blend(x, y, col, a)


def capsule(x1, y1, x2, y2, r, rgb, a=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(1, r * 0.45)))
    for s in range(steps + 1):
        t = s / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, rgb, a)


def polyline(points, r, rgb, a=1.0):
    for i in range(len(points) - 1):
        capsule(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1], r, rgb, a)


def bez(p0, p1, p2, p3, n=42):
    pts = []
    for i in range(n + 1):
        t = i / n
        m = 1 - t
        pts.append((m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
                    m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1]))
    return pts


def blob(cx, cy, r, rgb, a=0.5, seed=1):
    """A soft irregular puff: overlapping translucent discs."""
    r2 = random.Random(seed)
    for _ in range(26):
        ang = r2.uniform(0, 6.283)
        dist = r2.uniform(0, r * 0.62)
        ellipse(cx + math.cos(ang) * dist, cy + math.sin(ang) * dist * 0.72,
                r2.uniform(r * 0.3, r * 0.55), r2.uniform(r * 0.22, r * 0.4), rgb, a * 0.16)


def grain(amount=7):
    for i in range(0, len(buf), 3):
        n = rng.randint(-amount, amount)
        buf[i] = clamp(buf[i] + n)
        buf[i + 1] = clamp(buf[i + 1] + n)
        buf[i + 2] = clamp(buf[i + 2] + n)


# --- the room -----------------------------------------------------------------

def room():
    # warm wall, lighter toward the window on the left
    for y in range(H):
        t = y / H
        base = mix((238, 205, 164), (196, 148, 108), t)
        for x in range(W):
            glow = max(0.0, 1 - math.hypot(x - 210, y - 250) / 780)
            i = (y * W + x) * 3
            c = mix(base, (255, 232, 190), glow * 0.55)
            buf[i], buf[i + 1], buf[i + 2] = c
    # window with noon light, left
    polygon([(58, 66), (330, 66), (330, 452), (58, 452)], (120, 82, 58))
    polygon([(76, 84), (312, 84), (312, 434), (76, 434)], (252, 226, 168))
    polygon([(76, 84), (312, 84), (312, 250), (76, 300)], (255, 240, 198))
    ellipse(250, 150, 74, 74, (255, 240, 190), 0.35)
    ellipse(250, 150, 42, 42, (250, 196, 96), 0.95)           # the sun, high
    polygon([(186, 84), (202, 84), (202, 434), (186, 434)], (120, 82, 58))
    polygon([(76, 248), (312, 248), (312, 264), (76, 264)], (120, 82, 58))
    # light shaft spilling across the rug
    polygon([(90, 450), (330, 450), (760, 1024), (300, 1024)], (255, 236, 190), 0.16)
    polygon([(120, 450), (270, 450), (620, 1024), (330, 1024)], (255, 240, 200), 0.13)
    # picture frame (blank little landscape, no words anywhere)
    polygon([(612, 92), (902, 92), (902, 300), (612, 300)], (104, 70, 48))
    polygon([(630, 110), (884, 110), (884, 282), (630, 282)], (246, 214, 166))
    ellipse(812, 158, 30, 30, (244, 178, 92))
    polygon([(630, 282), (726, 186), (800, 282)], (150, 128, 96))
    polygon([(724, 282), (812, 202), (884, 282)], (124, 104, 78))
    # wall clock, both hands straight up: high noon, told without a single numeral
    ellipse(472, 196, 62, 62, (104, 70, 48))
    ellipse(472, 196, 52, 52, (250, 242, 226))
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        ellipse(472 + math.cos(a) * 42, 196 + math.sin(a) * 42, 3, 3, (150, 120, 92))
    polyline([(468, 196), (468, 168)], 6, (52, 42, 38))       # hour hand, straight up
    polyline([(477, 196), (477, 158)], 4, (52, 42, 38))       # minute hand, straight up
    ellipse(472, 196, 7, 7, (176, 62, 54))
    # sofa behind the duel ground: back cushions, seat, rolled arms
    polygon([(372, 428), (1002, 428), (1002, 618), (372, 618)], (92, 100, 112))
    for cx in (512, 688, 864):
        polygon([(cx - 80, 446), (cx + 80, 446), (cx + 80, 548), (cx - 80, 548)], (108, 116, 128))
        polyline([(cx - 80, 548), (cx + 80, 548)], 4, (74, 82, 94))
        ellipse(cx, 497, 7, 7, (84, 92, 104))
    polygon([(392, 548), (982, 548), (982, 618), (392, 618)], (100, 108, 120))
    polyline([(600, 552), (600, 614)], 4, (76, 84, 96))
    polyline([(788, 552), (788, 614)], 4, (76, 84, 96))
    ellipse(404, 540, 46, 92, (82, 90, 102))
    ellipse(970, 540, 46, 92, (82, 90, 102))
    polygon([(628, 470), (706, 486), (692, 562), (616, 546)], (198, 122, 84))  # throw cushion
    polygon([(640, 486), (694, 496), (686, 546), (634, 536)], (214, 140, 100))
    # floor boards in perspective
    polygon([(0, 612), (1024, 612), (1024, 1024), (0, 1024)], (146, 100, 66))
    for i in range(9):
        y = 612 + i * i * 5.4
        polyline([(0, y), (1024, y)], 2, (118, 78, 50), 0.7)
    for i in range(-4, 9):
        polyline([(512 + i * 90, 612), (512 + i * 210, 1024)], 2, (124, 84, 54), 0.55)
    polygon([(0, 596), (1024, 596), (1024, 618), (0, 618)], (226, 196, 158))  # baseboard


def rug():
    outer = [(150, 640), (884, 640), (1006, 1004), (26, 1004)]
    polygon(outer, (122, 44, 48))
    polygon([(182, 664), (854, 664), (966, 982), (70, 982)], (164, 62, 58))
    polygon([(222, 692), (818, 692), (920, 954), (118, 954)], (196, 88, 66))
    # woven border diamonds (pattern, not lettering)
    for i in range(11):
        t = i / 10
        x = 196 + t * 644
        for (cx, cy, s) in ((x, 678, 13), (x + (t - 0.5) * 90, 966, 17)):
            polygon([(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)], (240, 205, 150), 0.9)
    # centre medallion: the duel line both rivals refuse to cross
    ellipse(518, 824, 150, 52, (222, 160, 102), 0.55)
    ellipse(518, 824, 104, 36, (176, 72, 60), 0.8)
    for i in range(9):                                         # dashed duel line in the weave
        y = 706 + i * 28
        polyline([(518, y), (518, y + 14)], 4, (240, 205, 150), 0.7)
    for i in range(46):                                        # worn pile flecks
        x = rng.uniform(90, 950)
        y = rng.uniform(680, 980)
        capsule(x, y, x + rng.uniform(-14, 14), y + rng.uniform(-3, 3), 2,
                (214, 120, 88) if i % 2 else (150, 58, 54), 0.35)


# --- the rivals ---------------------------------------------------------------

def cowboy_hat(cx, cy, w, tilt, rgb):
    ellipse(cx, cy, w, w * 0.30, shade(rgb, 0.82), rot=tilt)                    # brim shadow side
    ellipse(cx, cy - w * 0.06, w, w * 0.30, rgb, rot=tilt)
    dome = bez((cx - w * 0.52, cy - w * 0.10), (cx - w * 0.46, cy - w * 0.78),
               (cx + w * 0.46, cy - w * 0.78), (cx + w * 0.52, cy - w * 0.10))
    polygon(dome + [(cx + w * 0.52, cy + w * 0.06), (cx - w * 0.52, cy + w * 0.06)], rgb,
            grad=(shade(rgb, 1.14), shade(rgb, 0.8)))
    polyline(bez((cx - w * 0.52, cy - w * 0.14), (cx - w * 0.2, cy + w * 0.02),
                 (cx + w * 0.2, cy + w * 0.02), (cx + w * 0.52, cy - w * 0.14)), w * 0.07,
             shade(rgb, 0.55))


def vacuum():
    cx, cy = 316, 796
    ellipse(cx + 26, cy + 96, 228, 40, (60, 30, 26), 0.42)     # long noon shadow
    blob(cx - 216, cy + 34, 74, (232, 214, 190), 0.8, seed=7)  # dust kicked up behind
    blob(cx - 168, cy - 6, 52, (238, 222, 198), 0.7, seed=8)
    # body: a squat disc seen three-quarter on, leaning toward the sock
    ellipse(cx, cy + 44, 212, 92, (44, 48, 58))                # dark underside / bumper
    ellipse(cx, cy + 30, 212, 92, (70, 78, 92), grad=((96, 106, 122), (52, 58, 70)))
    ellipse(cx, cy, 204, 88, (196, 204, 214), grad=((236, 242, 248), (158, 168, 182)))
    ellipse(cx - 8, cy - 8, 158, 64, (214, 222, 232), grad=((244, 248, 252), (184, 194, 208)))
    ellipse(cx - 8, cy - 10, 108, 42, (176, 188, 202))
    cowboy_hat(cx - 104, cy - 70, 86, -0.17, (150, 102, 62))   # hat sits on the shell
    # lidar turret with a glaring sensor eye
    ellipse(cx - 62, cy - 52, 46, 26, (58, 64, 76))
    ellipse(cx - 62, cy - 66, 42, 22, (84, 92, 106), grad=((120, 130, 146), (66, 72, 86)))
    ellipse(cx - 40, cy - 64, 13, 10, (255, 92, 64))            # red eye, locked on
    ellipse(cx - 36, cy - 68, 4, 3, (255, 230, 220))
    # front bumper strip + cliff sensors facing the sock
    polyline(bez((cx + 96, cy + 66), (cx + 168, cy + 58), (cx + 202, cy + 30), (cx + 206, cy - 4)),
             13, (38, 42, 52))
    for t in (0.25, 0.55, 0.85):
        x = cx + 130 + t * 66
        ellipse(x, cy + 52 - t * 44, 9, 7, (120, 226, 255))
    # top button + dust-bin seam
    ellipse(cx + 66, cy - 30, 26, 12, (120, 130, 144))
    ellipse(cx + 66, cy - 33, 12, 6, (96, 220, 180))
    polyline(bez((cx - 150, cy + 6), (cx - 60, cy + 34), (cx + 70, cy + 34), (cx + 152, cy + 2)),
             3, (140, 150, 164), 0.8)
    # side brush splayed like a gunslinger's hand, hovering by its "holster"
    hx, hy = cx + 196, cy + 84
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        ex = hx + math.cos(ang) * 86
        ey = hy + math.sin(ang) * 52 + 18
        polyline(bez((hx, hy), (hx + 44, hy + math.sin(ang) * 30), (ex - 16, ey - 8), (ex, ey)),
                 7, (250, 196, 84))
        ellipse(ex, ey, 10, 8, (255, 216, 120))
    ellipse(hx, hy, 20, 15, (58, 64, 76))
    # wheel peeking out, braced
    ellipse(cx - 120, cy + 108, 34, 20, (34, 36, 44))
    ellipse(cx - 120, cy + 104, 16, 10, (96, 104, 118))
    # a second, narrowed sensor eye on the front face, brow strip slanted
    ellipse(cx + 164, cy + 6, 17, 13, (40, 44, 54))
    ellipse(cx + 159, cy + 6, 8, 9, (255, 92, 64))
    ellipse(cx + 156, cy + 2, 3, 3, (255, 230, 220))
    polyline([(cx + 136, cy - 22), (cx + 190, cy - 6)], 10, (44, 48, 58))
    # sweat bead of pure concentration
    ellipse(cx + 128, cy - 78, 9, 14, (150, 220, 255), 0.9)
    ellipse(cx + 125, cy - 84, 3, 4, (240, 252, 255))


def sock():
    # one lone sock, standing upright on its toe like it owns the rug
    shadow = [(700, 918), (900, 918), (946, 962), (660, 962)]
    polygon(shadow, (60, 30, 26), 0.38)
    body = (238, 232, 222)
    outline = []
    outline += bez((716, 402), (712, 540), (724, 690), (740, 800))          # back of leg
    outline += bez((740, 800), (716, 834), (702, 862), (700, 890))          # heel bulge
    outline += bez((700, 890), (698, 918), (738, 930), (792, 928))          # sole
    outline += bez((792, 928), (856, 926), (906, 908), (910, 868))          # toe cap front
    outline += bez((910, 868), (912, 830), (876, 808), (836, 800))          # instep
    outline += bez((836, 800), (858, 672), (864, 530), (862, 402))          # front of leg
    polygon(outline, body, grad=((250, 246, 238), (206, 198, 186)))
    polyline(outline + outline[:1], 4, (122, 102, 88), 0.45)                # soft ink edge
    # knitted shading down the back + a stubborn crease
    polyline(bez((736, 440), (730, 560), (740, 672), (764, 748)), 16, (214, 206, 194), 0.65)
    polyline(bez((840, 450), (844, 570), (834, 692), (808, 752)), 10, (222, 214, 200), 0.6)
    for i in range(7):                                                       # ribbing
        y = 486 + i * 34
        polyline([(724, y), (856, y - 6)], 3, (216, 208, 196), 0.5)
    # striped cuff, pulled up like a gunfighter's sleeve
    polygon([(712, 392), (866, 392), (864, 472), (714, 472)], (196, 62, 58))
    polygon([(713, 426), (865, 426), (865, 440), (714, 440)], (244, 238, 228))
    polygon([(714, 450), (864, 450), (864, 462), (714, 462)], (52, 92, 120))
    polyline([(712, 392), (866, 392)], 7, (150, 44, 44))
    # heel + toe patches in teal, tucked to the sock's own curves
    ellipse(726, 882, 30, 40, (62, 128, 138), 0.95, rot=0.5)
    ellipse(876, 882, 40, 34, (62, 128, 138), 0.95, rot=-0.4)
    polyline(bez((828, 820), (856, 852), (860, 888), (848, 914)), 4, (240, 238, 230), 0.8)
    # the glare: two eyes and a brow that has seen a hundred wash cycles
    ellipse(762, 560, 19, 23, (255, 255, 255))
    ellipse(816, 560, 19, 23, (255, 255, 255))
    ellipse(751, 564, 10, 13, (36, 32, 34))                                   # pupils toward vacuum
    ellipse(805, 564, 10, 13, (36, 32, 34))
    ellipse(748, 558, 3, 4, (255, 255, 255))
    ellipse(802, 558, 3, 4, (255, 255, 255))
    polyline([(732, 520), (778, 544)], 12, (52, 46, 44))                     # angry brows
    polyline([(846, 520), (800, 544)], 12, (52, 46, 44))
    polyline(bez((762, 642), (784, 630), (808, 630), (828, 642)), 8, (120, 84, 76))  # grim mouth
    ellipse(728, 612, 20, 13, (244, 168, 150), 0.55)                         # flushed cheeks
    ellipse(850, 612, 20, 13, (244, 168, 150), 0.55)
    # loose thread "hand" hovering, ready to draw
    polyline(bez((858, 668), (906, 694), (912, 742), (892, 776)), 6, (196, 62, 58))
    ellipse(892, 780, 11, 11, (196, 62, 58))
    # lint balls clinging on, refusing to leave
    for (x, y, r, s) in ((706, 716, 18, 3), (868, 606, 14, 4), (688, 884, 15, 5)):
        blob(x, y, r, (206, 200, 192), 0.95, seed=s)
    cowboy_hat(788, 372, 122, 0.13, (120, 78, 48))


def tumbleweed():
    cx, cy = 566, 742
    ellipse(cx + 10, cy + 44, 74, 16, (60, 30, 26), 0.35)
    blob(cx, cy, 58, (216, 202, 182), 0.9, seed=11)          # dust bunny, mid-crossing
    r2 = random.Random(99)
    for _ in range(46):
        a1, a2 = r2.uniform(0, 6.283), r2.uniform(0, 6.283)
        r1, r2b = r2.uniform(8, 52), r2.uniform(8, 52)
        polyline([(cx + math.cos(a1) * r1, cy + math.sin(a1) * r1 * 0.8),
                  (cx + math.cos(a2) * r2b, cy + math.sin(a2) * r2b * 0.8)],
                 2, (168, 150, 128), 0.75)
    ellipse(cx - 16, cy - 8, 6, 8, (70, 60, 52))              # it has seen things
    ellipse(cx + 14, cy - 8, 6, 8, (70, 60, 52))
    for i in range(5):                                        # dust trail behind it
        blob(cx - 84 - i * 34, cy + 26 - i * 4, 26 - i * 3, (232, 216, 194), 0.55, seed=20 + i)


def tension():
    # locked gaze: a faint dotted line from sensor eye to sock glare
    x1, y1, x2, y2 = 462, 778, 751, 564
    for i in range(1, 13):
        t = i / 13
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, 4, 4, (255, 240, 210), 0.45)


def vignette():
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - 512, y - 512) / 760
            if d > 0.72:
                f = 1 - (d - 0.72) * 0.55
                i = (y * W + x) * 3
                buf[i] = clamp(buf[i] * f)
                buf[i + 1] = clamp(buf[i + 1] * f)
                buf[i + 2] = clamp(buf[i + 2] * f)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    room()
    rug()
    tension()
    vacuum()
    sock()
    tumbleweed()
    vignette()
    for i in range(len(buf)):        # gentle posterise: painted bands, small PNG
        buf[i] &= 0xFC
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    size = write_png(out)
    print("wrote", out, size, "bytes")


if __name__ == "__main__":
    main()
