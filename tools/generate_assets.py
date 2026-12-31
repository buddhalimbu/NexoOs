#!/usr/bin/env python3
"""generate_assets.py: builds the Liquid Glass 27 HyperOS theme from code.

Renders every glass part (icons, icon mask/border/background/pattern, nine-patch cards, pills
and tiles, lock screen art, clock widget panel, wallpaper), writes all theme XML and MAML,
and packs dist/LiquidGlass27.mtz (HyperOS 3), dist/LiquidGlass27_HyperOS2.mtz and
dist/LiquidGlass27_flat.mtz, then checks them.

Needs: Python 3.9+, Pillow, NumPy, OpenCV (opencv-python-headless) and the fonts listed in
tools/fonts/README.md.

    python3 tools/generate_assets.py                 # build everything
    python3 tools/generate_assets.py --wallpaper my.jpg

All artwork is original: glyphs come from the Material Symbols Rounded font, the wallpaper
is generated, no Apple artwork, logos or fonts are used.
"""
import sys

import os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = os.environ.get('LG27_FONTS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts'))
GLYPH_FONT = os.path.join(FONT_DIR, 'MaterialSymbolsRounded-Fill.ttf')
INTER = os.path.join(FONT_DIR, 'Inter-{}.otf')
INTERD = os.path.join(FONT_DIR, 'InterDisplay-{}.otf')
_fc = {}

def font(weight='Regular', size=40, display=False):
    k = (weight, size, display)
    if k not in _fc:
        _fc[k] = ImageFont.truetype((INTERD if display else INTER).format(weight), size)
    return _fc[k]

def gfont(size):
    k = ('glyph', size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(GLYPH_FONT, size)
    return _fc[k]

# ---------- shapes ----------
def squircle_mask(w, h, n=5.0, ss=4):
    W, H = w * ss, h * ss
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = np.abs((x + 0.5) / W * 2 - 1)
    ny = np.abs((y + 0.5) / H * 2 - 1)
    m = (nx ** n + ny ** n <= 1).astype(np.float32)
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)

def rrect_mask(w, h, r, ss=3):
    im = Image.new('L', (w * ss, h * ss), 0)
    ImageDraw.Draw(im).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255

def circle_mask(d, ss=4):
    im = Image.new('L', (d * ss, d * ss), 0)
    ImageDraw.Draw(im).ellipse([0, 0, d * ss - 1, d * ss - 1], fill=255)
    return np.asarray(im.resize((d, d), Image.LANCZOS), np.float32) / 255

def _ring_raw(mask, width):
    """smooth anti-aliased inner rim of a soft mask"""
    ss = 3
    big = cv2.resize(mask, (mask.shape[1] * ss, mask.shape[0] * ss), interpolation=cv2.INTER_LINEAR)
    d = cv2.distanceTransform((big > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / ss
    d = cv2.resize(d.astype(np.float32), (mask.shape[1], mask.shape[0]), interpolation=cv2.INTER_AREA)
    w = max(1.0, float(width))
    r = np.clip(1.0 - (d - w * 0.4) / (w * 0.9), 0, 1)
    return r * mask

# ---------- canvas ----------
class Canvas:
    def __init__(self, arr):
        self.a = arr.astype(np.float32)  # H W 3, 0..1
        self.H, self.W = self.a.shape[:2]

    def paste(self, color_layer, mask, x, y):
        """color_layer h w 3, mask h w (0..1)"""
        h, w = mask.shape
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.W, x + w), min(self.H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        m = mask[y0 - y:y1 - y, x0 - x:x1 - x, None]
        c = color_layer[y0 - y:y1 - y, x0 - x:x1 - x]
        reg = self.a[y0:y1, x0:x1]
        self.a[y0:y1, x0:x1] = reg * (1 - m) + c * m

    def region(self, x, y, w, h):
        return self.a[max(0, y):y + h, max(0, x):x + w]

    def shadow(self, mask, x, y, blur=30, alpha=0.35, dy=14):
        pad = blur * 2
        h, w = mask.shape
        big = np.zeros((h + 2 * pad, w + 2 * pad), np.float32)
        big[pad:pad + h, pad:pad + w] = mask
        big = cv2.GaussianBlur(big, (0, 0), blur) * alpha
        self.paste(np.zeros(big.shape + (3,), np.float32), big, x - pad, y - pad + dy)

    def glass(self, mask, x, y, tint=(1, 1, 1), tint_a=0.16, blur=28, sat=1.25,
              bright=1.06, rim=True, shadow=True, sheen=0.22, dark=0.0):
        h, w = mask.shape
        if shadow:
            self.shadow(mask, x, y, blur=max(12, h // 10), alpha=0.28, dy=max(6, h // 30))
        pad = blur * 3
        X0, Y0 = max(0, x - pad), max(0, y - pad)
        X1, Y1 = min(self.W, x + w + pad), min(self.H, y + h + pad)
        src = self.a[Y0:Y1, X0:X1].copy()
        bl = cv2.GaussianBlur(src, (0, 0), blur)
        bl = bl[y - Y0:y - Y0 + h, x - X0:x - X0 + w]
        # pad if clipped
        if bl.shape[:2] != (h, w):
            tmp = np.zeros((h, w, 3), np.float32)
            tmp[:bl.shape[0], :bl.shape[1]] = bl
            bl = tmp
        g = bl.mean(axis=2, keepdims=True)
        bl = np.clip(g + (bl - g) * sat, 0, 1) * bright
        t = np.array(tint, np.float32)[None, None]
        body = bl * (1 - tint_a) + t * tint_a
        if dark:
            body = body * (1 - dark)
        # vertical sheen: lighter at top
        yy = np.linspace(1, 0, h, dtype=np.float32)[:, None, None]
        body = body + sheen * (yy ** 2.2) * 0.5
        # refraction-ish edge: brighten near edges
        edge = ring_from(mask, max(2, min(w, h) // 22))
        edge = cv2.GaussianBlur(edge, (0, 0), max(1.5, min(w, h) / 40))
        body = body + edge[..., None] * 0.18
        self.paste(np.clip(body, 0, 1), mask, x, y)
        if rim:
            r = ring_from(mask, max(1, min(w, h) // 90 + 1))
            grad = np.linspace(0.9, 0.25, h, dtype=np.float32)[:, None]
            gx = np.linspace(1.0, 0.6, w, dtype=np.float32)[None, :]
            self.paste(np.ones((h, w, 3), np.float32), r * grad * gx, x, y)

    # ---- text & glyphs via PIL on alpha layers ----
    def text(self, xy, s, fnt, fill=(255, 255, 255), alpha=1.0, anchor='la', shadow=0.0):
        x, y = xy
        bb = ImageDraw.Draw(Image.new('L', (1, 1))).textbbox((0, 0), s, font=fnt, anchor=anchor)
        pad = 30
        w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
        L = Image.new('L', (w, h), 0)
        ImageDraw.Draw(L).text((pad - bb[0], pad - bb[1]), s, font=fnt, fill=255, anchor=anchor)
        m = np.asarray(L, np.float32) / 255
        ox, oy = int(x + bb[0] - pad), int(y + bb[1] - pad)
        if shadow:
            sm = cv2.GaussianBlur(m, (0, 0), 6) * shadow
            self.paste(np.zeros((h, w, 3), np.float32), sm, ox, oy + 3)
        col = np.ones((h, w, 3), np.float32) * (np.array(fill, np.float32) / 255)
        self.paste(col, m * alpha, ox, oy)

    def glyph(self, cx, cy, name, size, fill=(255, 255, 255), alpha=1.0, grad=None, glow=0.0):
        m = glyph_mask(name, size)
        h, w = m.shape
        x, y = int(cx - w / 2), int(cy - h / 2)
        if glow:
            gm = cv2.GaussianBlur(m, (0, 0), size / 10) * glow
            gc = np.ones((h, w, 3), np.float32) * (np.array(grad[0] if grad else fill, np.float32) / 255)
            self.paste(gc, gm, x, y)
        if grad:
            c0 = np.array(grad[0], np.float32) / 255
            c1 = np.array(grad[1], np.float32) / 255
            t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
            col = c0 * (1 - t) + c1 * t
            col = np.broadcast_to(col, (h, w, 3)).copy()
        else:
            col = np.ones((h, w, 3), np.float32) * (np.array(fill, np.float32) / 255)
        self.paste(col, m * alpha, x, y)

    def fill(self, mask, x, y, color, alpha=1.0):
        h, w = mask.shape
        self.paste(np.ones((h, w, 3), np.float32) * (np.array(color, np.float32) / 255), mask * alpha, x, y)

    def save(self, path, size=None):
        im = Image.fromarray((np.clip(self.a, 0, 1) * 255).astype(np.uint8))
        if size:
            im = im.resize(size, Image.LANCZOS)
        im.save(path, quality=94)
        return im

_gm = {}
def glyph_mask(name, size):
    k = (name, size)
    if k in _gm:
        return _gm[k]
    f = gfont(size)
    pad = size // 4
    L = Image.new('L', (size + 2 * pad, size + 2 * pad), 0)
    ImageDraw.Draw(L).text(((size + 2 * pad) / 2, (size + 2 * pad) / 2), name, font=f, fill=255,
                           anchor='mm', features=['liga'])
    m = np.asarray(L, np.float32) / 255
    _gm[k] = m
    return m


def ring_from(mask, width):
    """inner rim with a zero border, so straight sides get a rim too (not only the corners)"""
    p = 4
    return _ring_raw(np.pad(mask, p), width)[p:-p, p:-p]

# ====================== Liquid Glass 27 drawing ======================
W, H = 1080, 2400
WHITE = (255, 255, 255)

# ------------------------------------------------------------------ wallpaper
def fbm(h, w, octaves=6, base=6, persist=0.55, seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(octaves):
        n = base * (2 ** o)
        g = r.random((max(2, int(n * h / w)), n)).astype(np.float32)
        out += cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC) * amp
        tot += amp; amp *= persist
    return out / tot

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def wallpaper():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = x / W, y / H
    n1 = fbm(H, W, 7, 3, 0.55, 21)
    n2 = fbm(H, W, 7, 6, 0.58, 22)
    # warp for organic shapes
    wx = (fbm(H, W, 5, 4, 0.5, 23) - 0.5) * 0.08
    wy = (fbm(H, W, 5, 4, 0.5, 24) - 0.5) * 0.08
    # line where the breaking wave sits, and the water's edge on black sand (diagonal)
    crest = 0.36 + 0.17 * (1 - u) + 0.05 * np.sin(u * 9 + n1 * 4) + wy
    edge = crest + 0.24 + 0.05 * np.sin(u * 13 + n2 * 5) + wx * 1.5
    # foam veins (ridged noise) over the open sea
    def veins(scale, seed, thick):
        n = fbm(H, W, 6, scale, 0.55, seed)
        r = 1 - np.abs(2 * n - 1)
        return smooth(1 - thick, 1 - thick * 0.25, r)
    vein = np.maximum(veins(5, 31, 0.06) * 0.85, veins(11, 32, 0.05) * 0.6)
    vein = np.maximum(vein, veins(22, 33, 0.05) * 0.4)
    vein = cv2.GaussianBlur(vein.astype(np.float32), (0, 0), 1.6)
    sea = np.array([0.30, 0.38, 0.38]) * (0.70 + 0.50 * n2[..., None])
    sea = sea * (1 - vein[..., None] * 0.75) + np.array([0.90, 0.93, 0.93]) * vein[..., None] * 0.75
    # foam froth near and on the crest
    froth = smooth(-0.10, 0.0, v - crest) * (1 - smooth(0.0, 0.06, v - crest))
    froth = froth * (0.55 + 0.6 * fbm(H, W, 6, 30, 0.6, 34))
    # turquoise band between crest and edge
    tq_d = np.array([0.02, 0.36, 0.42]); tq_l = np.array([0.10, 0.72, 0.78])
    tt = (0.4 + 0.8 * fbm(H, W, 6, 10, 0.6, 35))[..., None]
    tq = tq_d * (1 - np.clip(tt - 0.3, 0, 1)) + tq_l * np.clip(tt - 0.3, 0, 1)
    streak = cv2.GaussianBlur((veins(16, 36, 0.05) * 0.7 + veins(8, 37, 0.05) * 0.45).astype(np.float32), (0, 0), 1.2)
    tq = tq * (1 - streak[..., None] * 0.8) + np.array([0.85, 0.97, 0.98]) * streak[..., None] * 0.8
    m_tq = smooth(0.0, 0.03, v - crest)[..., None]
    water = sea * (1 - m_tq) + tq * m_tq
    water = water * (1 - froth[..., None]) + np.array([0.95, 0.97, 0.97]) * froth[..., None]
    # lace of foam right at the edge on the sand
    lace = (1 - smooth(0.0, 0.012, np.abs(v - edge + 0.004))) * (0.5 + 0.5 * n2)
    # black sand
    grain = fbm(H, W, 3, 300, 0.7, 38)
    sand = np.array([0.075, 0.075, 0.08]) * (0.7 + 0.7 * grain[..., None]) * (0.85 + 0.3 * n1[..., None])
    wet = (1 - smooth(0.0, 0.05, v - edge))[..., None]
    sand = sand * (1 - wet * 0.3) + np.array([0.10, 0.16, 0.17]) * wet * 0.3
    m_sand = smooth(-0.004, 0.006, v - edge)[..., None]
    img = water * (1 - m_sand) + sand * m_sand
    img = img * (1 - lace[..., None] * 0.8) + np.array([0.9, 0.95, 0.95]) * lace[..., None] * 0.8
    img *= (0.82 + 0.18 * smooth(0.0, 0.12, v))[..., None]       # status bar legibility
    img += np.random.default_rng(3).normal(0, 0.01, (H, W, 1)).astype(np.float32)
    return np.clip(cv2.GaussianBlur(img, (0, 0), 0.7), 0, 1)

# ------------------------------------------------------------------ liquid glass
def liquid_glass(cv, mask, x, y, tint=(1, 1, 1), tint_a=0.06, blur=0, refr=30, dark=0.0,
                 shadow=True, rim=1.0, sheen=0.05, prism=True):
    """Pure liquid glass: sharp clear centre, thick lens edge that bends and splits the
    wallpaper (chromatic), double specular rim, corner glints, inner caustic glow, prism tint."""
    h, w = mask.shape
    if shadow:
        cv.shadow(mask, x, y, blur=max(10, min(h, w) // 9), alpha=0.20, dy=max(4, min(h, w) // 28))
    ew = float(np.clip(min(w, h) * 0.06, 4, 15))              # thin, clear border (iOS-like)
    refr = ew * 1.3
    pad = int(refr * 1.3 + blur * 3 + 6)
    X0, Y0 = max(0, x - pad), max(0, y - pad)
    X1, Y1 = min(cv.W, x + w + pad), min(cv.H, y + h + pad)
    src = cv.a[Y0:Y1, X0:X1].copy()
    if blur:
        src = cv2.GaussianBlur(src, (0, 0), blur)
    big = cv2.resize(mask, (w * 2, h * 2), interpolation=cv2.INTER_LINEAR)
    bigp = np.pad((big > 0.5).astype(np.uint8), 2)          # zero border so straight edges count as edges
    d = cv2.distanceTransform(bigp, cv2.DIST_L2, 5).astype(np.float32)[2:-2, 2:-2] / 2
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_AREA)
    t = np.clip(d / ew, 0, 1)
    ds = cv2.GaussianBlur(np.minimum(d, ew * 1.5), (0, 0), max(1.5, ew / 3))
    gy, gx = np.gradient(ds)
    n = np.sqrt(gx ** 2 + gy ** 2) + 1e-6
    nx, ny = gx / n, gy / n                                    # points inward
    prof = (1 - t) ** 1.25                                      # lens slope: steep at the rim
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cxm, cym = w / 2, h / 2
    mag = 0.01                                                # slight magnification in the middle
    bx = cxm + (xx - cxm) * (1 - mag) + (x - X0)
    by = cym + (yy - cym) * (1 - mag) + (y - Y0)
    out = np.zeros((h, w, 3), np.float32)
    for ch, k in enumerate((1.05, 1.0, 0.95)):                 # chromatic split at the edge
        disp = prof * refr * k
        mx = bx - nx * disp          # pull in light from just outside: the edge wraps the view
        my = by - ny * disp
        out[..., ch] = cv2.remap(np.ascontiguousarray(src[..., ch]), mx, my, cv2.INTER_LINEAR,
                                 borderMode=cv2.BORDER_REFLECT)
    g = out.mean(axis=2, keepdims=True)
    out = np.clip(g + (out - g) * 1.15, 0, 1) * 1.04 + 0.015
    body = out * (1 - tint_a) + np.array(tint, np.float32)[None, None] * tint_a
    if dark:
        body *= (1 - dark)
    # light direction (top-left) against the outward normal
    ox, oy = -nx, -ny
    L = np.array([-0.70, -0.72]); L /= np.linalg.norm(L)
    dot = ox * L[0] + oy * L[1]
    lit = np.clip(dot, 0, 1); back = np.clip(-dot, 0, 1)
    # inner caustic glow: light gathers on the far (bottom-right) inner edge, soft on top-left too
    glow = (1 - t) ** 2 * (0.06 + 0.14 * back ** 1.5 + 0.08 * lit)
    body = body + glow[..., None]
    # darker refraction line just inside the bevel (gives thickness)
    dl = np.exp(-((d - ew * 0.9) / max(1.0, ew * 0.12)) ** 2) * 0.06
    body = body * (1 - dl[..., None])
    vy = np.linspace(1, 0, h, dtype=np.float32)[:, None, None]
    body = body + sheen * vy ** 3
    if prism:
        cyan = np.array([0.62, 0.92, 1.0], np.float32); warm = np.array([1.0, 0.86, 0.95], np.float32)
        pa = ((1 - t) ** 2)[..., None] * 0.14
        pc = cyan * lit[..., None] + warm * back[..., None] + 0.8 * (1 - lit - back)[..., None]
        body = body * (1 - pa) + pc * pa
    cv.paste(np.clip(body, 0, 1), mask, x, y)
    if rim:
        r_out = np.exp(-((d - 0.9) / 0.85) ** 2)              # crisp hairline edge
        r_in = np.exp(-((d - ew * 0.55) / 0.8) ** 2)          # faint second line just inside
        a_out = 0.45 + 0.50 * lit ** 1.4 + 0.40 * back ** 2.2
        a_in = 0.06 + 0.16 * back ** 1.5 + 0.08 * lit
        glint = r_out * (lit ** 14 * 1.0 + back ** 18 * 0.7)
        glint = cv2.GaussianBlur(glint, (0, 0), 1.0)
        hl = np.clip(r_out * a_out + r_in * a_in + glint * 1.4, 0, 1) * mask * rim
        cv.paste(np.ones((h, w, 3), np.float32), hl, x, y)

def glass_text(cv, cx, cy, s, size, anchor='mm', weight='SemiBold'):
    """Refractive glass numerals for the lock screen and home clock."""
    f = font(weight, size, display=True)
    bb = ImageDraw.Draw(Image.new('L', (1, 1))).textbbox((0, 0), s, font=f, anchor=anchor)
    pad = 20
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    L = Image.new('L', (w * 3, h * 3), 0)
    ImageDraw.Draw(L).text(((pad - bb[0]) * 3, (pad - bb[1]) * 3), s, font=font(weight, size * 3, True),
                           fill=255, anchor=anchor)
    m = np.asarray(L.resize((w, h), Image.LANCZOS), np.float32) / 255
    x, y = int(cx + bb[0] - pad), int(cy + bb[1] - pad)
    cv.shadow(m, x, y, blur=10, alpha=0.22, dy=6)
    liquid_glass(cv, m, x, y, tint_a=0.22, blur=0, refr=12, shadow=False, rim=1.0, sheen=0.12, prism=True)
    # light frost so the numerals stay readable, lighter at the top
    vy = np.linspace(0.42, 0.22, h, dtype=np.float32)[:, None]
    cv.fill(m * vy, x, y, WHITE, 1.0)

# ------------------------------------------------------------------ jelly glyph
def jelly(cv, cx, cy, name, size, c_top, c_bot, alpha=0.92, shadow=0.45):
    M = glyph_mask(name, size)
    jelly_mask(cv, M, int(cx - M.shape[1] / 2), int(cy - M.shape[0] / 2), size, c_top, c_bot, alpha, shadow)

def jelly_mask(cv, M, x, y, size, c_top, c_bot, alpha=0.92, shadow=0.45):
    h, w = M.shape
    c0 = np.array(c_top, np.float32) / 255; c1 = np.array(c_bot, np.float32) / 255
    if shadow:
        sm = cv2.GaussianBlur(M, (0, 0), max(1, size / 16))
        cv.paste(np.zeros((h, w, 3), np.float32), sm * shadow * 0.6, x, y + max(2, size // 18))
    big = cv2.resize(M, (w * 2, h * 2))
    dist = cv2.distanceTransform((big > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    dist = cv2.resize(dist, (w, h)).astype(np.float32) / 2
    hf = np.sin(np.clip(dist / max(2.0, size * 0.08), 0, 1) * np.pi / 2)
    hf = cv2.GaussianBlur(hf, (0, 0), max(1, size / 100))
    gy, gx = np.gradient(hf * size * 0.06)
    nl = np.sqrt(gx ** 2 + gy ** 2 + 1)
    nx, ny, nz = -gx / nl, -gy / nl, 1 / nl
    Lv = np.array([-0.45, -0.65, 0.62]); Lv /= np.linalg.norm(Lv)
    diff = np.clip(nx * Lv[0] + ny * Lv[1] + nz * Lv[2], 0, 1)
    Hh = Lv + np.array([0, 0, 1.0]); Hh /= np.linalg.norm(Hh)
    spec = np.clip(nx * Hh[0] + ny * Hh[1] + nz * Hh[2], 0, 1) ** 36
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    col = np.broadcast_to(c0 * (1 - t) + c1 * t, (h, w, 3)).copy()
    col = col * (0.70 + 0.42 * diff[..., None]) + hf[..., None] * 0.08
    edge = (1 - hf) * np.clip(nx * 0.7 + ny * 0.7, 0, 1)
    col = col * (1 - edge[..., None] * 0.25) + spec[..., None] * 0.85
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    streak = np.exp(-(((xx - w * 0.36) / (w * 0.24)) ** 2 + ((yy - h * 0.30) / (h * 0.13)) ** 2)) * hf
    col = col + streak[..., None] * 0.22
    cv.paste(np.clip(col, 0, 1), M * alpha, x, y)

# ------------------------------------------------------------------ vivid glass icons
def grad_field(s, stops, angle=45):
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32) / s
    a = np.deg2rad(angle)
    t = np.clip((xx * np.cos(a) + yy * np.sin(a)) / (abs(np.cos(a)) + abs(np.sin(a))), 0, 1)
    cols = [np.array(c, np.float32) / 255 for c in stops]
    k = len(cols) - 1
    seg = np.minimum((t * k).astype(int), k - 1)
    f = (t * k - seg)[..., None]
    c0 = np.stack(cols)[seg]; c1 = np.stack(cols)[seg + 1]
    return c0 * (1 - f) + c1 * f

def tile(cv, x, y, s, stops, angle=60):
    m = np.zeros((s, s), np.float32); p = max(2, s // 60)
    m[p:s - p, p:s - p] = squircle_mask(s - 2 * p, s - 2 * p, n=5.0)
    cv.shadow(m, x, y, blur=max(6, s // 10), alpha=0.32, dy=max(3, s // 24))
    col = grad_field(s, stops, angle)
    # glossy translucent body: soft top-left glow, slightly deeper bottom-right
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32) / s
    glow = np.exp(-(((xx - 0.30) / 0.45) ** 2 + ((yy - 0.18) / 0.32) ** 2))
    col = col + glow[..., None] * 0.20
    col = col * (1 - 0.14 * np.clip(xx + yy - 1.1, 0, 1)[..., None])
    cv.paste(np.clip(col, 0, 1), m, x, y)
    # bevel: bright rim top-left, softer bottom-right, inner caustic line
    ang = np.arctan2(yy - 0.5, xx - 0.5)
    light = 0.30 + 0.70 * np.clip(np.cos(ang + 2.3), 0, 1) ** 1.2 + 0.45 * np.clip(np.cos(ang - 0.8), 0, 1) ** 2.2
    r = ring_from(m, max(1.5, s / 55))
    cv.paste(np.ones((s, s, 3), np.float32), r * np.clip(light, 0, 1) * 0.85, x, y)
    inner = ring_from(m, max(3, s / 16)) - ring_from(m, max(1.5, s / 40))
    cv.paste(np.ones((s, s, 3), np.float32), np.clip(inner, 0, 1) * 0.12, x, y)
    # small specular glint top-left
    gl = np.exp(-(((xx - 0.17) / 0.07) ** 2 + ((yy - 0.12) / 0.035) ** 2))
    cv.paste(np.ones((s, s, 3), np.float32), gl * m * 0.55, x, y)
    return m

def lighten(c, k=0.55):
    return tuple(int(v + (255 - v) * k) for v in c)

def ic_glyph(stops, glyph, gs=0.58, angle=60, gtop=None, gbot=None, dy=0.0):
    def f(cv, x, y, s):
        tile(cv, x, y, s, stops, angle)
        top = gtop or lighten(stops[0], 0.75)
        bot = gbot or lighten(stops[-1], 0.35)
        jelly(cv, x + s / 2, y + s / 2 + s * dy + 1, glyph, int(s * gs), top, bot, alpha=0.90)
    return f

def ic_calendar(cv, x, y, s, day='31'):
    tile(cv, x, y, s, [(250, 251, 253), (214, 220, 230)], 70)
    hw, hh = int(s * 0.60), int(s * 0.17)
    hx, hy = int(x + s * 0.20), int(y + s * 0.20)
    body = rrect_mask(hw, int(s * 0.58), int(s * 0.09))
    cv.shadow(body, hx, hy, blur=max(3, s // 30), alpha=0.18, dy=2)
    cv.fill(body, hx, hy, (248, 249, 251))
    hdr = rrect_mask(hw, hh + int(s * 0.06), int(s * 0.09))[:hh]
    cv.fill(hdr, hx, hy, (238, 70, 70))
    cv.fill(rrect_mask(hw, max(2, hh // 3), max(1, hh // 6)), hx, hy, (255, 140, 130), 0.6)
    for k in (0.32, 0.68):
        cv.fill(rrect_mask(max(4, s // 30), max(8, s // 10), max(2, s // 60)), int(hx + hw * k - s // 60), hy - s // 22, (200, 205, 215))
    cv.text((x + s / 2, y + s * 0.60), day, font('Bold', int(s * 0.32), True), fill=(52, 58, 72), anchor='mm')

def ic_clock(cv, x, y, s):
    tile(cv, x, y, s, [(70, 74, 150), (30, 30, 82)], 60)
    d = int(s * 0.70); fx, fy = int(x + (s - d) / 2), int(y + (s - d) / 2)
    face = circle_mask(d)
    liquid_glass(cv, face, fx, fy, tint=(0.35, 0.38, 0.62), tint_a=0.35, blur=1, refr=6, shadow=False, rim=0.9, prism=False)
    c = (x + s / 2, y + s / 2)
    im = Image.new('L', (s * 3, s * 3), 0); dr = ImageDraw.Draw(im)
    for k in range(12):
        a = np.deg2rad(k * 30)
        r0, r1 = d * 0.40, d * (0.33 if k % 3 == 0 else 0.36)
        dr.line([(s * 1.5 + np.sin(a) * r0 * 3, s * 1.5 - np.cos(a) * r0 * 3), (s * 1.5 + np.sin(a) * r1 * 3, s * 1.5 - np.cos(a) * r1 * 3)],
                fill=255, width=max(3, s // 22))
    ticks = np.asarray(im.resize((s, s), Image.LANCZOS), np.float32) / 255
    cv.fill(ticks, x, y, (190, 200, 240), 0.9)
    im = Image.new('L', (s * 3, s * 3), 0); dr = ImageDraw.Draw(im)
    dr.line([(s * 1.5, s * 1.5), (s * 1.5 - d * 0.20 * 3, s * 1.5 - d * 0.10 * 3)], fill=255, width=max(4, s // 14))
    hand = np.asarray(im.resize((s, s), Image.LANCZOS), np.float32) / 255
    cv.fill(hand, x, y, (235, 240, 255))
    im = Image.new('L', (s * 3, s * 3), 0); dr = ImageDraw.Draw(im)
    dr.line([(s * 1.5, s * 1.5), (s * 1.5 + d * 0.28 * 3, s * 1.5 - d * 0.18 * 3)], fill=255, width=max(3, s // 20))
    hand = np.asarray(im.resize((s, s), Image.LANCZOS), np.float32) / 255
    cv.fill(hand, x, y, (110, 235, 245))
    cd = max(6, s // 14); cv.fill(circle_mask(cd), int(c[0] - cd / 2), int(c[1] - cd / 2), (110, 235, 245))

def ic_calc(cv, x, y, s):
    tile(cv, x, y, s, [(48, 150, 160), (22, 72, 110)], 60)
    k = int(s * 0.29); g = int(s * 0.06); ox = int(x + (s - 2 * k - g) / 2); oy = int(y + (s - 2 * k - g) / 2)
    syms = ['+', '\u2212', '\u00d7', '=']
    for i in range(4):
        bx, by = ox + (i % 2) * (k + g), oy + (i // 2) * (k + g)
        m = rrect_mask(k, k, int(k * 0.26))
        liquid_glass(cv, m, bx, by, tint_a=0.22, blur=1, refr=4, shadow=False, rim=0.8, prism=False)
        cv.text((bx + k / 2, by + k / 2 - 2), syms[i], font('SemiBold', int(k * 0.72)), fill=(240, 252, 255), anchor='mm')

def ic_camera(cv, x, y, s):
    tile(cv, x, y, s, [(255, 120, 120), (250, 160, 170), (90, 210, 215), (60, 180, 230)], 0)
    d = int(s * 0.62); lx, ly = int(x + (s - d) / 2), int(y + (s - d) / 2)
    ring = circle_mask(d)
    liquid_glass(cv, ring, lx, ly, tint_a=0.40, blur=1, refr=6, shadow=True, rim=1.0, prism=False)
    d2 = int(d * 0.68); x2, y2 = int(x + (s - d2) / 2), int(y + (s - d2) / 2)
    m2 = circle_mask(d2)
    yy, xx = np.mgrid[0:d2, 0:d2].astype(np.float32) / d2
    rr = np.sqrt((xx - 0.55) ** 2 + (yy - 0.6) ** 2)
    lens = np.array([0.10, 0.12, 0.30]) * (1 - rr[..., None]) + np.array([0.02, 0.02, 0.08]) * rr[..., None]
    lens = lens + np.exp(-((rr - 0.30) / 0.05) ** 2)[..., None] * np.array([0.25, 0.30, 0.65]) * 0.6
    cv.paste(np.clip(lens, 0, 1), m2, x2, y2)
    for (gx, gy, gr, a) in [(0.34, 0.32, 0.10, 0.85), (0.62, 0.66, 0.05, 0.5)]:
        gm = circle_mask(max(3, int(d2 * gr * 2)))
        cv.fill(cv2.GaussianBlur(gm, (0, 0), 1), int(x2 + d2 * gx - gm.shape[0] / 2), int(y2 + d2 * gy - gm.shape[0] / 2), WHITE, a)
    dd = max(4, s // 16); cv.fill(circle_mask(dd), int(x + s * 0.78), int(y + s * 0.13), (255, 255, 255), 0.55)

def ic_gallery(cv, x, y, s):
    tile(cv, x, y, s, [(252, 252, 254), (218, 224, 234)], 70)
    jelly(cv, x + s * 0.62, y + s * 0.34, 'circle', int(s * 0.30), (255, 220, 110), (255, 150, 40), alpha=0.95, shadow=0.3)
    jelly(cv, x + s * 0.50, y + s * 0.58, 'landscape', int(s * 0.70), (120, 225, 210), (40, 140, 220), alpha=0.92)

def ic_weather(cv, x, y, s):
    tile(cv, x, y, s, [(110, 205, 255), (40, 120, 240)], 70)
    jelly(cv, x + s * 0.64, y + s * 0.36, 'sunny', int(s * 0.46), (255, 235, 120), (255, 170, 30), alpha=0.97, shadow=0.3)
    jelly(cv, x + s * 0.44, y + s * 0.55, 'cloud', int(s * 0.62), (255, 255, 255), (200, 228, 255), alpha=0.88)
    for k in (0.32, 0.46, 0.60):
        jelly(cv, x + s * k, y + s * 0.80, 'water_drop', int(s * 0.14), (210, 240, 255), (120, 190, 255), alpha=0.9, shadow=0.2)

ICONS = {
    'Phone': ic_glyph([(110, 240, 120), (30, 180, 80)], 'call'),
    'Messages': ic_glyph([(90, 220, 240), (40, 130, 240)], 'forum'),
    'Camera': ic_camera,
    'Gallery': ic_gallery,
    'Settings': ic_glyph([(110, 120, 240), (80, 60, 200)], 'settings', gs=0.66),
    'Browser': ic_glyph([(60, 215, 200), (30, 120, 235)], 'language', gs=0.62),
    'Music': ic_glyph([(255, 100, 140), (170, 80, 240)], 'headphones', gs=0.60),
    'Mail': ic_glyph([(80, 180, 255), (30, 100, 240)], 'mail', gs=0.62),
    'Calendar': ic_calendar,
    'Clock': ic_clock,
    'Weather': ic_weather,
    'Notes': ic_glyph([(255, 215, 90), (240, 170, 30)], 'edit_note', gs=0.64, gtop=(255, 252, 235), gbot=(255, 225, 150)),
    'Files': ic_glyph([(255, 190, 80), (245, 130, 30)], 'folder_open', gs=0.64, gtop=(255, 245, 210), gbot=(255, 200, 110)),
    'Calculator': ic_calc,
    'Security': ic_glyph([(60, 200, 130), (20, 130, 110)], 'verified_user', gs=0.62),
    'Themes': ic_glyph([(255, 90, 160), (190, 90, 255), (80, 190, 255), (90, 230, 170)], 'palette', gs=0.62, angle=45,
                       gtop=(255, 245, 250), gbot=(225, 215, 255)),
}

def icon(cv, name, x, y, s, label=True, lab_col=WHITE, lab_size=36):
    ICONS[name](cv, int(x), int(y), int(s))
    if label:
        cv.text((x + s / 2, y + s + 34), name, font('Medium', lab_size), fill=lab_col, anchor='mm',
                shadow=0.9 if lab_col == WHITE else 0)

# ------------------------------------------------------------------ chrome
def status(cv, time='19:26', col=WHITE, pct=None):
    cv.text((70, 66), time, font('SemiBold', 40), fill=col, anchor='lm', shadow=0.3)
    cv.fill(circle_mask(34), W // 2 - 17, 49, (0, 0, 0), 1.0)          # punch-hole camera
    xr = W - 70
    if pct:
        cv.text((xr, 66), pct, font('SemiBold', 36), fill=col, anchor='rm'); xr -= 92
    bx, by = xr - 62, 53
    cv.fill(rrect_mask(58, 27, 9), bx, by, col, 0.35)
    cv.fill(rrect_mask(48, 27, 9), bx, by, col, 1.0)
    cv.fill(rrect_mask(4, 10, 2), bx + 61, by + 9, col, 0.45)
    cv.glyph(bx - 40, 66, 'wifi', 42, fill=col)
    cv.glyph(bx - 96, 66, 'signal_cellular_alt', 42, fill=col)

def home_bar(cv, a=0.9):
    cv.fill(rrect_mask(280, 11, 6), W // 2 - 140, 2356, WHITE, a)

def label(cv, xy, s, size=36, weight='Medium', col=WHITE, alpha=1.0, anchor='la', shadow=0.35):
    cv.text(xy, s, font(weight, size), fill=col, alpha=alpha, anchor=anchor, shadow=shadow)


# =====================================================================================
#                                  THEME BUILDER
# =====================================================================================
# Everything below turns the drawing code above into a HyperOS theme:
#   theme/LiquidGlass27/        flat theme source (the layout HyperOS Theme Editor projects use)
#   dist/LiquidGlass27.mtz      installable package for HyperOS 3 (uiVersion 17, adapter 3.3)
#   dist/LiquidGlass27_HyperOS2.mtz   same theme marked for HyperOS 2 (uiVersion 16, adapter 2.1)
#
# File names, theme value names and lock screen / widget (MAML) elements are only ones seen in
# real, public HyperOS 2/3 theme packages. Nothing here can make HyperOS draw live blur or
# bend the wallpaper: every glass part is a still, semi-transparent image.

import io, json, shutil, zipfile, argparse

# ------------------------------------------------------------------ easy settings
THEME_NAME = 'Liquid Glass 27'
AUTHOR = 'Limbu'
VERSION = '1.0'
DESCRIPTION = ('Clear liquid glass theme: thin bright glass edges, vivid glossy icons, a glass clock '
               'widget, a glass lock screen clock and an ocean and black sand wallpaper.')
ACCENT = '#FF4CC9F0'          # cyan accent (switches, Control Center "on" tiles)
ACCENT_SOFT = '#FFEAF8FF'     # cyan-white (sliders, active tile fill)
GLASS_TINT = 0.10             # 0.04 = very clear ... 0.30 = milky. Used by every glass part.
GLASS_SMOKE = 0.42            # dark smoke behind white text on notification cards (readability)
WALLPAPER = None              # path to your own 1080x2400 jpg, or None for the built-in ocean

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SRC = os.path.join(REPO, 'theme', 'LiquidGlass27')
DIST = os.path.join(REPO, 'dist')
SAMPLES = os.path.join(REPO, 'samples')
ZIP_TIME = (2026, 12, 31, 0, 0, 0)

def hexc(c):
    return '#FF%02X%02X%02X' % tuple(c)

# ------------------------------------------------------------------ RGBA from two renders
def render_rgba(w, h, draw):
    """Draw the same thing on black and on white, then recover colour + alpha.
    Works for anything the canvas code does over a plain background (shadows included)."""
    out = []
    for bgv in (0.0, 1.0):
        cv = Canvas(np.full((h, w, 3), bgv, np.float32))
        draw(cv)
        out.append(np.clip(cv.a, 0, 1))
    b, wht = out
    a = np.clip(1 - (wht - b).mean(axis=2), 0, 1)
    rgb = np.where(a[..., None] > 1e-4, b / np.maximum(a[..., None], 1e-4), 0)
    return np.dstack([np.clip(rgb, 0, 1), a])

def save_png(rgba, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(path, optimize=True)

def nine_patch(rgba, stretch_x, stretch_y, pad_x, pad_y):
    """Add the 1px Android nine-patch frame. stretch_* and pad_* are (start, end) in content pixels."""
    h, w = rgba.shape[:2]
    out = np.zeros((h + 2, w + 2, 4), np.uint8)
    out[1:-1, 1:-1] = (np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8)
    k = np.array([0, 0, 0, 255], np.uint8)
    out[0, 1 + stretch_x[0]:1 + stretch_x[1]] = k     # top: horizontal stretch
    out[1 + stretch_y[0]:1 + stretch_y[1], 0] = k     # left: vertical stretch
    out[-1, 1 + pad_x[0]:1 + pad_x[1]] = k            # bottom: horizontal content area
    out[1 + pad_y[0]:1 + pad_y[1], -1] = k            # right: vertical content area
    return out

def save_9(rgba, path, sx, sy, px, py):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(nine_patch(rgba, sx, sy, px, py), 'RGBA').save(path, optimize=True)

def glass_part(w, h, r, tint=None, tint_a=None, smoke=0.0, fill=None, fill_a=0.0, margin=6, circle=False):
    """A still liquid-glass shape (rounded rect or circle) as RGBA, with room for its soft shadow."""
    tint_a = GLASS_TINT if tint_a is None else tint_a
    W, H = w + 2 * margin, h + 2 * margin
    m = circle_mask(w) if circle else rrect_mask(w, h, r)
    def draw(cv):
        liquid_glass(cv, m, margin, margin, tint=tint or (1, 1, 1), tint_a=tint_a, refr=8, shadow=True)
        if smoke:
            cv.fill(m, margin, margin, (8, 20, 26), smoke)
            r2 = ring_from(m, 1.6)
            cv.paste(np.ones(m.shape + (3,), np.float32), r2 * 0.75, margin, margin)
        if fill is not None:
            cv.fill(m, margin, margin, fill, fill_a)
            cv.paste(np.ones(m.shape + (3,), np.float32), ring_from(m, 1.6) * 0.6, margin, margin)
    return render_rgba(W, H, draw)

# ------------------------------------------------------------------ icons
# extra designs for system apps beyond the 16 shown on the sample sheet
def ic_calendar_nodate(cv, x, y, s):
    ic_calendar(cv, x, y, s, day='')
    k = int(s * 0.085); g = int(s * 0.045)
    ox = int(x + s / 2 - (3 * k + 2 * g) / 2); oy = int(y + s * 0.46)
    for i in range(6):
        cx, cy = ox + (i % 3) * (k + g), oy + (i // 3) * (k + g)
        cv.fill(rrect_mask(k, k, k // 3), cx, cy, (238, 70, 70) if i == 4 else (150, 160, 178), 0.95)

EXTRA = {
    'Contacts': ic_glyph([(150, 175, 205), (90, 110, 150)], 'person', gs=0.62),
    'Recorder': ic_glyph([(255, 110, 120), (215, 40, 70)], 'mic', gs=0.60),
    'Compass': ic_glyph([(70, 80, 110), (28, 30, 50)], 'explore', gs=0.66, gtop=(255, 150, 150), gbot=(230, 60, 70)),
    'Scanner': ic_glyph([(80, 220, 210), (30, 140, 190)], 'qr_code_scanner', gs=0.60),
    'Video': ic_glyph([(170, 120, 255), (100, 60, 230)], 'play_circle', gs=0.64),
    'Remote': ic_glyph([(150, 130, 255), (80, 70, 210)], 'settings_remote', gs=0.62),
    'Radio': ic_glyph([(255, 170, 90), (240, 100, 40)], 'radio', gs=0.62),
    'Downloads': ic_glyph([(90, 190, 255), (40, 110, 240)], 'download', gs=0.62),
    'Service': ic_glyph([(90, 220, 160), (30, 160, 120)], 'support_agent', gs=0.62),
    'Feedback': ic_glyph([(255, 170, 110), (235, 95, 50)], 'bug_report', gs=0.62),
    'Games': ic_glyph([(180, 120, 255), (110, 60, 235)], 'sports_esports', gs=0.62),
    'Smart Home': ic_glyph([(255, 190, 100), (240, 120, 40)], 'home', gs=0.62),
    'Mover': ic_glyph([(110, 220, 255), (30, 140, 230)], 'swap_horiz', gs=0.62),
    'GetApps': ic_glyph([(255, 160, 90), (245, 95, 60)], 'shopping_bag', gs=0.60),
    'Store': ic_glyph([(255, 140, 110), (235, 75, 70)], 'storefront', gs=0.60),
    'Community': ic_glyph([(110, 200, 255), (60, 120, 240)], 'groups', gs=0.62),
    'Fitness': ic_glyph([(120, 235, 170), (30, 175, 130)], 'monitor_heart', gs=0.62),
    'Top Island': ic_glyph([(170, 150, 255), (110, 70, 240)], 'toggle_on', gs=0.62),
    'Calendar': ic_calendar_nodate,   # the stock icon can't follow the date once themed, so no number
}
DESIGNS = dict(ICONS); DESIGNS.update(EXTRA)

# design -> package names (all seen in real HyperOS theme icon folders, except Top Island,
# which is the user's own app)
PACKAGES = {
    'Phone': ['com.android.contacts.activities.TwelveKeyDialer', 'com.android.incallui', 'com.android.dialer', 'com.miui.dialer'],
    'Contacts': ['com.android.contacts', 'com.miui.contacts'],
    'Messages': ['com.android.mms', 'com.android.messaging'],
    'Camera': ['com.android.camera'],
    'Gallery': ['com.miui.gallery'],
    'Settings': ['com.android.settings', 'com.xiaomi.misettings'],
    'Browser': ['com.mi.globalbrowser', 'com.android.browser'],
    'Clock': ['com.android.deskclock'],
    'Calendar': ['com.xiaomi.calendar', 'com.android.calendar'],
    'Music': ['com.miui.player', 'com.android.music'],
    'Weather': ['com.miui.weather2'],
    'Notes': ['com.miui.notes'],
    'Files': ['com.mi.android.globalFileexplorer', 'com.android.fileexplorer'],
    'Mail': ['com.android.email'],
    'Calculator': ['com.miui.calculator', 'com.android.calculator2'],
    'Themes': ['com.android.thememanager'],
    'Security': ['com.miui.securitycenter', 'com.miui.securitycenter.Main', 'com.miui.securitycenter.MainActivity'],
    'Recorder': ['com.miui.soundrecorder', 'com.android.soundrecorder'],
    'Compass': ['com.miui.compass'],
    'Scanner': ['com.xiaomi.scanner', 'com.miui.barcodescanner'],
    'Video': ['com.miui.videoplayer'],
    'Remote': ['com.duokan.phone.remotecontroller'],
    'Radio': ['com.miui.fm', 'com.miui.fmradio', 'com.miui.fmservice'],
    'Downloads': ['com.android.providers.downloads.ui', 'com.android.providers.downloads'],
    'Service': ['com.miui.miservice'],
    'Feedback': ['com.miui.bugreport'],
    'Games': ['com.xiaomi.glgm', 'com.xiaomi.gamecenter'],
    'Smart Home': ['com.xiaomi.smarthome'],
    'Mover': ['com.miui.huanji'],
    'GetApps': ['com.xiaomi.mipicks', 'com.xiaomi.market'],
    'Store': ['com.mi.global.shop'],
    'Community': ['com.mi.global.bbs'],
    'Fitness': ['com.mi.health'],
    'Top Island': ['com.limbu.topisland'],
}
ICON = 512

def make_icons(out):
    res = f'{out}/res/drawable-xxhdpi'
    os.makedirs(res, exist_ok=True)
    m = int(ICON * 0.055)                     # room for the soft shadow
    s = ICON - 2 * m
    n = 0
    for name, pkgs in PACKAGES.items():
        rgba = render_rgba(ICON, ICON, lambda cv, f=DESIGNS[name]: f(cv, m, m, s))
        for p in pkgs:
            save_png(rgba, f'{res}/{p}.png'); n += 1
    # fallback for every other app: HyperOS cuts the app's own icon with icon_mask,
    # puts it on icon_background and lays icon_border (and icon_pattern) on top.
    sq = np.zeros((ICON, ICON), np.float32); sq[m:m + s, m:m + s] = squircle_mask(s, s, n=5.0)
    mask = np.dstack([np.ones((ICON, ICON, 3), np.float32), sq]); save_png(mask, f'{res}/icon_mask.png')
    def bgdraw(cv):
        liquid_glass(cv, sq[m:m + s, m:m + s], m, m, tint_a=0.16, refr=8, shadow=True)
    save_png(render_rgba(ICON, ICON, bgdraw), f'{res}/icon_background.png')
    yy, xx = np.mgrid[0:ICON, 0:ICON].astype(np.float32) / ICON
    ang = np.arctan2(yy - 0.5, xx - 0.5)
    light = 0.35 + 0.65 * np.clip(np.cos(ang + 2.3), 0, 1) ** 1.2 + 0.45 * np.clip(np.cos(ang - 0.8), 0, 1) ** 2.2
    rim = ring_from(sq, 3.0) * np.clip(light, 0, 1)
    save_png(np.dstack([np.ones((ICON, ICON, 3), np.float32), rim * 0.9]), f'{res}/icon_border.png')
    glint = np.exp(-(((xx - 0.22) / 0.09) ** 2 + ((yy - 0.15) / 0.045) ** 2))
    sheen = np.exp(-(((xx - 0.35) / 0.40) ** 2 + ((yy - 0.17) / 0.20) ** 2)) * 0.16
    save_png(np.dstack([np.ones((ICON, ICON, 3), np.float32), np.clip(glint * 0.55 + sheen, 0, 1) * sq]),
             f'{res}/icon_pattern.png')
    write(f'{out}/transform_config.xml', '''<?xml version="1.0" encoding="UTF-8"?>
<IconTransform>
    <PointsMapping>
        <Point fromX="0" fromY="0" toX="0" toY="0"/>
        <Point fromX="0" fromY="90" toX="0" toY="90"/>
        <Point fromX="90" fromY="90" toX="90" toY="90"/>
        <Point fromX="90" fromY="0" toX="90" toY="0"/>
    </PointsMapping>
</IconTransform>
''')
    return n

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8').write(text)

def values(entries, template=True):
    head = '<MIUI_Theme_Values template="LightTemplate">' if template else '<MIUI_Theme_Values>'
    body = ''.join(f'  <{t} name="{n}" >{v}</{t}>\n' for t, n, v in entries)
    return f'<?xml version="1.0" encoding="utf-8"?>\n{head}\n{body}</MIUI_Theme_Values>\n'

def fallback(pairs):
    body = ''.join(f'    <drawable name="{a}">{b}</drawable>\n' for a, b in pairs)
    return ("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<MIUI_Theme_Values>\n"
            f'{body}</MIUI_Theme_Values>\n')

# ------------------------------------------------------------------ home screen
def make_home(out):
    res = f'{out}/res/drawable-xxhdpi'
    w, h = 494, 129                          # 504 x 139 with shadow margin + nine-patch frame
    pill = glass_part(w, h, h // 2, margin=4)
    H, W = pill.shape[:2]
    save_9(pill, f'{res}/bg_search_bar_light.9.png', (H // 2 + 8, W - H // 2 - 8), (H // 2 - 12, H // 2 + 12),
           (46, W - 46), (26, H - 26))
    write(f'{out}/theme_fallback.xml', fallback([('bg_search_bar_dark.9.png', 'bg_search_bar_light.9.png')]))
    write(f'{out}/theme_values.xml', values([
        ('color', 'icon_title_text_light', '#FFFFFFFF'),
        ('color', 'icon_title_text_dark', '#FFFFFFFF'),
        ('color', 'icon_message_text', '#FFFFFFFF'),
        ('color', 'icon_notification_message_bg_color', '#FFFF3B30'),
        ('color', 'task_manager_text', '#FFFFFFFF'),
        ('color', 'recent_tick_anim_color', ACCENT),
        ('color', 'miuix_color_blue_light_primary_default', ACCENT),
    ]))

# ------------------------------------------------------------------ 2x4 glass clock widget
def make_widget(out):
    w, h = 1060, 500
    def draw(cv):
        liquid_glass(cv, rrect_mask(w, h, 110), 10, 10, tint_a=GLASS_TINT, refr=8, shadow=True)
    save_png(render_rgba(w + 20, h + 20, draw), f'{out}/bg.png')
    write(f'{out}/description.xml', f'''<?xml version="1.0" encoding="UTF-8"?>
<MIUI-Theme>
	<title>{THEME_NAME} Glass Clock 2x4</title>
	<author>{AUTHOR}</author>
	<designer>{AUTHOR}</designer>
	<version>{VERSION}</version>
</MIUI-Theme>
''')
    write(f'{out}/manifest.xml', '''<?xml version="1.0" encoding="utf-8"?>
<!-- Liquid Glass 27: curved clear-glass clock widget (2x4). bg.png is the glass panel.
     Layered DateTime text (shadow + body + top highlight) gives the numerals a glassy edge. -->
<Clock version="1" screenWidth="1080" width="1080" height="520" frameRate="1" useVariableUpdater="DateTime.Minute,Battery">
    <Var name="vw" expression="#view_width" />
    <Var name="vh" expression="#view_height" />
    <Var name="vis" expression="gt(#view_width,0)*gt(#view_height,0)" />
    <!-- glassText: 255 = solid white numerals, lower = more see-through -->
    <Var name="glassText" expression="232" />
    <VariableBinders>
        <ContentProviderBinder name="WeatherService" uri="content://weather/actualWeatherData/1" columns="city_name,weather_type,description,temperature,tmphighs,tmplows" countName="hasweather">
            <Variable name="w_city" type="string" column="city_name"/>
            <Variable name="w_desc" type="string" column="description"/>
            <Variable name="w_tem" type="string" column="temperature"/>
        </ContentProviderBinder>
    </VariableBinders>
    <Image name="bg" x="0" y="0" w="#vw" h="#vh" src="bg.png" visibility="#vis" />
    <DateTime name="timeShadow" x="(#vw)*0.5" y="(#vh)*0.13+4" align="center" color="#FF0A1A20" alpha="70" size="(#vh)*0.44" formatExp="ifelse(#time_format,'HH:mm','hh:mm')" visibility="#vis" />
    <DateTime name="time" x="(#vw)*0.5" y="(#vh)*0.13" align="center" color="#FFFFFFFF" alpha="#glassText" size="(#vh)*0.44" formatExp="ifelse(#time_format,'HH:mm','hh:mm')" visibility="#vis" />
    <DateTime name="timeEdge" x="(#vw)*0.5" y="(#vh)*0.13-2" align="center" color="#FFEAF8FF" alpha="60" size="(#vh)*0.44" formatExp="ifelse(#time_format,'HH:mm','hh:mm')" visibility="#vis" />
    <DateTime name="date" x="(#vw)*0.47" y="(#vh)*0.70" align="right" color="#FFFFFFFF" alpha="240" size="(#vh)*0.085" formatExp="'EEEE, d MMM'" visibility="#vis" />
    <Text name="temp" x="(#vw)*0.53" y="(#vh)*0.70" align="left" color="#FFFFFFFF" alpha="240" size="(#vh)*0.085" textExp="@w_tem+'°  '+@w_city" visibility="#vis" />
    <Button name="open" x="0" y="0" w="#vw" h="#vh" visibility="#vis">
        <Triggers>
            <Trigger action="up">
                <IntentCommand action="android.intent.action.MAIN" category="android.intent.category.LAUNCHER" package="com.android.deskclock" />
            </Trigger>
        </Triggers>
    </Button>
    <ExternalCommands>
        <Trigger action="init">
            <BinderCommand name="WeatherService" command="refresh" />
        </Trigger>
        <Trigger action="resume">
            <BinderCommand name="WeatherService" command="refresh" />
        </Trigger>
    </ExternalCommands>
</Clock>
''')

# ------------------------------------------------------------------ lock screen (MAML)
LOCK_MAML = '''<?xml version="1.0" encoding="utf-8"?>
<!-- Liquid Glass 27 lock screen.
     Swap the wallpaper: replace art/bg.jpg (1080 x 2400).
     Glass strength: change the numbers in the "easy settings" Vars below.
     Notification cards on the lock screen are drawn by HyperOS itself (see com.android.systemui). -->
<Lockscreen version="2" screenWidth="1080" frameRate="60" useHardwareCanvas="true" useVariableUpdater="DateTime.Second" displayDesktop="false" transparentSurface="true">
    <!-- ===== easy settings ===== -->
    <!-- clockAlpha: 255 = solid white clock, ~200 = clearer glass -->
    <Var name="clockAlpha" expression="236"/>
    <!-- edgeAlpha: bright top edge on the clock digits (0 = off) -->
    <Var name="edgeAlpha" expression="70"/>
    <!-- glassAlpha: strength of the glass pill and buttons (255 = as drawn, 160 = fainter) -->
    <Var name="glassAlpha" expression="255"/>

    <Var name="liftR" expression="ifelse(gt(#touch_begin_y-#touch_y,8)*lt(abs(#touch_x-#touch_begin_x),44),min(#touch_begin_y-#touch_y,320),0)"/>
    <Var name="uS" expression="min(1,(#liftR/320))"/>
    <Var name="uY" expression="(#uS*260)"/>
    <Var name="hintA">
        <VariableAnimation loop="true">
            <Item value="0" time="0"/>
            <Item value="1" time="1500" easeType="SineEaseInOut"/>
            <Item value="0" time="3000" easeType="SineEaseInOut"/>
        </VariableAnimation>
    </Var>

    <VariableBinders>
        <ContentProviderBinder name="WeatherService" uri="content://weather/actualWeatherData/1" columns="city_name,weather_type,description,temperature,tmphighs,tmplows" countName="hasweather">
            <Variable name="w_city" type="string" column="city_name"/>
            <Variable name="w_desc" type="string" column="description"/>
            <Variable name="w_tem" type="string" column="temperature"/>
        </ContentProviderBinder>
    </VariableBinders>

    <ExternalCommands>
        <Trigger action="init">
            <BinderCommand name="WeatherService" command="refresh"/>
        </Trigger>
        <Trigger action="resume">
            <BinderCommand name="WeatherService" command="refresh"/>
        </Trigger>
    </ExternalCommands>

    <Unlocker name="unlock" haptic="false">
        <StartPoint x="0" y="120" w="1080" h="2280"/>
        <EndPoint x="0" y="-2400" w="1080" h="2280">
            <Path tolerance="1300">
                <Position x="0" y="0"/>
                <Position x="0" y="-2400"/>
            </Path>
        </EndPoint>
    </Unlocker>

    <Image name="bg" x="0" y="0" w="1080" h="2400" src="art/bg.jpg"/>

    <!-- large glass clock: soft shadow, white body, bright cyan-white top edge -->
    <DateTime name="timeShadow" x="(#screen_width/2)" y="(206-#uY)" align="center" size="250" color="#FF06141A" alpha="(64-#uS*40)" formatExp="ifelse(#time_format,'HH:mm','hh:mm')"/>
    <DateTime name="time" x="(#screen_width/2)" y="(200-#uY)" align="center" size="250" color="#FFFFFFFF" alpha="(#clockAlpha-#uS*120)" formatExp="ifelse(#time_format,'HH:mm','hh:mm')"/>
    <DateTime name="timeEdge" x="(#screen_width/2)" y="(197-#uY)" align="center" size="250" color="#FFEAF8FF" alpha="(#edgeAlpha*(1-#uS))" formatExp="ifelse(#time_format,'HH:mm','hh:mm')"/>
    <DateTime name="date" x="(#screen_width/2)" y="(470-#uY*0.95)" align="center" size="46" color="#FFFFFFFF" alpha="(240-#uS*130)" formatExp="'EEEE, d MMM'"/>

    <!-- date + weather glass pill -->
    <Image name="pill" x="300" y="(560-#uY*0.9)" w="480" h="104" src="art/pill.png" alpha="(#glassAlpha-#uS*120)"/>
    <Text name="wTem" x="(#screen_width/2)" y="(588-#uY*0.9)" align="center" size="38" color="#FFFFFFFF" alpha="(240-#uS*120)" textExp="@w_tem+'°  '+@w_desc"/>

    <Text name="hint" x="(#screen_width/2)" y="2250" align="center" color="#FFFFFFFF" size="26" alpha="((150+#hintA*80)*max(0,(1-#uS*2)))" text="Swipe up to unlock"/>

    <!-- bottom glass shortcuts -->
    <Image name="torchGlass" x="84" y="2064" w="132" h="132" src="art/circle.png" alpha="(#glassAlpha-#uS*200)"/>
    <Image name="torchIco" x="114" y="2094" w="72" h="72" src="art/torch.png" alpha="(250-#uS*180)"/>
    <Image name="camGlass" x="864" y="2064" w="132" h="132" src="art/circle.png" alpha="(#glassAlpha-#uS*200)"/>
    <Image name="camIco" x="894" y="2094" w="72" h="72" src="art/camera.png" alpha="(250-#uS*180)"/>

    <Button name="btnTorch" x="58" y="2038" w="184" h="184" haptic="false" interceptTouch="false">
        <Triggers>
            <Trigger action="up" condition="lt(abs(#touch_x-#touch_begin_x),32)*lt(abs(#touch_y-#touch_begin_y),32)">
                <IntentCommand action="miui.intent.action.TOGGLE_TORCH" broadcast="true">
                    <Extra name="miui.intent.extra.IS_TOGGLE" type="boolean" expression="1"/>
                </IntentCommand>
            </Trigger>
        </Triggers>
    </Button>

    <Button name="btnCamera" x="838" y="2038" w="184" h="184" haptic="false" interceptTouch="false">
        <Triggers>
            <Trigger action="up" condition="lt(abs(#touch_x-#touch_begin_x),32)*lt(abs(#touch_y-#touch_begin_y),32)">
                <IntentCommand action="android.media.action.STILL_IMAGE_CAMERA_SECURE" package="com.android.camera" class="com.android.camera.Camera">
                    <Extra name="StartActivityWhenLocked" type="boolean" expression="1"/>
                </IntentCommand>
            </Trigger>
        </Triggers>
    </Button>
</Lockscreen>
'''

def white_glyph(name, size):
    M = glyph_mask(name, size)
    h, w = M.shape
    rgba = np.zeros((size, size, 4), np.float32)
    y0, x0 = (size - h) // 2, (size - w) // 2
    ys, xs = max(0, -y0), max(0, -x0)
    sub = M[ys:ys + size, xs:xs + size]
    rgba[max(0, y0):max(0, y0) + sub.shape[0], max(0, x0):max(0, x0) + sub.shape[1], :3] = 1
    rgba[max(0, y0):max(0, y0) + sub.shape[0], max(0, x0):max(0, x0) + sub.shape[1], 3] = sub
    return rgba

def make_lockscreen(out, wall):
    art = f'{out}/advance/art'
    os.makedirs(art, exist_ok=True)
    Image.fromarray((wall * 255).astype(np.uint8)).save(f'{art}/bg.jpg', quality=93)
    save_png(glass_part(468, 92, 46, margin=6), f'{art}/pill.png')
    save_png(glass_part(120, 120, 60, margin=6, circle=True), f'{art}/circle.png')
    save_png(white_glyph('flashlight_on', 72), f'{art}/torch.png')
    save_png(white_glyph('photo_camera', 72), f'{art}/camera.png')
    write(f'{out}/advance/manifest.xml', LOCK_MAML)
    write(f'{out}/advance/main.xml', LOCK_MAML)       # real packages ship both, identical
    write(f'{out}/description.xml', f'''<?xml version="1.0" encoding="UTF-8"?>
<MIUI-Theme>
	<title>{THEME_NAME} Lock Screen</title>
	<author>{AUTHOR}</author>
	<designer>{AUTHOR}</designer>
	<version>{VERSION}</version>
</MIUI-Theme>
''')

# ------------------------------------------------------------------ notification shade
def make_systemui(out):
    res = f'{out}/res/drawable-xxhdpi'
    card = glass_part(712, 202, 66, smoke=GLASS_SMOKE, margin=5)      # 722 x 212 like real themes
    H, W = card.shape[:2]
    for n in ('notification_heads_up_bg.9.png', 'notification_item_bg.9.png'):
        save_9(card, f'{res}/{n}', (250, 470), (70, 140), (60, W - 60), (60, H - 50))
    write(f'{out}/theme_fallback.xml', "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<MIUI_Theme_Values />\n")
    write(f'{out}/theme_values.xml', values([
        ('color', 'notification_bg_color', '#6B0A1A20'),
        ('color', 'notification_primary_text_color_light', '#FFFFFFFF'),
        ('color', 'notification_secondary_text_color_light', '#CCFFFFFF'),
        ('color', 'notification_action_text_color', '#FFFFFFFF'),
        ('color', 'notification_time_color', '#B3FFFFFF'),
        ('color', 'notification_action_bg_color', '#26FFFFFF'),
        ('color', 'notification_heads_up_bg_stroke_color', '#66FFFFFF'),
        ('color', 'notification_progress_horizontal_progress_color', ACCENT),
        ('color', 'notification_progress_horizontal_bg_color', '#33FFFFFF'),
        ('color', 'notification_modal_ok_btn_blend_color', ACCENT),
        ('color', 'qs_control_header_clock_color', '#FFFFFFFF'),
        ('color', 'qs_control_header_date_color', '#E6FFFFFF'),
        ('color', 'control_center_detail_title_text_color', '#FFFFFFFF'),
        ('color', 'control_center_detail_item_title_text_color_n', '#FFFFFFFF'),
        ('color', 'control_center_detail_item_title_text_color_s', '#FFFFFFFF'),
        ('color', 'control_center_detail_item_summary_text_color_n', '#B3FFFFFF'),
        ('color', 'control_center_detail_item_summary_text_color_s', '#B3FFFFFF'),
        ('color', 'control_center_detail_item_selectable_background_color_s', ACCENT),
        ('color', 'control_center_detail_item_selectable_background_color_n', '#26FFFFFF'),
        ('color', 'control_center_detail_button_background_color_n', '#26FFFFFF'),
        ('color', 'control_center_detail_button_text_color', '#FFFFFFFF'),
        ('color', 'recent_tick_anim_color', ACCENT),
    ]))

def make_cc_plugin(out):
    res = f'{out}/res/drawable-xxhdpi'
    off = glass_part(420, 180, 70, margin=6)
    on = glass_part(420, 180, 70, margin=6, fill=(234, 248, 255), fill_a=0.78)
    H, W = off.shape[:2]
    for img, n in ((off, 'qs_card_cell_background_disabled.9.png'), (on, 'qs_card_cell_background_enabled.9.png')):
        save_9(img, f'{res}/{n}', (90, W - 90), (84, H - 84), (40, W - 40), (30, H - 30))
    write(f'{out}/theme_fallback.xml', fallback([
        ('qs_card_wifi_background_disabled.9.png', 'qs_card_cell_background_disabled.9.png'),
        ('qs_card_wifi_background_enabled.9.png', 'qs_card_cell_background_enabled.9.png'),
    ]))
    write(f'{out}/theme_values.xml', values([
        ('color', 'qs_card_enabled_color', ACCENT_SOFT),
        ('color', 'qs_enabled_color', ACCENT),
        ('color', 'qs_detail_enabled_color', ACCENT),
        ('color', 'qs_card_disabled_color', '#33FFFFFF'),
        ('color', 'qs_disabled_color', '#33FFFFFF'),
        ('color', 'qs_icon_disabled_color', '#FFFFFFFF'),
        ('color', 'qs_text_disabled_color', '#E6FFFFFF'),
        ('color', 'qs_card_primary_text_disabled_color', '#FFFFFFFF'),
        ('color', 'qs_card_secondary_text_disabled_color', '#B3FFFFFF'),
        ('color', 'toggle_slider_progress_color', ACCENT_SOFT),
        ('color', 'toggle_slider_detail_progress_color', ACCENT_SOFT),
        ('color', 'toggle_slider_progress_background_color', '#33FFFFFF'),
        ('color', 'miui_volume_color_accent', ACCENT_SOFT),
        ('color', 'miui_volume_expand_background_cc', '#33FFFFFF'),
        ('color', 'media_player_title_text_color', '#FFFFFFFF'),
        ('color', 'media_player_artist_text_color', '#B3FFFFFF'),
        ('color', 'miplay_detail_item_selected_color', ACCENT),
        ('color', 'miplay_volume_bar_primary_color', ACCENT_SOFT),
        ('color', 'miplay_media_progress_bar_foreground_primary_color', ACCENT_SOFT),
        ('color', 'secondary_panel_background_color', '#33FFFFFF'),
    ]))

# ------------------------------------------------------------------ Settings
def make_settings(out, wall):
    res = f'{out}/res/drawable-xxhdpi'
    # full-screen ocean behind Settings, softly blurred and darkened (real themes ship a
    # 1080 x 2400 window background the same way)
    bg = cv2.GaussianBlur(wall, (0, 0), 6) * 0.78
    rgba = np.dstack([bg, np.ones(bg.shape[:2], np.float32)])
    save_9(rgba, f'{res}/miuix_appcompat_settings_window_bg_light.9.png', (324, 757), (600, 1801), (0, 1080), (0, 2400))
    card = glass_part(300, 300, 66, margin=6, tint_a=GLASS_TINT)
    H, W = card.shape[:2]
    save_9(card, f'{res}/miuix_preference_card_group_background_light.9.png', (80, W - 80), (80, H - 80), (12, W - 12), (12, H - 12))
    pill = glass_part(120, 110, 55, margin=6, tint_a=GLASS_TINT + 0.04)
    H, W = pill.shape[:2]
    save_9(pill, f'{res}/miuix_appcompat_search_mode_edit_text_bg_light.9.png', (W // 2, W // 2 + 1), (H // 2, H // 2 + 1), (0, W), (0, H))
    write(f'{out}/theme_fallback.xml', fallback([
        ('miuix_appcompat_window_bg_light.9.png', 'miuix_appcompat_settings_window_bg_light.9.png'),
        ('miuix_preference_card_page_background_light.9.png', 'miuix_appcompat_settings_window_bg_light.9.png'),
        ('new_device_card_back_ground.9.png', 'miuix_preference_card_group_background_light.9.png'),
    ]))
    write(f'{out}/theme_values.xml', values([
        ('color', 'miuix_preference_primary_text_color_light', '#FFFFFFFF'),
        ('color', 'miuix_preference_primary_text_color_disable_light', '#66FFFFFF'),
        ('color', 'miuix_appcompat_list_text_color_normal_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_list_secondary_text_color_normal_light', '#B3FFFFFF'),
        ('color', 'list_secondary_text_color_normal_light', '#B3FFFFFF'),
        ('color', 'miuix_appcompat_action_bar_title_text_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_action_bar_subtitle_text_light', '#B3FFFFFF'),
        ('color', 'miuix_appcompat_action_title_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_edit_text_search_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_edit_text_search_hint_color_light', '#99FFFFFF'),
        ('color', 'miuix_appcompat_arrow_right_normal_fill_color_light', '#99FFFFFF'),
        ('color', 'miuix_appcompat_arrow_right_pressed_fill_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_checked_text_light', ACCENT),
        ('color', 'search_result_highlight', ACCENT),
        ('color', 'miuix_preference_card_group_background_color_light', '#1AFFFFFF'),
        ('color', 'card_view_background_color', '#1AFFFFFF'),
        ('color', 'list_card_background', '#00000000'),
        ('color', 'miuix_appcompat_sliding_button_bar_on_light', ACCENT),
        ('color', 'miuix_appcompat_sliding_button_bar_off_normal_color_light', '#33FFFFFF'),
        ('color', 'miuix_appcompat_sliding_button_bar_off_disabled_color_light', '#1AFFFFFF'),
        ('color', 'miuix_appcompat_sliding_btn_slider_on_normal_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_sliding_btn_slider_on_pressed_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_sliding_btn_slider_off_normal_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_sliding_btn_slider_off_pressed_color_light', '#FFFFFFFF'),
        ('color', 'miuix_appcompat_sliding_btn_slider_on_disable_color_light', '#B3FFFFFF'),
        ('color', 'miuix_appcompat_sliding_btn_slider_off_disable_color_light', '#B3FFFFFF'),
    ]))

# ------------------------------------------------------------------ framework accents
def make_framework(out):
    accent = [('color', 'system_accent1_600', ACCENT)]
    write(f'{out}/framework-res/theme_values.xml', values(accent))
    write(f'{out}/framework-res/nightmode/theme_values.xml', values(accent))

# ------------------------------------------------------------------ wallpapers + previews
def make_wallpapers(out, wall):
    os.makedirs(out, exist_ok=True)
    im = Image.fromarray((wall * 255).astype(np.uint8))
    im.save(f'{out}/default_wallpaper.jpg', quality=93)
    im.save(f'{out}/default_lock_wallpaper.jpg', quality=93)

def make_previews(out):
    os.makedirs(out, exist_ok=True)
    pairs = [('1_home_screen.jpg', 'preview_home_0.jpg'), ('3_lock_notifications.jpg', 'preview_lockscreen_0.jpg')]
    for a, b in pairs:
        p = os.path.join(SAMPLES, a)
        if os.path.exists(p):
            Image.open(p).convert('RGB').save(f'{out}/{b}', quality=88)
    p = os.path.join(SAMPLES, '2_icons.jpg')
    if os.path.exists(p):
        sheet = Image.open(p).convert('RGB')
        canvas = Image.new('RGB', (1080, 2400), (238, 241, 246))
        sheet.thumbnail((1080, 2400))
        canvas.paste(sheet, (0, (2400 - sheet.height) // 2))
        canvas.save(f'{out}/preview_icons_0.jpg', quality=88)

# ------------------------------------------------------------------ packaging
MODULES = ['com.android.settings', 'com.android.systemui', 'com.miui.home', 'miui.systemui.plugin', 'framework-res']

def description_xml(ui, adapter):
    mv = ''.join(f'{m}:0.0.2;' for m in MODULES)
    return f'''<?xml version="1.0" encoding="utf-8"?>
<MIUI-Theme>
	<title>{THEME_NAME}</title>
	<designer>{AUTHOR}</designer>
	<author>{AUTHOR}</author>
	<version>{VERSION}</version>
	<uiVersion>{ui}</uiVersion>
	<editorVersion>2.0.8</editorVersion>
	<resourceType>theme</resourceType>
	<description>{DESCRIPTION}</description>
	<moduleVersion>{mv}</moduleVersion>
	<miuiAdapterVersion>{adapter}</miuiAdapterVersion>
</MIUI-Theme>
'''

def _zinfo(name):
    zi = zipfile.ZipInfo(name, ZIP_TIME)
    zi.compress_type = zipfile.ZIP_DEFLATED
    zi.external_attr = 0o644 << 16
    return zi

def zip_folder(path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(path):
            dirs.sort()
            for f in sorted(files):
                full = os.path.join(base, f)
                z.writestr(_zinfo(os.path.relpath(full, path).replace(os.sep, '/')), open(full, 'rb').read())
    return buf.getvalue()

PLAIN = {'wallpaper', 'preview'}

def pack(out_path, ui, adapter):
    """Installable .mtz: description.xml at the root, wallpaper/ and preview/ as folders,
    every other part stored as a nested zip with the part's name (as in packages from the
    Xiaomi theme store)."""
    parts = sorted(p for p in os.listdir(SRC) if os.path.isdir(os.path.join(SRC, p)))
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(_zinfo('description.xml'), description_xml(ui, adapter))
        for p in parts:
            if p in PLAIN:
                for f in sorted(os.listdir(os.path.join(SRC, p))):
                    z.writestr(_zinfo(f'{p}/{f}'), open(os.path.join(SRC, p, f), 'rb').read())
            else:
                zi = zipfile.ZipInfo(p, ZIP_TIME); zi.compress_type = zipfile.ZIP_STORED
                zi.external_attr = 0o644 << 16
                z.writestr(zi, zip_folder(os.path.join(SRC, p)))

def pack_flat(out_path, ui, adapter):
    """Same theme as one flat zip (folders, no nested zips): the layout HyperOS Theme Editor
    projects use. Try this one if your phone refuses the main .mtz."""
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(_zinfo('description.xml'), description_xml(ui, adapter))
        for base, dirs, files in os.walk(SRC):
            dirs.sort()
            for f in sorted(files):
                full = os.path.join(base, f)
                rel = os.path.relpath(full, SRC).replace(os.sep, '/')
                if rel != 'description.xml':
                    z.writestr(_zinfo(rel), open(full, 'rb').read())

# ------------------------------------------------------------------ checks
def check_9patch(path):
    a = np.asarray(Image.open(path).convert('RGBA'))
    def marks(v):
        black = (v[:, 3] == 255) & (v[:, :3].sum(axis=1) == 0)
        clear = v[:, 3] == 0
        if not (black | clear).all():
            return None
        idx = np.where(black)[0]
        if len(idx) == 0 or (np.diff(idx) > 1).any():
            return None
        return idx.min(), idx.max() + 1
    edges = [a[0, 1:-1], a[1:-1, 0], a[-1, 1:-1], a[1:-1, -1]]
    corners_clear = all(a[y, x, 3] == 0 for y in (0, -1) for x in (0, -1))
    return all(marks(e) for e in edges) and corners_clear

def validate(mtz):
    import xml.etree.ElementTree as ET
    problems = []
    z = zipfile.ZipFile(mtz)
    names = z.namelist()
    if 'description.xml' not in names:
        problems.append('no description.xml')
    ET.fromstring(z.read('description.xml'))
    count = {'xml': 0, '9patch': 0, 'png': 0}
    for n in names:
        if n in PLAIN or '/' in n or n == 'description.xml':
            continue
        inner = zipfile.ZipFile(io.BytesIO(z.read(n)))
        if inner.testzip() is not None:
            problems.append(f'{n}: broken zip')
        for m in inner.namelist():
            data = inner.read(m)
            if m.endswith('.xml'):
                try:
                    ET.fromstring(data); count['xml'] += 1
                except ET.ParseError as e:
                    problems.append(f'{n}/{m}: {e}')
            elif m.endswith('.png'):
                im = Image.open(io.BytesIO(data)); im.load(); count['png'] += 1
                if m.endswith('.9.png'):
                    tmp = io.BytesIO(data)
                    if not check_9patch(tmp):
                        problems.append(f'{n}/{m}: bad nine-patch frame')
                    count['9patch'] += 1
    return problems, count

# ------------------------------------------------------------------ main
def build():
    for f in (GLYPH_FONT, INTER.format('Medium'), INTERD.format('Bold')):
        if not os.path.exists(f):
            sys.exit(f'Missing font: {f}\nSee tools/fonts/README.md for where to get the fonts.')
    shutil.rmtree(SRC, ignore_errors=True)
    os.makedirs(DIST, exist_ok=True)
    wall = (np.asarray(Image.open(WALLPAPER).convert('RGB').resize((W, H)), np.float32) / 255
            if WALLPAPER else wallpaper())
    n = make_icons(f'{SRC}/icons')
    make_home(f'{SRC}/com.miui.home')
    make_widget(f'{SRC}/clock_2x4')
    make_lockscreen(f'{SRC}/lockscreen', wall)
    make_systemui(f'{SRC}/com.android.systemui')
    make_cc_plugin(f'{SRC}/miui.systemui.plugin')
    make_settings(f'{SRC}/com.android.settings', wall)
    make_framework(SRC)
    make_wallpapers(f'{SRC}/wallpaper', wall)
    make_previews(f'{SRC}/preview')
    write(f'{SRC}/description.xml', description_xml(17, '3.3'))
    outs = [('LiquidGlass27.mtz', 17, '3.3'), ('LiquidGlass27_HyperOS2.mtz', 16, '2.1')]
    for name, ui, ad in outs:
        pack(os.path.join(DIST, name), ui, ad)
    pack_flat(os.path.join(DIST, 'LiquidGlass27_flat.mtz'), 17, '3.3')
    report = {'icon_files': n, 'designs': len(PACKAGES)}
    for name, _, _ in outs:
        probs, count = validate(os.path.join(DIST, name))
        report[name] = {'problems': probs, **count, 'bytes': os.path.getsize(os.path.join(DIST, name))}
    print(json.dumps(report, indent=2))
    return report

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Build the Liquid Glass 27 HyperOS theme')
    ap.add_argument('--wallpaper', help='your own 1080x2400 jpg instead of the built-in ocean')
    args = ap.parse_args()
    if args.wallpaper:
        WALLPAPER = args.wallpaper
    build()
