#!/usr/bin/env python3
"""Astral Age Sprint — procedural render of a 48s vertical 80s New Age space-magic
fantasy pilot. All visuals are original, drawn from code (numpy + PIL): nebula
skies, chrome geometry, glowing sigils, and one hooded traveller who opens and
closes the film. Audio is synthesized synth pads (numpy, no samples).

Usage: python3 render_video.py  -> writes video.mp4 (1080x1920, 30fps, 48s)
         + audio.wav next to this script. Frames are piped to ffmpeg as rawvideo.
"""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
FPS = 30
DUR = 48.0
NFRAMES = int(FPS * DUR)          # 1440
SHOT = 6.0                         # 8 shots x 6s; stills land at shot midpoints
HERE = os.path.dirname(os.path.abspath(__file__))

rng_global = np.random.default_rng(1987)

# ---------------------------------------------------------------- helpers
def to_img(arr):
    """float32 HxWx3 in 0..1 -> PIL RGB."""
    return Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB")

def vgrad(h, w, stops):
    """Vertical gradient. stops: list of (pos0..1, (r,g,b) 0..1)."""
    y = np.linspace(0, 1, h)[:, None, None]
    cols = np.zeros((h, 1, 3))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]; p1, c1 = stops[i + 1]
        m = (y >= p0) & (y <= p1)
        t = np.clip((y - p0) / max(p1 - p0, 1e-9), 0, 1)
        c0a = np.array(c0)[None, None, :]; c1a = np.array(c1)[None, None, :]
        cols = np.where(m, c0a + (c1a - c0a) * t, cols)
    cols = np.where(y < stops[0][0], np.array(stops[0][1])[None, None, :], cols)
    cols = np.where(y > stops[-1][0], np.array(stops[-1][1])[None, None, :], cols)
    return np.repeat(cols, w, axis=1)

def nebula(h, w, seed, blobs, palette):
    """Soft coloured gas clouds: sum of gaussian blobs over a dark base."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    yy /= h; xx /= w
    out = np.zeros((h, w, 3), dtype=np.float32)
    for _ in range(blobs):
        cx, cy = rng.random(), rng.random()
        sx = 0.10 + rng.random() * 0.22
        sy = sx * (0.55 + rng.random() * 0.6)
        amp = 0.10 + rng.random() * 0.16
        col = np.array(palette[rng.integers(len(palette))], dtype=np.float32)
        g = np.exp(-(((xx - cx) ** 2) / (2 * sx * sx) + ((yy - cy) ** 2) / (2 * sy * sy)))
        out += g[:, :, None] * (col * amp)[None, None, :]
    mx = out.max()
    if mx > 0.55:
        out *= 0.55 / mx
    return out

def stars(h, w, seed, n, bright=1.0):
    """Starfield as float array + list of (x, y, r, brightness) for twinkle layer."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w, 3), dtype=np.float32)
    pts = []
    xs = rng.integers(0, w, n); ys = rng.integers(0, h, n)
    br = rng.random(n) ** 2.2 * bright
    rad = np.where(rng.random(n) < 0.06, 2, 1)
    for x, y, b, r in zip(xs, ys, br, rad):
        if b < 0.03:
            continue
        rr = int(r)
        x0, x1 = max(0, x - rr), min(w, x + rr + 1)
        y0, y1 = max(0, y - rr), min(h, y + rr + 1)
        out[y0:y1, x0:x1] += b
        pts.append((int(x), int(y), int(r), float(b)))
    return np.clip(out, 0, 1), pts

def vignette(h, w, strength=0.42):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h / 2
    d = np.sqrt(((xx - cx) / (w * 0.62)) ** 2 + ((yy - cy) / (h * 0.62)) ** 2)
    v = 1.0 - strength * np.clip(d - 0.55, 0, 1) ** 1.6
    return v[:, :, None]

def glow_disc(size, color, core=0.55):
    """Radial glow disc, RGBA, white-hot core fading to transparent."""
    s = size
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    d = np.sqrt((xx - s / 2) ** 2 + (yy - s / 2) ** 2) / (s / 2)
    a = np.clip(1 - d, 0, 1) ** 3.0
    hot = np.clip(1 - d / core, 0, 1) ** 2
    rgb = np.zeros((s, s, 3), dtype=np.float32)
    for i in range(3):
        rgb[:, :, i] = color[i] * (0.25 + 0.75 * hot)
    arr = np.dstack([np.clip(rgb * 255, 0, 255), a * 255 * 0.85]).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def chrome_vertical(w, h, bright_top=True):
    """Vertical chrome gradient strip (silver -> blue-grey -> silver band)."""
    y = np.linspace(0, 1, h)[:, None]
    stops = [(0.0, (0.92, 0.95, 1.0)), (0.18, (0.55, 0.62, 0.75)),
             (0.42, (0.10, 0.12, 0.22)), (0.60, (0.75, 0.80, 0.92)),
             (0.78, (0.28, 0.32, 0.45)), (1.0, (0.05, 0.06, 0.12))]
    col = np.zeros((h, 1, 3))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]; p1, c1 = stops[i + 1]
        m = ((y >= p0) & (y <= p1))[:, :, None]
        t = np.clip((y - p0) / max(p1 - p0, 1e-9), 0, 1)[:, :, None]
        col = np.where(m, np.array(c0)[None, None, :] + (np.array(c1) - np.array(c0))[None, None, :] * t, col)
    return np.repeat(col, w, axis=1)

def paste_glow(base, glow, cx, cy, scale=1.0, alpha=1.0):
    """Paste an RGBA glow layer centred at (cx, cy), scaled."""
    g = glow
    if scale != 1.0:
        g = g.resize((max(2, int(g.width * scale)), max(2, int(g.height * scale))),
                     Image.LANCZOS)
    if alpha < 1.0:
        a = g.split()[3].point(lambda v: int(v * alpha))
        g = g.copy(); g.putalpha(a)
    base.alpha_composite(g, (int(cx - g.width / 2), int(cy - g.height / 2)))
    return base

# ---------------------------------------------------------------- sigil layer
def sigil_layer(size=900, color=(0.45, 0.95, 1.0), accent=(1.0, 0.55, 0.85)):
    """Glowing circular sigil: rings, rune ticks, triangles. Returns RGBA layer."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    color = tuple(int(v * 255) for v in color)
    accent = tuple(int(v * 255) for v in accent)
    def ring(r, width, col, alpha):
        d.ellipse([c - r, c - r, c + r, c + r], outline=col + (alpha,), width=width)
    ring(size * 0.46, 10, color, 235)
    ring(size * 0.40, 4, color, 200)
    ring(size * 0.30, 6, accent, 220)
    ring(size * 0.16, 4, color, 200)
    # rune ticks around outer ring
    rng = np.random.default_rng(7)
    for k in range(48):
        a = k * math.pi * 2 / 48 + rng.random() * 0.05
        r0, r1 = size * 0.46, size * 0.46 + (26 if k % 4 == 0 else 12)
        d.line([c + r0 * math.cos(a), c + r0 * math.sin(a),
                c + r1 * math.cos(a), c + r1 * math.sin(a)],
               fill=color + (210,), width=5 if k % 4 == 0 else 3)
    # inner triangles (8-point star)
    for k in range(8):
        a = k * math.pi / 4
        a2 = a + math.pi / 8
        d.polygon([(c + size * 0.16 * math.cos(a), c + size * 0.16 * math.sin(a)),
                   (c + size * 0.30 * math.cos(a2), c + size * 0.30 * math.sin(a2)),
                   (c + size * 0.16 * math.cos(a + math.pi / 4), c + size * 0.16 * math.sin(a + math.pi / 4))],
                  outline=accent + (200,), width=4)
    # centre orb
    d.ellipse([c - 46, c - 46, c + 46, c + 46], fill=(255, 255, 255, 235))
    glow = img.filter(ImageFilter.GaussianBlur(14))
    ga = glow.split()[3].point(lambda v: int(v * 0.55))
    glow.putalpha(ga)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(img)
    return out

# ---------------------------------------------------------------- traveller sprite
def traveller_sprite(scale=1.0, rim=(0.45, 0.95, 1.0)):
    """Original hooded traveller, back to camera, cloak + staff + glowing orb.
    Drawn at 400x800, returned RGBA (scaled)."""
    S = 400
    img = Image.new("RGBA", (S, 800), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = S / 2
    cloak = (28, 16, 54)          # deep indigo
    rimc = tuple(int(v * 255) for v in rim) + (255,)
    # rim-light copy offset left (cyan edge on the cloak's left side)
    d.polygon([(cx - 118, 780), (cx - 96, 420), (cx - 62, 300), (cx - 40, 250),
               (cx + 40, 250), (cx + 62, 300), (cx + 96, 420), (cx + 118, 780)],
              fill=rimc)
    d.polygon([(cx - 112, 780), (cx - 90, 420), (cx - 56, 300), (cx - 36, 252),
               (cx + 36, 252), (cx + 56, 300), (cx + 90, 420), (cx + 112, 780)],
              fill=cloak + (255,))
    # cloak folds
    for fx, fw in [(-58, 7), (-18, 5), (24, 6), (62, 7)]:
        d.line([(cx + fx, 330), (cx + fx * 1.25, 770)], fill=(48, 30, 84, 255), width=fw)
    # hood (outer + dark face opening)
    d.ellipse([cx - 66, 118, cx + 66, 262], fill=cloak + (255,))
    d.ellipse([cx - 44, 158, cx + 44, 252], fill=(4, 2, 10, 255))
    # two faint glowing eyes in the dark
    d.ellipse([cx - 24, 198, cx - 12, 210], fill=(140, 240, 255, 255))
    d.ellipse([cx + 12, 198, cx + 24, 210], fill=(140, 240, 255, 255))
    # hood rim light
    d.arc([cx - 66, 118, cx + 66, 262], start=150, end=330, fill=rimc, width=7)
    # staff (right hand side)
    sx = cx + 128
    d.line([(sx, 250), (sx, 780)], fill=(70, 52, 96, 255), width=10)
    d.line([(sx, 250), (sx, 780)], fill=(150, 130, 190, 255), width=3)
    # glowing orb on staff
    orb = glow_disc(150, (0.55, 0.95, 1.0))
    img.alpha_composite(orb, (int(sx - 75), 150))
    d.ellipse([sx - 22, 200, sx + 22, 244], fill=(255, 255, 255, 255))
    if scale != 1.0:
        img = img.resize((max(2, int(S * scale)), max(2, int(800 * scale))), Image.LANCZOS)
    return img

# ---------------------------------------------------------------- chrome sphere
def chrome_sphere(size, seed=3):
    """Chrome ball: radial silver gradient + specular + nebula tint reflection."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size / 2
    r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (size / 2)
    ang = np.arctan2(yy - cy, xx - cx)
    base = np.zeros((size, size, 3), dtype=np.float32)
    # angular shading weighted by r so the centre is uniform (no pinch)
    shade = 0.62 + 0.38 * np.cos(ang - 2.4) * r
    shade = np.clip(shade, 0.15, 1.0)
    # darker toward the bottom of the ball
    shade *= (1.0 - 0.22 * np.clip((yy - cy) / (size / 2), 0, 1))
    tint = np.array([0.88, 0.90, 1.0])
    neb = np.array([0.75, 0.35, 0.75]) * (0.5 + 0.5 * np.sin(ang + 1.2))[:, :, None] * 0.30
    base = (shade[:, :, None] * tint[None, None, :] + neb)
    # specular hotspot
    sx, sy = cx - size * 0.26, cy - size * 0.30
    spec = np.exp(-(((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * (size * 0.09) ** 2)))
    base = np.clip(base + spec[:, :, None] * 0.9, 0, 1)
    alpha = np.clip(1 - r, 0, 1)
    alpha = np.where(r <= 1, 255, 0).astype(np.uint8)
    arr = np.dstack([np.clip(base * 255, 0, 255), alpha]).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def ringed_planet(size, seed=11):
    """Ringed planet: gradient disc + tilted ring. Returns RGBA layer."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    pr = size * 0.30
    # planet disc: magenta -> violet gradient via concentric ellipses
    for i in range(40, 0, -1):
        t = i / 40
        col = (int(185 + 70 * t), int(95 + 60 * t), int(225 + 30 * t))
        d.ellipse([c - pr * t, c - pr * t * 0.96, c + pr * t, c + pr * t * 0.96],
                  fill=col + (255,))
    # (no terminator ellipse drawn here: a transparent fill would erase the disc)
    sh = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    ds.ellipse([c - pr * 0.2, c - pr, c + pr, c + pr], fill=(10, 4, 30, 110))
    img.alpha_composite(sh)
    # ring: draw wide ellipse outline, then erase planet overlap via mask trick:
    # draw ring on its own layer, then paste planet disc over its middle part
    ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ring)
    for k, a in enumerate(range(200, 60, -14)):
        col = (200 + k * 2, 170 + k, 220, a)
        dr.ellipse([c - pr * 1.85, c - pr * 0.42, c + pr * 1.85, c + pr * 0.42],
                   outline=col, width=7)
    # planet front half covers the ring's near side: paste planet bottom half
    img.alpha_composite(ring)
    return img

# ---------------------------------------------------------------- shot backgrounds
PURPLE = [(0.55, 0.20, 0.75), (0.85, 0.25, 0.60), (1.0, 0.55, 0.75)]
TEAL = [(0.15, 0.55, 0.65), (0.30, 0.75, 0.80), (0.55, 0.35, 0.85)]
PINK = [(1.0, 0.45, 0.65), (0.85, 0.30, 0.80), (0.45, 0.65, 0.95)]
VIG = vignette(H, W, 0.52)

def sky_base(top, mid, bot, seed, nstars=2600, blobs=14, pal=PURPLE):
    arr = vgrad(H, W, [(0.0, top), (0.55, mid), (1.0, bot)])
    arr += nebula(H, W, seed, blobs, pal)
    st, _ = stars(H, W, seed + 1, nstars)
    arr += st
    arr *= VIG
    return to_img(np.clip(arr, 0, 1))

def ridge_layer(color=(18, 11, 36)):
    """Jagged chrome-edged ridge along the bottom third. Returns RGBA."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(42)
    pts = [(0, H)]
    x = 0
    while x < W:
        y = 1420 + rng.integers(-70, 90)
        pts.append((x, int(y)))
        x += rng.integers(90, 220)
    pts += [(W, H)]
    d.polygon(pts, fill=color + (255,))
    # chrome edge highlight along the ridge top
    for i in range(len(pts) - 2):
        d.line([pts[i + 1], pts[i + 2]], fill=(190, 120, 220, 220), width=5)
    # a few distant chrome spires on the ridge
    for bx, bh in [(150, 260), (880, 320), (700, 210)]:
        d.polygon([(bx - 34, 1560), (bx, 1560 - bh), (bx + 34, 1560)],
                  fill=(40, 30, 70, 255))
        d.line([(bx, 1560 - bh), (bx + 34, 1560)], fill=(220, 160, 255, 200), width=3)
    return img

def grid_floor(vanish_y=1150):
    """Synthwave perspective grid on the lower half. Returns RGBA."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = W / 2
    for k in range(-9, 10):
        x0 = cx + k * 70
        x1 = cx + k * 900
        d.line([(x0, vanish_y), (x1, H)], fill=(0, 220, 255, 150), width=3)
    y = vanish_y
    step = 26
    while y < H:
        d.line([(0, y), (W, y)], fill=(0, 220, 255, 130), width=3)
        step = int(step * 1.32) + 4
        y += step
    return img

def chrome_monolith(x, wdt, hgt, ybase):
    """One chrome slab with pointed top. Gradient mapped to the slab's own
    height, so the top is bright chrome and the base dark."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    top = ybase - hgt
    pts = [(x, ybase), (x, top + 90), (x + wdt / 2, top), (x + wdt, top + 90),
           (x + wdt, ybase)]
    mask = Image.new("L", (W, H), 0)
    dm = ImageDraw.Draw(mask)
    dm.polygon(pts, fill=255)
    gh = hgt + 140
    grad = to_img(chrome_vertical(W, gh))
    msub = mask.crop((0, top - 70, W, top - 70 + gh))
    img.paste(grad, (0, top - 70), msub)
    d = ImageDraw.Draw(img)
    d.line([(x, ybase), (x, top + 90), (x + wdt / 2, top)],
           fill=(255, 200, 240, 255), width=5)
    d.line([(x + wdt / 2, top), (x + wdt, top + 90)],
           fill=(120, 220, 255, 220), width=4)
    return img

def rays_layer(size=1100, color=(1.0, 0.85, 0.45), n=24):
    """Radial light rays from centre. RGBA."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    for k in range(n):
        a = k * 2 * math.pi / n
        wdt = 0.05 + (0.05 if k % 2 == 0 else 0.0)
        d.polygon([(c, c),
                   (c + size * math.cos(a - wdt), c + size * math.sin(a - wdt)),
                   (c + size * math.cos(a + wdt), c + size * math.sin(a + wdt))],
                  fill=tuple(int(v * 255) for v in color) + (30,))
    img = img.filter(ImageFilter.GaussianBlur(6))
    # radial alpha falloff so the square layer edge never shows
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    dd = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (size / 2)
    fall = np.clip(1 - dd, 0, 1) ** 1.5
    arr = np.array(img)
    arr[:, :, 3] = (arr[:, :, 3].astype(np.float32) * fall).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")

def aurora_layer(seed=5):
    """Two wavy translucent aurora bands across the sky. RGBA."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(seed)
    for band, (col, base_y, amp) in enumerate([
            ((0.35, 1.0, 0.85), 520, 90), ((0.75, 0.45, 1.0), 760, 70)]):
        pts_top, pts_bot = [], []
        for x in range(0, W + 40, 40):
            y = base_y + amp * math.sin(x / 260.0 + band * 1.7) + rng.integers(-8, 8)
            pts_top.append((x, y))
            pts_bot.append((x, y + 150))
        d.polygon(pts_top + pts_bot[::-1],
                  fill=tuple(int(v * 255) for v in col) + (115,))
    return img.filter(ImageFilter.GaussianBlur(18))

def streak_stars(seed=99, n=170):
    """Radial streak star positions for the flight shot."""
    rng = np.random.default_rng(seed)
    angs = rng.random(n) * 2 * math.pi
    r0 = rng.random(n) ** 0.5
    spd = 0.25 + rng.random(n) * 0.75
    return angs, r0, spd

# Pre-rendered shared layers
SIGIL = sigil_layer()
SIGIL_SMALL = sigil_layer(700)
RAYS = rays_layer()
AURORA = aurora_layer()
TRAV = traveller_sprite()
TRAV_SMALL = traveller_sprite(0.55)
PLANET = ringed_planet(560)
SPHERE = chrome_sphere(560)
GLOW_CYAN = glow_disc(420, (0.45, 0.95, 1.0))
GLOW_GOLD = glow_disc(520, (1.0, 0.80, 0.40))
GLOW_PINK = glow_disc(480, (1.0, 0.45, 0.75))
STREAKS = streak_stars()

# Backgrounds (one per shot)
BG = {}
BG[0] = sky_base((0.02, 0.01, 0.06), (0.10, 0.04, 0.22), (0.22, 0.08, 0.26),
                 seed=101, pal=PURPLE)
BG[1] = sky_base((0.01, 0.02, 0.07), (0.03, 0.10, 0.20), (0.07, 0.20, 0.24),
                 seed=202, pal=TEAL)
BG[2] = sky_base((0.02, 0.01, 0.06), (0.09, 0.03, 0.20), (0.20, 0.06, 0.20),
                 seed=303, pal=PURPLE)
BG[3] = sky_base((0.01, 0.01, 0.04), (0.04, 0.02, 0.16), (0.10, 0.04, 0.24),
                 seed=404, nstars=1800, blobs=8, pal=PURPLE)
BG[4] = sky_base((0.04, 0.02, 0.11), (0.20, 0.06, 0.24), (0.10, 0.18, 0.26),
                 seed=505, blobs=22, pal=PINK)
BG[5] = sky_base((0.02, 0.01, 0.07), (0.13, 0.03, 0.24), (0.24, 0.07, 0.20),
                 seed=606, pal=PURPLE)
BG[6] = sky_base((0.02, 0.01, 0.08), (0.11, 0.05, 0.24), (0.22, 0.15, 0.17),
                 seed=707, pal=PINK)
BG[7] = sky_base((0.02, 0.01, 0.07), (0.14, 0.05, 0.26), (0.26, 0.09, 0.22),
                 seed=808, pal=PURPLE)

RIDGE = ridge_layer()
GRID = grid_floor()
MONO = Image.new("RGBA", (W, H), (0, 0, 0, 0))
for _m in [chrome_monolith(150, 260, 900, 1500), chrome_monolith(430, 200, 1150, 1500),
           chrome_monolith(700, 300, 780, 1500)]:
    MONO.alpha_composite(_m)

def zoom_crop(img, lt, z0=1.00, z1=1.07, cx=0.5, cy=0.46):
    """Slow push-in: crop a shrinking window, resize back to full frame."""
    z = z0 + (z1 - z0) * lt
    cw, ch = int(W / z), int(H / z)
    x0 = int((W - cw) * cx); y0 = int((H - ch) * cy)
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)

def twinkle(base, pts, lt, amp=1.0):
    """Bright-star twinkle overlay: a few stars pulse with time."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for i, (x, y, r, b) in enumerate(pts):
        if i % 7 != 0:
            continue
        a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(lt * 9.0 + i * 1.7))
        v = int(255 * min(1.0, b * a * amp))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, v))
    base.alpha_composite(ov)
    return base

# per-shot star point lists for twinkle
_, PTS0 = stars(H, W, 102, 2600)
_, PTS3 = stars(H, W, 405, 1800)

def star_point(base, cx, cy, r=26, color=(255, 240, 200, 255)):
    """Crisp 4-point star (diamond spikes) with a white core."""
    d = ImageDraw.Draw(base)
    d.polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
               (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
               (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
               (cx - r * 0.22, cy - r * 0.22)], fill=color)
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(255, 255, 255, 255))
    return base

def frame_at(shot, lt):
    """One frame of shot `shot` at local progress lt in [0,1]. Returns RGB PIL."""
    base = BG[shot].convert("RGBA")
    img = zoom_crop(base, lt, 1.00, 1.07)
    bob = int(6 * math.sin(lt * math.pi * 2))
    if shot == 0:
        # opening: ringed planet, ridge, traveller on the ridge
        img.alpha_composite(PLANET, (480, 30))
        img.alpha_composite(RIDGE, (0, 0))
        img = twinkle(img, PTS0, lt)
        t = TRAV_SMALL
        img.alpha_composite(t, (330, 1150 + bob))
        paste_glow(img, GLOW_CYAN, 330 + 128 + 70, 1150 + 200, scale=0.7, alpha=0.4)
    elif shot == 1:
        img.alpha_composite(GRID, (0, 0))
        img.alpha_composite(MONO, (0, 0))
        paste_glow(img, GLOW_CYAN, 540, 500, scale=1.1, alpha=0.25)
        paste_glow(img, GLOW_PINK, 200, 1500, scale=0.9, alpha=0.20)
        img = twinkle(img, PTS0, lt + 0.3)
    elif shot == 2:
        s = SIGIL.rotate(lt * 24, resample=Image.BICUBIC, center=(450, 450))
        img.alpha_composite(s, (90, 420))
        paste_glow(img, GLOW_CYAN, 540, 870, scale=1.0, alpha=0.35)
        t = traveller_sprite(0.30)
        img.alpha_composite(t, (480, 1420 + bob))
        img = twinkle(img, PTS0, lt + 0.6)
    elif shot == 3:
        # starflight: radial streaks streaming past
        d = ImageDraw.Draw(img)
        cx, cy = W / 2, H / 2
        angs, r0, spd = STREAKS
        for a, r, sp in zip(angs, r0, spd):
            rr = (r + lt * sp * 0.9) % 1.0
            dist = 60 + rr * 900
            L = 14 + rr * 90
            x0 = cx + dist * math.cos(a); y0 = cy + dist * math.sin(a)
            x1 = cx + (dist + L) * math.cos(a); y1 = cy + (dist + L) * math.sin(a)
            v = int(90 + 165 * rr)
            d.line([(x0, y0), (x1, y1)], fill=(v, v, 255, 220), width=3 if rr > 0.6 else 2)
        paste_glow(img, GLOW_PINK, 540, 960, scale=1.6, alpha=0.20)
        t = traveller_sprite(0.42)
        img.alpha_composite(t, (430, 820 + bob))
    elif shot == 4:
        img.alpha_composite(SPHERE, (260, 680))
        paste_glow(img, GLOW_PINK, 540, 960, scale=1.0, alpha=0.28)
        paste_glow(img, GLOW_CYAN, 860, 380, scale=0.7, alpha=0.28)
        paste_glow(img, GLOW_GOLD, 240, 1540, scale=0.6, alpha=0.22)
        img = twinkle(img, PTS0, lt + 0.9)
    elif shot == 5:
        rays = RAYS.rotate(-lt * 18, resample=Image.BICUBIC, center=(550, 550))
        img.alpha_composite(rays, (-10, 380))
        s = SIGIL.rotate(-lt * 30, resample=Image.BICUBIC, center=(450, 450))
        img.alpha_composite(s, (90, 420))
        pulse = 0.45 + 0.30 * math.sin(lt * math.pi * 2)
        paste_glow(img, GLOW_CYAN, 540, 870, scale=1.1, alpha=pulse * 0.6)
        paste_glow(img, GLOW_GOLD, 540, 870, scale=0.7, alpha=pulse * 0.5)
        t = traveller_sprite(0.5)
        img.alpha_composite(t, (400, 1300 + bob))
        img = twinkle(img, PTS0, lt + 1.2)
    elif shot == 6:
        rays = RAYS.rotate(lt * 12, resample=Image.BICUBIC, center=(550, 550))
        img.alpha_composite(rays, (-10, 300))
        # aurora bands drift slowly sideways
        off = int(60 * math.sin(lt * math.pi))
        img.alpha_composite(AURORA, (off - 30, 0))
        paste_glow(img, GLOW_GOLD, 540, 700, scale=1.0, alpha=0.45)
        t = traveller_sprite(0.62)
        img.alpha_composite(t, (415, 1050 + bob))
        # star crown: crisp bright star above the hood
        paste_glow(img, GLOW_GOLD, 540, 1075, scale=0.45, alpha=0.8)
        star_point(img, 540, 1075, r=30)
        img = twinkle(img, PTS0, lt + 1.5)
    else:  # shot 7 — bookend: same ridge framing as shot 0, traveller holds the star
        img.alpha_composite(PLANET, (480, 30))
        img.alpha_composite(RIDGE, (0, 0))
        img = twinkle(img, PTS0, lt + 1.8)
        t = TRAV_SMALL
        img.alpha_composite(t, (330, 1150 + bob))
        # the star, raised above the traveller's head
        star_y = 1150 + bob - 60 + int(20 * math.sin(lt * math.pi))
        paste_glow(img, GLOW_GOLD, 430, star_y, scale=0.5, alpha=0.85)
        star_point(img, 430, star_y, r=34)
        paste_glow(img, GLOW_CYAN, 330 + 128 + 70, 1150 + 200, scale=0.7, alpha=0.4)
        paste_glow(img, GLOW_PINK, 540, 500, scale=0.9, alpha=0.22)
    return img.convert("RGB")

# ---------------------------------------------------------------- synth audio
SR = 44100

def chord_pad(freqs, t0, t1, sr=SR):
    """One pad chord: detuned sines with slow attack/release. Returns mono array."""
    n = int((t1 - t0) * sr)
    t = np.arange(n) / sr
    sig = np.zeros(n)
    for f in freqs:
        for det in (-0.003, 0.003):
            sig += np.sin(2 * np.pi * f * (1 + det) * t)
        sig += 0.35 * np.sin(2 * np.pi * f * 2 * t)      # soft octave shimmer
    env = np.ones(n)
    a = int(1.2 * sr); r = int(1.6 * sr)
    env[:a] = np.linspace(0, 1, a) ** 2
    env[-r:] = np.linspace(1, 0, r) ** 2
    return sig * env

def synth_audio(path):
    chords = [  # one chord per 6s shot: Am9 Fmaj7 Cmaj7 G6 Em7 Dm9 Fmaj7 Am9
        [110.00, 130.81, 164.81, 196.00, 246.94],
        [87.31, 110.00, 130.81, 164.81],
        [130.81, 164.81, 196.00, 246.94],
        [98.00, 123.47, 146.83, 164.81],
        [82.41, 98.00, 123.47, 146.83],
        [73.42, 87.31, 110.00, 130.81, 164.81],
        [87.31, 110.00, 130.81, 164.81],
        [110.00, 130.81, 164.81, 196.00, 246.94],
    ]
    total = int(DUR * SR)
    mix = np.zeros(total)
    for i, fr in enumerate(chords):
        s = chord_pad(fr, i * SHOT, (i + 1) * SHOT)
        a, b = int(i * SHOT * SR), min(total, int((i + 1) * SHOT * SR))
        mix[a:b] += s[:b - a] * 0.16
        # sub bass on the root, one octave down
        n = b - a
        tt = np.arange(n) / SR
        mix[a:b] += 0.10 * np.sin(2 * np.pi * fr[0] / 2 * tt)
    # shimmer plucks: pentatonic A C D E G, octaves 4-5, seeded sparse
    rng = np.random.default_rng(2026)
    penta = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    for _ in range(46):
        t0 = rng.random() * (DUR - 2)
        f = penta[rng.integers(len(penta))]
        n = int(1.6 * SR)
        tt = np.arange(n) / SR
        pluck = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.6)
        a = int(t0 * SR)
        mix[a:a + n] += pluck * 0.05
    # gentle one-pole lowpass (softens the pad into a synth wash)
    alpha = 0.06
    y = np.zeros_like(mix)
    acc = 0.0
    for i in range(0, len(mix), 4096):
        chunk = mix[i:i + 4096]
        out = np.empty_like(chunk)
        for j, v in enumerate(chunk):
            acc += alpha * (v - acc)
            out[j] = acc
        y[i:i + 4096] = out
    mix = 0.55 * mix + 0.45 * y
    # master: fade in/out + normalize
    fade = int(1.0 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix /= max(np.max(np.abs(mix)), 1e-9)
    mix *= 0.72
    stereo = np.column_stack([mix, mix])
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return path

# ---------------------------------------------------------------- main
def render_video():
    audio = os.path.join(HERE, "audio.wav")
    synth_audio(audio)
    out = os.path.join(HERE, "video.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", audio,
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
           "-movflags", "+faststart", "-shortest", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    fade = 12  # frames of dissolve at each shot boundary
    for f in range(NFRAMES):
        shot = min(7, int(f // (SHOT * FPS)))
        lt = (f - shot * SHOT * FPS) / (SHOT * FPS)
        img = frame_at(shot, lt)
        if shot < 7 and f >= (shot + 1) * SHOT * FPS - fade:
            a = (f - ((shot + 1) * SHOT * FPS - fade)) / fade
            lt2 = (f - (shot + 1) * SHOT * FPS + fade) / (SHOT * FPS)
            img2 = frame_at(shot + 1, max(0.0, lt2))
            img = Image.blend(img, img2, a)
        p.stdin.write(img.tobytes())
        if f % 240 == 0:
            print(f"frame {f}/{NFRAMES} shot {shot}", flush=True)
    p.stdin.close()
    p.wait()
    if p.returncode != 0:
        sys.exit(f"ffmpeg failed rc={p.returncode}")
    print("wrote", out, os.path.getsize(out), "bytes")

def preview_stills():
    """Fast check: one still per shot midpoint, no ffmpeg encode."""
    os.makedirs(os.path.join(HERE, "preview"), exist_ok=True)
    for s in range(8):
        img = frame_at(s, 0.5)
        p = os.path.join(HERE, "preview", f"still-{s}.png")
        img.save(p)
        print("wrote", p)

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        preview_stills()
    else:
        render_video()
