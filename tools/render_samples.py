#!/usr/bin/env python3
"""render_samples.py: draws the Liquid Glass 27 sample screens (home, icons, lock screen with
notifications, Control Center, Settings) into samples/. These are design renders: on a phone,
HyperOS draws its own layout and blur.

    python3 tools/render_samples.py [OUT_DIR]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_assets import *          # drawing library
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'samples')
os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------------ screens
def home(WALL):
    cv = Canvas(WALL.copy()); status(cv)
    # 2x4 curved clear-glass clock widget
    m = rrect_mask(940, 440, 96)
    liquid_glass(cv, m, 70, 170, tint_a=0.08, refr=44, blur=2)
    glass_text(cv, W // 2, 370, '19:26', 250)
    label(cv, (W // 2 - 20, 535), 'Thursday, 31 Dec', 44, 'SemiBold', anchor='rm')
    cv.glyph(W // 2 + 40, 535, 'partly_cloudy_night', 52, fill=WHITE)
    label(cv, (W // 2 + 80, 535), '28\u00b0C', 44, 'SemiBold', anchor='lm')
    grid = [['Camera', 'Gallery', 'Settings', 'Themes'], ['Files', 'Notes', 'Calendar', 'Clock'],
            ['Music', 'Browser', 'Weather', 'Security']]
    s = 186; xs = [88 + i * 242 for i in range(4)]
    for r, row in enumerate(grid):
        for c, n in enumerate(row):
            icon(cv, n, xs[c], 720 + r * 300, s)
    # floating curved glass dock
    dm = rrect_mask(960, 300, 100)
    liquid_glass(cv, dm, 60, 1990, tint_a=0.10, refr=40, blur=3, dark=0.05)
    for c, n in enumerate(['Phone', 'Messages', 'Mail', 'Calculator']):
        icon(cv, n, 108 + c * 230, 2030, 176, lab_size=34)
    home_bar(cv)
    return cv

def icon_sheet():
    S = 1600; SH = 1720
    y, x = np.mgrid[0:SH, 0:S].astype(np.float32) / S
    bg = np.ones((SH, S, 3), np.float32) * np.array([0.95, 0.96, 0.98])
    bg -= (((x - 0.5) ** 2 + (y - 0.45) ** 2) * 0.12)[..., None]
    cv = Canvas(np.clip(bg, 0, 1))
    cv.text((S / 2, 120), 'LIQUID GLASS 27', font('Bold', 84, True), fill=(26, 32, 48), anchor='mm')
    cv.text((S / 2, 205), 'HyperOS theme concept  \u2022  Default Glass icons', font('Regular', 40), fill=(95, 105, 125), anchor='mm')
    names = ['Phone', 'Messages', 'Camera', 'Gallery', 'Settings', 'Browser', 'Music', 'Mail',
             'Calendar', 'Clock', 'Weather', 'Notes', 'Files', 'Calculator', 'Security', 'Themes']
    s = 250
    for i, n in enumerate(names):
        cx = 200 + (i % 4) * 400; cy = 300 + (i // 4) * 345
        ICONS[n](cv, int(cx - s / 2), int(cy), s)
        cv.text((cx, cy + s + 40), n.upper(), font('Medium', 32), fill=(40, 46, 60), anchor='mm')
    return cv

def ncard(cv, x, y, w, h, app, when, title, body):
    m = rrect_mask(w, h, 58)
    liquid_glass(cv, m, x, y, tint_a=0.10, refr=30, blur=3, dark=0.10)
    icon(cv, app, x + 34, y + 36, 124, label=False)
    label(cv, (x + 192, y + 58), app, 34, 'SemiBold', alpha=0.9, anchor='lm')
    aw = ImageDraw.Draw(Image.new('L', (1, 1))).textlength(app, font=font('SemiBold', 34))
    label(cv, (x + 192 + aw + 14, y + 58), '\u2022  ' + when, 32, 'Regular', alpha=0.75, anchor='lm')
    label(cv, (x + 192, y + 110), title, 42, 'SemiBold', anchor='lm')
    if body:
        label(cv, (x + 192, y + 160), body, 36, 'Regular', alpha=0.92, anchor='lm')

def lock(WALL):
    cv = Canvas(WALL.copy()); status(cv, '19:29', pct='94%')
    glass_text(cv, W // 2, 330, '19:29', 270)
    label(cv, (W // 2, 500), 'Thursday, 31 Dec', 48, 'SemiBold', anchor='mm')
    x, w = 70, 940
    # messages card with a glass reply pill
    ncard(cv, x, 600, w, 290, 'Messages', '2m', 'Priya', '"Still on for the beach at six?"')
    pm = rrect_mask(170, 64, 32)
    liquid_glass(cv, pm, x + 192, 600 + 200, tint_a=0.16, refr=10, blur=2, shadow=False)
    label(cv, (x + 277, 600 + 232), 'Reply', 32, 'SemiBold', anchor='mm')
    ncard(cv, x, 920, w, 230, 'Calendar', '15m', 'Dinner by the shore', '20:30  \u2022  Harbour Grill')
    ncard(cv, x, 1180, w, 230, 'Weather', 'Now', 'Clear skies, light breeze', '26\u00b0C  \u2022  High 28\u00b0  Low 22\u00b0')
    # expanded media card
    y0 = 1440; mh = 480
    m = rrect_mask(w, mh, 58)
    liquid_glass(cv, m, x, y0, tint_a=0.10, refr=30, blur=3, dark=0.12)
    icon(cv, 'Music', x + 34, y0 + 36, 124, label=False)
    label(cv, (x + 192, y0 + 58), 'Music  \u2022  Now playing', 32, 'SemiBold', alpha=0.85, anchor='lm')
    label(cv, (x + 192, y0 + 110), 'Low Tide', 44, 'SemiBold', anchor='lm')
    label(cv, (x + 192, y0 + 160), 'Coastline Sessions', 36, 'Regular', alpha=0.9, anchor='lm')
    by = y0 + 250
    label(cv, (x + 40, by), '1:42', 32, 'Regular', anchor='lm')
    label(cv, (x + w - 40, by), '3:56', 32, 'Regular', alpha=0.8, anchor='rm')
    rng = np.random.default_rng(4)
    for i in range(42):
        bx = x + 140 + i * 15
        hh = int(10 + 44 * abs(np.sin(i * 0.55)) * rng.uniform(0.4, 1))
        played = i < 22
        cv.fill(rrect_mask(6, hh, 3), bx, by - hh // 2, WHITE, 0.95 if played else 0.35)
    for cx, g in [(x + w / 2 - 200, 'fast_rewind'), (x + w / 2, 'pause'), (x + w / 2 + 200, 'fast_forward')]:
        jelly(cv, cx, y0 + 380, g, 100 if g == 'pause' else 84, (255, 255, 255), (215, 225, 235), alpha=0.95, shadow=0.35)
    # circular glass clear-all
    d = 150; cm = circle_mask(d)
    liquid_glass(cv, cm, W // 2 - d // 2, 2010, tint_a=0.10, refr=40, blur=2)
    jelly(cv, W // 2, 2010 + d // 2, 'close', 78, (255, 255, 255), (210, 220, 230), alpha=0.95, shadow=0.3)
    # glass flashlight + camera shortcuts
    for cx, g in [(150, 'flashlight_on'), (W - 150, 'photo_camera')]:
        sd = 120; sm = circle_mask(sd)
        liquid_glass(cv, sm, cx - sd // 2, 2190, tint_a=0.12, refr=30, blur=2)
        cv.glyph(cx, 2190 + sd // 2, g, 56, fill=WHITE)
    home_bar(cv)
    return cv

def bubble(cv, cx, cy, d, glyph, on=False):
    m = circle_mask(d)
    x, y = int(cx - d / 2), int(cy - d / 2)
    liquid_glass(cv, m, x, y, tint_a=0.08, refr=int(d * 0.32), blur=2, sheen=0.12)
    yy, xx = np.mgrid[0:d, 0:d].astype(np.float32) / d
    crescent = np.exp(-(((xx - 0.42) / 0.26) ** 2 + ((yy - 0.20) / 0.09) ** 2)) * m
    cv.paste(np.ones((d, d, 3), np.float32), crescent * 0.45, x, y)
    glint = np.exp(-(((xx - 0.70) / 0.12) ** 2 + ((yy - 0.84) / 0.05) ** 2)) * m
    cv.paste(np.ones((d, d, 3), np.float32), glint * 0.30, x, y)
    if on:
        di = int(d * 0.80); mi = circle_mask(di)
        cv.fill(mi, int(cx - di / 2), int(cy - di / 2), (240, 248, 252), 0.92)
        cv.paste(np.ones((di, di, 3), np.float32) * np.array([0.30, 0.79, 0.94]),
                 cv2.GaussianBlur(ring_from(mi, 6), (0, 0), 3) * 0.35, int(cx - di / 2), int(cy - di / 2))
        cv.glyph(cx, cy, glyph, int(d * 0.40), fill=(40, 60, 75))
    else:
        cv.glyph(cx, cy, glyph, int(d * 0.40), fill=WHITE, alpha=0.95)

def vslider(cv, x, y, w, h, level, glyph):
    m = rrect_mask(w, h, w // 2)
    liquid_glass(cv, m, x, y, tint_a=0.08, refr=30, blur=2)
    fh = int(h * level); fy = y + h - fh
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    surf = (fy - y) + 10 * np.sin(xx / w * np.pi * 2 + 0.6) * (xx / w) * (1 - xx / w) * 2.2
    liq = np.clip((yy - surf) / 2.0, 0, 1)
    inset = rrect_mask(w - 16, h - 16, (w - 16) // 2)
    im = np.zeros((h, w), np.float32); im[8:h - 8, 8:w - 8] = inset
    liq *= im
    shade = np.linspace(0.97, 0.85, h, dtype=np.float32)[:, None, None]
    cv.paste(np.ones((h, w, 3), np.float32) * shade * np.array([0.95, 0.98, 1.0]), liq * 0.90, x, y)
    menis = np.exp(-((yy - surf - 4) / 3.5) ** 2) * im
    cv.paste(np.ones((h, w, 3), np.float32), menis * 0.7, x, y)
    cv.glyph(x + w / 2, y + h - 110, glyph, 74, fill=(95, 110, 125))

def control_center(WALL):
    cv = Canvas(cv2.GaussianBlur(WALL, (0, 0), 1.2)); status(cv, '19:26', pct='84%')
    label(cv, (80, 225), 'Control Center', 66, 'Bold', anchor='lm')
    # Wi-Fi + Bluetooth stack
    m = rrect_mask(460, 390, 70); liquid_glass(cv, m, 70, 320, tint_a=0.08, refr=34)
    for k, (g, t, sub, on) in enumerate([('wifi', 'Wi-Fi', 'Ocean_5G', True), ('bluetooth', 'Bluetooth', 'On', False)]):
        py = 340 + k * 180
        pm = rrect_mask(420, 160, 80); liquid_glass(cv, pm, 90, py, tint_a=0.06, refr=18, shadow=False)
        bubble(cv, 170, py + 80, 116, g, on=on)
        label(cv, (250, py + 62), t, 42, 'SemiBold', anchor='lm')
        label(cv, (250, py + 108), sub, 32, 'Regular', alpha=0.8, anchor='lm')
    # media card
    mm = rrect_mask(460, 390, 70); liquid_glass(cv, mm, 550, 320, tint_a=0.08, refr=34)
    art = rrect_mask(120, 120, 24)
    artc = cv2.resize(WALL[900:1500, 300:900], (120, 120))
    cv.paste(artc, art, 590, 360)
    label(cv, (735, 390), 'Low Tide', 40, 'SemiBold', anchor='lm')
    label(cv, (735, 440), 'Coastline', 32, 'Regular', alpha=0.8, anchor='lm')
    cv.fill(rrect_mask(380, 8, 4), 590, 530, WHITE, 0.30)
    cv.fill(rrect_mask(150, 8, 4), 590, 530, WHITE, 0.95)
    cv.fill(circle_mask(30), 728, 519, WHITE)
    for cx, g in [(660, 'skip_previous'), (780, 'pause'), (900, 'skip_next')]:
        cv.glyph(cx, 630, g, 74, fill=WHITE)
    toggles = [('flashlight_on', 'Flashlight', False), ('swap_vert', 'Mobile Data', True),
               ('notifications_off', 'Mute', False), ('screen_rotation', 'Auto-rotate', False),
               ('contrast', 'Dark Mode', False), ('near_me', 'Location', True),
               ('videocam', 'Screen Recorder', False), ('battery_charging_full', 'Battery Saver', False)]
    for i, (g, t, on) in enumerate(toggles):
        cx = 175 + (i % 4) * 243; cy = 860 + (i // 4) * 330
        bubble(cv, cx, cy, 196, g, on)
        label(cv, (cx, cy + 140), t, 31, 'Medium', anchor='mm')
    vslider(cv, 80, 1500, 200, 560, 0.66, 'light_mode')
    label(cv, (305, 1980), 'Brightness', 40, 'SemiBold', anchor='lm')
    vslider(cv, 590, 1500, 200, 560, 0.52, 'volume_up')
    label(cv, (815, 1980), 'Volume', 40, 'SemiBold', anchor='lm')
    for x, g, t in [(70, 'speaker', 'Smart Devices'), (560, 'hub', 'Smart Hub')]:
        pm = rrect_mask(450, 150, 75); liquid_glass(cv, pm, x, 2140, tint_a=0.08, refr=30)
        cv.glyph(x + 90, 2215, g, 60, fill=WHITE)
        label(cv, (x + 150, 2215), t, 40, 'SemiBold', anchor='lm')
    home_bar(cv)
    return cv

def small_icon(cv, x, y, s, c0, c1, g):
    tile(cv, x, y, s, [c0, c1], 70)
    jelly(cv, x + s / 2, y + s / 2, g, int(s * 0.6), (255, 255, 255), lighten(c1, 0.6), alpha=0.95, shadow=0.25)

def toggle(cv, x, y, on=True):
    w, h = 130, 72
    m = rrect_mask(w, h, h // 2)
    if on:
        cv.shadow(m, x, y, blur=10, alpha=0.2, dy=3)
        col = grad_field(w, [(110, 225, 245), (40, 170, 220)], 90)[:h]
        cv.paste(col, m, x, y)
        cv.paste(np.ones((h, w, 3), np.float32), ring_from(m, 2) * 0.7, x, y)
        tx = x + w - h + 6
    else:
        liquid_glass(cv, m, x, y, tint_a=0.12, refr=10, shadow=False); tx = x + 6
    k = circle_mask(h - 12)
    cv.shadow(k, tx, y + 6, blur=6, alpha=0.3, dy=3)
    cv.fill(k, tx, y + 6, (248, 252, 255))

def settings(WALL):
    cv = Canvas(WALL.copy()); status(cv, '12:30')
    label(cv, (80, 230), 'Settings', 92, 'Bold', anchor='lm')
    sm = rrect_mask(940, 120, 60); liquid_glass(cv, sm, 70, 330, tint_a=0.10, refr=28)
    cv.glyph(140, 390, 'search', 52, fill=WHITE, alpha=0.85)
    label(cv, (190, 390), 'Search settings', 42, 'Regular', alpha=0.8, anchor='lm')
    groups = [
        [((120, 210, 230), (40, 140, 200), 'smartphone', 'About phone', ''),
         ((255, 140, 110), (235, 70, 60), 'upgrade', 'System apps updater', ''),
         ((110, 220, 140), (30, 160, 90), 'verified_user', 'Security status', '')],
        [((110, 170, 255), (40, 100, 235), 'wifi', 'Wi-Fi', 'toggle'),
         ((110, 170, 255), (40, 100, 235), 'bluetooth', 'Bluetooth', 'On'),
         ((90, 210, 200), (30, 140, 150), 'cell_tower', 'Mobile networks', ''),
         ((140, 150, 245), (90, 90, 210), 'share', 'Connection & sharing', '')],
        [((180, 190, 205), (120, 130, 150), 'lock', 'Lock screen', ''),
         ((255, 215, 90), (240, 160, 20), 'light_mode', 'Display & brightness', ''),
         ((110, 220, 140), (30, 160, 90), 'volume_up', 'Sound & vibration', ''),
         ((200, 140, 255), (140, 80, 230), 'notifications_active', 'Notifications & Control Center', '')],
    ]
    y = 500; rh = 140
    for gi, rows in enumerate(groups):
        gh = rh * len(rows) + 20
        gm = rrect_mask(940, gh, 64)
        liquid_glass(cv, gm, 70, y, tint_a=0.09, refr=32, dark=0.06)
        for ri, (c0, c1, g, t, extra) in enumerate(rows):
            cy = y + 10 + ri * rh + rh // 2
            small_icon(cv, 110, cy - 46, 92, c0, c1, g)
            label(cv, (240, cy), t, 44, 'Medium', anchor='lm')
            if extra == 'toggle':
                toggle(cv, 850, cy - 36, True)
            else:
                if extra:
                    label(cv, (920, cy), extra, 38, 'Regular', alpha=0.7, anchor='rm')
                cv.glyph(965, cy, 'chevron_right', 54, fill=WHITE, alpha=0.65)
            if ri < len(rows) - 1:
                cv.fill(np.ones((2, 760), np.float32), 240, y + 10 + (ri + 1) * rh, WHITE, 0.22)
        y += gh + 40
    bm = rrect_mask(300, 120, 60); liquid_glass(cv, bm, W // 2 - 150, 2160, tint_a=0.12, refr=28)
    cv.glyph(W // 2 - 70, 2220, 'arrow_back_ios_new', 44, fill=WHITE)
    label(cv, (W // 2 + 20, 2220), 'Back', 46, 'SemiBold', anchor='mm')
    home_bar(cv)
    return cv

def overview(ims):
    sw, sh = 432, 960; gap = 40
    Wd = gap + len(ims) * (sw + gap); Hd = sh + 260
    bg = Image.new('RGB', (Wd, Hd), (14, 18, 24)); dr = ImageDraw.Draw(bg)
    dr.text((gap, 60), 'Liquid Glass 27  \u2022  HyperOS theme samples', font=font('Bold', 56, True), fill=(240, 245, 250))
    dr.text((gap, 140), 'Original artwork in the style of your references. Sample renders, not phone screenshots.',
            font=font('Regular', 30), fill=(150, 160, 175))
    for i, (name, im) in enumerate(ims):
        t = im.resize((sw, sh), Image.LANCZOS)
        mk = Image.new('L', (sw, sh), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, sw - 1, sh - 1], 44, fill=255)
        bg.paste(t, (gap + i * (sw + gap), 220), mk)
    return bg

if __name__ == '__main__':
    WALL = wallpaper()
    Image.fromarray((WALL * 255).astype(np.uint8)).save(f'{OUT}/wallpaper.jpg', quality=95)
    jobs = [('1_home_screen', home), ('3_lock_notifications', lock), ('4_control_center', control_center),
            ('5_settings', settings)]
    ims = []
    for name, fn in jobs:
        im = fn(WALL).save(f'{OUT}/{name}.jpg')
        ims.append((name, im)); print('saved', name)
    icon_sheet().save(f'{OUT}/2_icons.jpg')
    print('saved icons')
    overview(ims).save(f'{OUT}/0_overview.jpg', quality=92)
