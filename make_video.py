"""ASTRAL AGE - "The Sigil She Carried Home"

Generates the whole pilot end to end: eight hand-composed procedural scenes
(80s New Age space magic: nebulae, chrome geometry, glowing sigils, crystals,
a hooded traveller), animated with slow camera moves, twinkling stars and a
pulsing sky sigil that heals from cracked to whole gold across the minute,
plus an original synth-pad soundtrack. Writes video.mp4 (720x1280, 60 s,
H.264 + AAC) via ffmpeg. Everything is drawn/synthesised here: original
characters, visuals and sound, nothing borrowed.

Needs Pillow, numpy and ffmpeg on the maker's machine (not in the sandbox;
the sandbox only runs main.py).
"""
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280
FPS = 24
SCENE_SEC = 7.5
N_SCENES = 8
HERE = os.path.dirname(os.path.abspath(__file__))


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


def sky(top, mid, bot):
    """Vertical three-stop airbrushed gradient."""
    y = np.linspace(0, 1, H)[:, None]
    stops = np.array([top, mid, bot], dtype=float)
    pos = np.array([0.0, 0.55, 1.0])
    img = np.zeros((H, W, 3))
    for ch in range(3):
        img[:, :, ch] = np.interp(y[:, 0], pos, stops[:, ch])[:, None]
    return Image.fromarray(img.astype(np.uint8))


def nebula(img, rng, colors, n=46, alpha=90, rmax=340):
    """Soft coloured gas clouds, screen-blended for the airbrush look."""
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(n):
        cx, cy = rng.uniform(-80, W + 80), rng.uniform(-60, H * 0.85)
        r = rng.uniform(60, rmax)
        c = rng.choice(colors)
        d.ellipse([cx - r, cy - r * 0.62, cx + r, cy + r * 0.62],
                  fill=tuple(int(v * alpha / 255) for v in c))
    layer = layer.filter(ImageFilter.GaussianBlur(46))
    return Image.fromarray(np.clip(
        np.asarray(img).astype(int) + np.asarray(layer).astype(int),
        0, 255).astype(np.uint8))


def stars(img, rng, n=420, ymax=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x, y = rng.uniform(0, W), rng.uniform(0, H * ymax)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        a = rng.randint(90, 255)
        tint = rng.choice([(255, 255, 255), (190, 230, 255), (255, 226, 180)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=tint + (a,))
        if r == 3:
            d.line([x - 9, y, x + 9, y], fill=tint + (110,), width=2)
            d.line([x, y - 9, x, y + 9], fill=tint + (110,), width=2)
    return img


def glow_paste(base, draw_fn, blur=18):
    """Draw on a transparent layer, blur a copy under the sharp original."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer, "RGBA"))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))
    base.alpha_composite(layer)
    return base


def chrome_ring(d, cx, cy, r, width=16, arc=(0, 360), warm=False):
    """Segmented metallic ring: bright/dark bands like 80s chrome lettering."""
    bands = [(245, 248, 255), (150, 170, 205), (70, 85, 130),
             (220, 232, 250), (95, 110, 155), (240, 244, 255)]
    if warm:
        bands = [(255, 246, 214), (240, 196, 110), (150, 104, 52),
                 (255, 232, 170), (190, 140, 70), (255, 250, 230)]
    a0, a1 = arc
    steps = max(24, int((a1 - a0) / 3))
    for i in range(steps):
        t = i / steps
        ang = math.radians(lerp(a0, a1, t))
        shade = bands[int((0.5 + 0.5 * math.sin(ang * 3 + 0.7)) * (len(bands) - 1))]
        x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
        d.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2],
                  fill=shade + (255,))


def sigil(d, cx, cy, r, stage, color=(255, 210, 90)):
    """The sky sigil. stage 0 = cracked/dim ... 7 = whole and gold.

    Circle + triangle + inner circle + 8 ticks; cracks and missing arcs
    heal as the stage rises, so the sheet reads as one transformation.
    """
    heal = stage / 7.0
    col = mix((205, 185, 235), color, heal)
    width = int(lerp(7, 11, heal))
    gap = lerp(150, 0, heal)          # missing arc shrinks away
    d.arc([cx - r, cy - r, cx + r, cy + r], start=-90 + gap / 2,
          end=270 - gap / 2, fill=col + (255,), width=width)
    d.arc([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78],
          start=90 + gap / 3, end=450 - gap / 3, fill=col + (220,), width=max(3, width - 3))
    pts = []
    for k in range(3):
        ang = math.radians(-90 + k * 120 + stage * 4)
        pts.append((cx + r * 0.62 * math.cos(ang), cy + r * 0.62 * math.sin(ang)))
    if stage >= 2:
        d.polygon(pts, outline=col + (235,), width=max(3, width - 2))
    d.ellipse([cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16],
              outline=col + (255,), width=width)
    core = mix((90, 100, 140), (255, 240, 190), heal)
    d.ellipse([cx - r * 0.07, cy - r * 0.07, cx + r * 0.07, cy + r * 0.07],
              fill=core + (255,))
    for k in range(8):
        if k / 8.0 > 0.25 + heal * 0.75:
            continue
        ang = math.radians(k * 45 + stage * 4)
        x1, y1 = cx + r * 1.06 * math.cos(ang), cy + r * 1.06 * math.sin(ang)
        x2, y2 = cx + r * 1.22 * math.cos(ang), cy + r * 1.22 * math.sin(ang)
        d.line([x1, y1, x2, y2], fill=col + (255,), width=width)
    if stage <= 3:  # fracture shards drifting off the broken ring
        rng = random.Random(40 + stage)
        for _ in range(6 - stage):
            ang = rng.uniform(0, math.tau)
            dist = r * rng.uniform(1.15, 1.45)
            x, y = cx + dist * math.cos(ang), cy + dist * math.sin(ang)
            s = rng.uniform(10, 26)
            d.polygon([(x, y - s), (x + s * 0.7, y + s * 0.6),
                       (x - s * 0.7, y + s * 0.6)],
                      outline=col + (220,), width=3)


CLOAK = (38, 34, 96)
CLOAK_DARK = (20, 18, 58)
CLOAK_LIGHT = (86, 72, 180)
GOLD = (255, 196, 84)
GOLD_DARK = (196, 138, 44)
ORB_STAGES = [(255, 70, 170), (255, 90, 160), (255, 120, 140), (255, 150, 110),
              (255, 175, 90), (255, 195, 80), (255, 215, 90), (255, 232, 140)]


def traveller(cx, base_y, height, stage, facing="back", billow=0.0, raise_staff=False):
    """The hooded traveller as an RGBA layer: indigo cloak, gold lining,
    crescent hood trim, crystal staff, little star companion orb."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    h = height
    head_r = h * 0.115
    head_cy = base_y - h + head_r * 1.25
    shoulder_y = head_cy + head_r * 1.15
    sway = billow * h * 0.16
    # cloak body: bell silhouette with a wind-blown hem
    hem_l = (cx - h * 0.30 - sway, base_y)
    hem_r = (cx + h * 0.30 + sway * 0.4, base_y)
    waist_y = lerp(shoulder_y, base_y, 0.45)
    body = [(cx - h * 0.17, shoulder_y), (cx + h * 0.17, shoulder_y),
            (cx + h * 0.145, waist_y),
            (cx + h * 0.26, lerp(shoulder_y, base_y, 0.8)),
            hem_r, (cx + h * 0.10 + sway * 0.3, base_y - h * 0.035),
            (cx - h * 0.02, base_y), (cx - h * 0.14 + sway * 0.2, base_y - h * 0.03),
            hem_l, (cx - h * 0.26, lerp(shoulder_y, base_y, 0.8)),
            (cx - h * 0.145, waist_y)]
    d.polygon(body, fill=CLOAK + (255,))
    # shaded side + lit fold
    d.polygon([(cx, shoulder_y), (cx + h * 0.17, shoulder_y),
               (cx + h * 0.145, waist_y),
               (cx + h * 0.26, lerp(shoulder_y, base_y, 0.8)), hem_r,
               (cx + h * 0.05, base_y)], fill=CLOAK_DARK + (255,))
    # shoulder cape with gold edge, and a sleeve reaching to the staff
    cape_y = lerp(shoulder_y, base_y, 0.30)
    d.polygon([(cx - h * 0.20, shoulder_y + h * 0.01),
               (cx + h * 0.20, shoulder_y + h * 0.01),
               (cx + h * 0.23, cape_y), (cx, cape_y + h * 0.07),
               (cx - h * 0.23, cape_y)], fill=(52, 44, 128, 255))
    d.line([(cx - h * 0.23, cape_y), (cx, cape_y + h * 0.07),
            (cx + h * 0.23, cape_y)], fill=GOLD + (255,),
           width=max(3, int(h * 0.013)))
    d.polygon([(cx + h * 0.15, shoulder_y + h * 0.06),
               (cx + h * 0.31, lerp(shoulder_y, base_y, 0.38)),
               (cx + h * 0.20, lerp(shoulder_y, base_y, 0.48)),
               (cx + h * 0.10, shoulder_y + h * 0.16)],
              fill=CLOAK_DARK + (255,))
    d.polygon([(cx - h * 0.13, shoulder_y + h * 0.04),
               (cx - h * 0.05, shoulder_y + h * 0.04),
               (cx - h * 0.12, base_y - h * 0.05),
               (cx - h * 0.20, base_y - h * 0.05)], fill=CLOAK_LIGHT + (200,))
    # gold lining: a V opening from the cape point to the hem
    d.line([(cx, cape_y + h * 0.07), (cx - h * 0.13 + sway * 0.2, base_y - h * 0.02)],
           fill=GOLD + (255,), width=max(3, int(h * 0.013)))
    d.line([(cx, cape_y + h * 0.07), (cx + h * 0.13 + sway * 0.2, base_y - h * 0.02)],
           fill=GOLD_DARK + (255,), width=max(3, int(h * 0.013)))
    d.line([hem_l, (cx, base_y - h * 0.045), hem_r],
           fill=GOLD_DARK + (255,), width=max(3, int(h * 0.012)))
    # steep diagonal sash with a star clasp
    sash_y = lerp(shoulder_y, base_y, 0.50)
    d.line([(cx - h * 0.16, sash_y + h * 0.09), (cx + h * 0.17, sash_y - h * 0.10)],
           fill=GOLD + (255,), width=max(4, int(h * 0.028)))
    sx, sy = cx + h * 0.02, sash_y - h * 0.02
    sr = h * 0.045
    star = []
    for k in range(8):
        ang = math.radians(k * 45 - 90)
        rr = sr if k % 2 == 0 else sr * 0.42
        star.append((sx + rr * math.cos(ang), sy + rr * math.sin(ang)))
    d.polygon(star, fill=(255, 240, 190, 255), outline=GOLD_DARK + (255,))
    # hood: pointed cowl, crescent trim, shadowed face
    hood = [(cx - head_r * 1.25, head_cy + head_r * 1.15),
            (cx - head_r * 1.05, head_cy - head_r * 0.75),
            (cx - head_r * 0.25, head_cy - head_r * 1.55),
            (cx + head_r * 0.55, head_cy - head_r * 1.05),
            (cx + head_r * 1.2, head_cy + head_r * 0.2),
            (cx + head_r * 1.25, head_cy + head_r * 1.15)]
    d.polygon(hood, fill=CLOAK_DARK + (255,))
    d.polygon([(cx - head_r * 1.05, head_cy - head_r * 0.75),
               (cx - head_r * 0.25, head_cy - head_r * 1.55),
               (cx + head_r * 0.1, head_cy - head_r * 0.6),
               (cx - head_r * 0.55, head_cy + head_r * 0.5)],
              fill=CLOAK_LIGHT + (220,))
    face = [cx - head_r * 0.82, head_cy - head_r * 0.72,
            cx + head_r * 0.82, head_cy + head_r * 0.95]
    d.ellipse(face, fill=(12, 10, 34, 255))
    d.arc(face, start=140, end=400, fill=GOLD + (255,),
          width=max(3, int(h * 0.016)))
    if facing == "front":
        for ex in (-0.36, 0.36):
            exx, eyy = cx + head_r * ex, head_cy + head_r * 0.02
            er = head_r * 0.17
            d.ellipse([exx - er * 1.7, eyy - er * 1.7, exx + er * 1.7, eyy + er * 1.7],
                      fill=(120, 230, 255, 90))
            d.ellipse([exx - er, eyy - er, exx + er, eyy + er],
                      fill=(170, 245, 255, 255))
        d.arc([cx - head_r * 0.32, head_cy + head_r * 0.28,
               cx + head_r * 0.32, head_cy + head_r * 0.78],
              start=25, end=155, fill=(255, 214, 150, 255),
              width=max(3, int(h * 0.012)))
    # gold circlet star on the hood brow
    px, py, pr = cx, head_cy - head_r * 1.02, head_r * 0.30
    pts = []
    for k in range(8):
        ang = math.radians(k * 45 - 90)
        rr = pr if k % 2 == 0 else pr * 0.42
        pts.append((px + rr * math.cos(ang), py + rr * math.sin(ang)))
    d.polygon(pts, fill=(255, 240, 190, 255), outline=GOLD_DARK + (255,))
    # staff with the crystal orb (magenta -> gold as the sigil heals)
    hand_x = cx + h * 0.30
    if raise_staff:
        top = (hand_x + h * 0.10, head_cy - h * 0.34)
        bot = (hand_x - h * 0.06, sash_y + h * 0.10)
    else:
        top = (hand_x + h * 0.05, head_cy - h * 0.16)
        bot = (hand_x - h * 0.03, base_y - h * 0.02)
    d.line([bot, top], fill=(120, 84, 52, 255), width=max(4, int(h * 0.02)))
    d.line([bot, top], fill=(196, 150, 96, 255), width=max(2, int(h * 0.008)))
    orb = ORB_STAGES[stage]
    orr = h * 0.075
    for rr, aa in ((orr * 2.1, 60), (orr * 1.5, 110)):
        d.ellipse([top[0] - rr, top[1] - rr, top[0] + rr, top[1] + rr],
                  fill=orb + (aa,))
    d.ellipse([top[0] - orr, top[1] - orr, top[0] + orr, top[1] + orr],
              fill=orb + (255,), outline=(255, 255, 255, 255),
              width=max(2, int(h * 0.008)))
    d.ellipse([top[0] - orr * 0.45, top[1] - orr * 0.55,
               top[0] + orr * 0.05, top[1] - orr * 0.05],
              fill=(255, 255, 255, 235))
    # little star companion floating at her left shoulder
    ox, oy = cx - h * 0.34, shoulder_y + h * 0.10
    orad = h * 0.05
    for rr, aa in ((orad * 2.4, 55), (orad * 1.6, 100)):
        d.ellipse([ox - rr, oy - rr, ox + rr, oy + rr], fill=(150, 230, 255, aa))
    pts = []
    for k in range(8):
        ang = math.radians(k * 45 - 90)
        rr = orad if k % 2 == 0 else orad * 0.4
        pts.append((ox + rr * math.cos(ang), oy + rr * math.sin(ang)))
    d.polygon(pts, fill=(220, 250, 255, 255))
    return layer


def mountains(d, base_y, color, rng, peaks=7, amp=150):
    pts = [(-20, H)]
    for i in range(peaks + 1):
        x = -20 + (W + 40) * i / peaks
        y = base_y - (amp if i % 2 else amp * 0.25) * rng.uniform(0.7, 1.15)
        pts.append((x, y))
    pts.append((W + 20, H))
    d.polygon(pts, fill=color + (255,))


def crystal(d, cx, base_y, height, width, color, light):
    tip = (cx, base_y - height)
    left = (cx - width, base_y)
    right = (cx + width, base_y)
    mid = (cx - width * 0.25, base_y - height * 0.55)
    d.polygon([left, tip, mid], fill=light + (255,))
    d.polygon([mid, tip, right], fill=color + (255,))
    d.line([tip, (cx, base_y)], fill=(255, 255, 255, 190), width=3)


def ground_glow(img, y, color):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([-W * 0.3, y - 90, W * 1.3, y + 190], fill=color + (90,))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(40)))


def title_text(img, text, y, size=64):
    """Chrome-gradient series title, readable at thumbnail size."""
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(path):
            font = ImageFont.truetype(path, size)
            break
    else:
        font = ImageFont.load_default()
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    box = md.textbbox((0, 0), text, font=font)
    md.text(((W - (box[2] - box[0])) / 2 - box[0], y), text, font=font, fill=255)
    grad = np.zeros((H, W, 3), dtype=np.uint8)
    bands = [(250, 252, 255), (170, 195, 235), (70, 90, 150),
             (235, 244, 255), (120, 150, 210), (255, 226, 160)]
    for yy in range(H):
        t = ((yy - y) / max(1, size)) % 1.0
        grad[yy, :, :] = bands[int(t * (len(bands) - 1))]
    chrome = Image.fromarray(grad).convert("RGBA")
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((8, 6, 30, 200), (0, 4), mask)
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)))
    img.paste(chrome, (0, 0), mask)


def scene_gate(stage, dawn=False):
    """Shots 1 and 8: the chrome gate under the sky sigil (mirror pair)."""
    rng = random.Random(11)
    if dawn:
        img = sky((24, 20, 74), (122, 52, 128), (255, 150, 84)).convert("RGBA")
        img = nebula(img.convert("RGB"), rng,
                     [(255, 120, 90), (255, 90, 170), (120, 90, 255)], 34, 80).convert("RGBA")
    else:
        img = sky((8, 6, 40), (58, 24, 110), (150, 40, 130)).convert("RGBA")
        img = nebula(img.convert("RGB"), rng,
                     [(255, 46, 147), (110, 60, 255), (0, 200, 255)], 44, 95).convert("RGBA")
    img = stars(img, rng, 380, 0.8)
    # giant planet low behind the gate
    glow_paste(img, lambda d: d.ellipse([W * 0.18, 470, W * 0.82, 470 + W * 0.64],
                                        fill=(255, 170, 120, 70)), 30)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([W * 0.22, 500, W * 0.78, 500 + W * 0.56],
              fill=mix((96, 52, 150), (255, 150, 110), 0.55 if dawn else 0.2) + (255,))
    for i in range(6):
        yy = 560 + i * 62
        d.arc([W * 0.22, yy - 90, W * 0.78, yy + 90], start=15, end=165,
              fill=(255, 220, 190, 90), width=10)
    chrome_ring(d, W / 2, 700, W * 0.46, width=13, arc=(18, 162), warm=dawn)
    # the sigil, cracked in shot 1, whole gold in shot 8
    glow_paste(img, lambda dd: sigil(dd, W / 2, 330, 205, stage), 16)
    # chrome gate pillars with crystal caps
    for px in (86, W - 86):
        for i in range(26):
            t = i / 25
            shade = mix((240, 246, 255), (80, 96, 140), abs(t - 0.35) * 1.6)
            d.rectangle([px - 34 + i * 2.6, 560, px - 31 + i * 2.6, 1130],
                        fill=shade + (255,))
        d.rectangle([px - 48, 1080, px + 48, 1136], fill=(52, 60, 96, 255))
        crystal(d, px, 560, 130, 34, (0, 200, 230), (170, 245, 255))
    mountains(d, 1150, (26, 18, 66), rng, peaks=9, amp=110)
    d.rectangle([0, 1120, W, H], fill=(16, 12, 48, 255))
    ground_glow(img, 1160, (255, 120, 190) if not dawn else (255, 180, 90))
    # reflective causeway to the gate
    d.polygon([(W / 2 - 60, 1120), (W / 2 + 60, 1120), (W / 2 + 190, H),
               (W / 2 - 190, H)], fill=(44, 36, 104, 255))
    for i in range(5):
        yy = 1150 + i * 30
        ww = 70 + i * 26
        d.line([(W / 2 - ww, yy), (W / 2 + ww, yy)], fill=(0, 230, 255, 170), width=4)
    img.alpha_composite(traveller(W / 2, 1215, 470, stage,
                                  facing="front" if dawn else "back"))
    title_text(img, "ASTRAL AGE", 30, 58)
    return img


def scene_crystal_forest():
    rng = random.Random(22)
    img = sky((4, 26, 44), (8, 74, 92), (20, 140, 130)).convert("RGBA")
    img = nebula(img.convert("RGB"), rng,
                 [(0, 240, 200), (0, 160, 255), (120, 255, 190)], 36, 80).convert("RGBA")
    img = stars(img, rng, 300, 0.7)
    glow_paste(img, lambda d: sigil(d, W * 0.72, 250, 120, 1,
                                    color=(140, 255, 220)), 14)
    d = ImageDraw.Draw(img, "RGBA")
    mountains(d, 900, (8, 52, 66), rng, peaks=8, amp=190)
    for cx, hh, ww in [(70, 560, 74), (180, 760, 92), (620, 680, 84),
                       (540, 470, 60), (300, 420, 52), (430, 540, 64)]:
        crystal(d, cx, 1180, hh, ww, (10, 150, 160), (150, 250, 230))
    d.rectangle([0, 1140, W, H], fill=(6, 40, 52, 255))
    ground_glow(img, 1170, (60, 255, 210))
    for _ in range(26):
        x, y = rng.uniform(0, W), rng.uniform(1080, 1260)
        crystal(d, x, y, rng.uniform(36, 110), rng.uniform(12, 26),
                (16, 180, 170), (190, 255, 240))
    img.alpha_composite(traveller(W * 0.46, 1200, 430, 1, billow=0.35))
    return img


def scene_star_lake():
    rng = random.Random(33)
    img = sky((10, 12, 62), (44, 40, 130), (96, 70, 180)).convert("RGBA")
    img = nebula(img.convert("RGB"), rng,
                 [(130, 90, 255), (255, 110, 200), (80, 190, 255)], 40, 85).convert("RGBA")
    img = stars(img, rng, 460, 0.62)
    d = ImageDraw.Draw(img, "RGBA")
    # ringed planet, big and chrome-ringed
    pcx, pcy, pr = W * 0.5, 360, 185
    glow_paste(img, lambda dd: dd.ellipse([pcx - pr, pcy - pr, pcx + pr, pcy + pr],
                                          fill=(170, 150, 255, 80)), 34)
    d.ellipse([pcx - pr, pcy - pr, pcx + pr, pcy + pr], fill=(120, 96, 210, 255))
    for i in range(5):
        yy = pcy - pr + 56 + i * 66
        d.arc([pcx - pr, yy - 80, pcx + pr, yy + 80], start=14, end=166,
              fill=mix((200, 180, 255), (255, 190, 220), i / 4) + (95,), width=17)
    chrome_ring(d, pcx, pcy + 26, pr * 1.55, width=12, arc=(8, 172))
    chrome_ring(d, pcx, pcy + 26, pr * 1.78, width=7, arc=(14, 166))
    glow_paste(img, lambda dd: sigil(dd, W * 0.16, 190, 86, 2), 12)
    mountains(d, 830, (30, 26, 84), rng, peaks=9, amp=130)
    # lake with star reflections
    d.rectangle([0, 800, W, H], fill=(18, 22, 78, 255))
    for _ in range(240):
        x, y = rng.uniform(0, W), rng.uniform(820, 1270)
        ln = rng.uniform(8, 42) * (0.4 + (y - 800) / 480)
        tint = rng.choice([(190, 230, 255), (255, 200, 230), (255, 230, 170)])
        d.line([(x - ln / 2, y), (x + ln / 2, y)], fill=tint + (rng.randint(70, 200),),
               width=3)
    glow_paste(img, lambda dd: dd.ellipse([pcx - 150, 820, pcx + 150, 1240],
                                          fill=(170, 140, 255, 60)), 36)
    # chrome dock, traveller at its end
    d.polygon([(W / 2 - 46, 1280), (W / 2 + 46, 1280), (W / 2 + 26, 900),
               (W / 2 - 26, 900)], fill=(58, 64, 110, 255))
    for i in range(6):
        yy = 940 + i * 56
        ww = 30 + i * 3
        d.line([(W / 2 - ww, yy), (W / 2 + ww, yy)], fill=(190, 220, 255, 200), width=4)
    img.alpha_composite(traveller(W / 2, 1010, 360, 2))
    return img


def scene_sigil_city():
    rng = random.Random(44)
    img = sky((14, 8, 52), (52, 22, 104), (120, 36, 120)).convert("RGBA")
    img = nebula(img.convert("RGB"), rng,
                 [(255, 60, 180), (90, 60, 255), (0, 220, 255)], 34, 80).convert("RGBA")
    img = stars(img, rng, 320, 0.55)
    glow_paste(img, lambda d: sigil(d, W / 2, 270, 150, 3), 15)
    d = ImageDraw.Draw(img, "RGBA")
    # neon towers with geometric sigil signs (no words, just light shapes)
    neon = [(0, 240, 255), (255, 60, 190), (255, 200, 70), (120, 255, 190)]
    x = -10
    while x < W:
        tw = rng.uniform(74, 128)
        th = rng.uniform(380, 760)
        top = 1120 - th
        d.rectangle([x, top, x + tw, 1120], fill=(24, 20, 64, 255))
        d.rectangle([x, top, x + 7, 1120], fill=(70, 80, 140, 255))
        c = rng.choice(neon)
        d.line([(x + 4, top), (x + tw - 4, top)], fill=c + (255,), width=5)
        for wy in range(int(top) + 34, 1090, 44):
            for wx in range(int(x) + 16, int(x + tw) - 14, 30):
                if rng.random() < 0.55:
                    wc = rng.choice(neon + [(255, 240, 200)])
                    d.rectangle([wx, wy, wx + 13, wy + 19], fill=wc + (235,))
        if rng.random() < 0.8:
            sx, sy, sr = x + tw / 2, top + 66, min(30, tw * 0.3)
            d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], outline=c + (255,), width=5)
            d.polygon([(sx, sy - sr * 0.62), (sx - sr * 0.55, sy + sr * 0.45),
                       (sx + sr * 0.55, sy + sr * 0.45)], outline=c + (255,), width=4)
        x += tw + rng.uniform(6, 22)
    d.rectangle([0, 1120, W, H], fill=(18, 14, 54, 255))
    ground_glow(img, 1150, (255, 80, 200))
    # rooftop foreground
    d.polygon([(0, 1280), (0, 1180), (W, 1150), (W, 1280)], fill=(30, 24, 78, 255))
    d.line([(0, 1180), (W, 1150)], fill=(0, 240, 255, 255), width=5)
    img.alpha_composite(traveller(W * 0.5, 1206, 400, 3, billow=0.2))
    return img


def scene_storm():
    rng = random.Random(55)
    img = sky((36, 6, 44), (110, 18, 70), (190, 44, 74)).convert("RGBA")
    img = nebula(img.convert("RGB"), rng,
                 [(255, 70, 90), (160, 40, 200), (255, 150, 70)], 48, 100).convert("RGBA")
    img = stars(img, rng, 240, 0.7)
    # the sigil split in two halves, drifting apart
    glow_paste(img, lambda d: sigil(d, W * 0.34, 320, 150, 4,
                                    color=(255, 150, 110)), 15)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(60):  # wind-blown shards
        x, y = rng.uniform(0, W), rng.uniform(120, 1150)
        ln = rng.uniform(26, 90)
        c = rng.choice([(255, 210, 170), (255, 140, 160), (190, 220, 255)])
        d.line([(x, y), (x + ln, y - ln * 0.32)], fill=c + (rng.randint(90, 220),),
               width=rng.choice([3, 4, 5]))
    mountains(d, 1080, (52, 16, 58), rng, peaks=8, amp=220)
    d.rectangle([0, 1100, W, H], fill=(40, 12, 48, 255))
    ground_glow(img, 1140, (255, 90, 110))
    for cx, hh, ww in [(90, 300, 46), (640, 380, 56), (540, 220, 36)]:
        crystal(d, cx, 1180, hh, ww, (200, 60, 90), (255, 190, 180))
    img.alpha_composite(traveller(W * 0.48, 1210, 460, 4, billow=1.0))
    return img


def scene_temple():
    rng = random.Random(66)
    img = sky((10, 22, 84), (36, 60, 160), (90, 120, 220)).convert("RGBA")
    img = nebula(img.convert("RGB"), rng,
                 [(255, 210, 110), (120, 180, 255), (255, 150, 200)], 34, 78).convert("RGBA")
    img = stars(img, rng, 340, 0.7)
    d = ImageDraw.Draw(img, "RGBA")
    # chrome pyramid temple with a glowing eye-sigil
    apex = (W / 2, 300)
    d.polygon([apex, (W / 2 - 300, 920), (W / 2, 920)], fill=(104, 128, 196, 255))
    d.polygon([apex, (W / 2, 920), (W / 2 + 300, 920)], fill=(56, 72, 138, 255))
    for i in range(7):
        t = i / 7
        yy = lerp(360, 900, t)
        half = lerp(26, 282, t)
        d.line([(W / 2 - half, yy), (W / 2 + half, yy)],
               fill=(235, 242, 255, 130), width=4)
    d.line([apex, (W / 2, 920)], fill=(255, 255, 255, 220), width=5)
    glow_paste(img, lambda dd: sigil(dd, W / 2, 520, 104, 5), 16)
    chrome_ring(d, W / 2, 520, 168, width=11, arc=(0, 360), warm=True)
    for px in (104, W - 104):  # obelisks
        d.polygon([(px, 640), (px - 30, 1040), (px + 30, 1040)],
                  fill=(70, 84, 140, 255))
        crystal(d, px, 650, 96, 26, (255, 180, 80), (255, 240, 190))
    d.rectangle([0, 1080, W, H], fill=(24, 32, 92, 255))
    ground_glow(img, 1120, (255, 210, 120))
    # floating light stairs up to the temple door
    for i in range(6):
        yy = 1180 - i * 44
        ww = 150 - i * 13
        d.rounded_rectangle([W / 2 - ww, yy, W / 2 + ww, yy + 20], 9,
                            fill=(255, 226, 160, 255))
        d.rounded_rectangle([W / 2 - ww, yy + 14, W / 2 + ww, yy + 24], 9,
                            fill=(196, 138, 44, 255))
    img.alpha_composite(traveller(W / 2, 1148, 380, 5))
    return img


def scene_eclipse():
    rng = random.Random(77)
    img = sky((6, 8, 38), (30, 26, 92), (84, 44, 140)).convert("RGBA")
    img = nebula(img.convert("RGB"), rng,
                 [(255, 190, 90), (150, 90, 255), (255, 110, 180)], 38, 85).convert("RGBA")
    img = stars(img, rng, 420, 0.85)
    cx, cy, r = W / 2, 400, 215
    glow_paste(img, lambda d: d.ellipse([cx - r * 1.5, cy - r * 1.5,
                                         cx + r * 1.5, cy + r * 1.5],
                                        fill=(255, 200, 110, 90)), 44)
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(36):  # corona rays
        ang = math.radians(k * 10 + rng.uniform(-3, 3))
        ln = r * rng.uniform(1.18, 1.62)
        d.line([(cx + r * 1.02 * math.cos(ang), cy + r * 1.02 * math.sin(ang)),
                (cx + ln * math.cos(ang), cy + ln * math.sin(ang))],
               fill=(255, 214, 140, 170), width=5)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(16, 14, 52, 255))
    chrome_ring(d, cx, cy, r + 8, width=15, arc=(0, 360), warm=True)
    glow_paste(img, lambda dd: sigil(dd, cx, cy, 128, 6), 14)
    mountains(d, 1060, (22, 18, 64), rng, peaks=9, amp=170)
    d.rectangle([0, 1100, W, H], fill=(14, 12, 46, 255))
    ground_glow(img, 1140, (255, 200, 110))
    img.alpha_composite(traveller(W / 2, 1218, 480, 6, raise_staff=True))
    return img


SCENES = [
    lambda: scene_gate(0, dawn=False),
    scene_crystal_forest,
    scene_star_lake,
    scene_sigil_city,
    scene_storm,
    scene_temple,
    scene_eclipse,
    lambda: scene_gate(7, dawn=True),
]


def animate_frame(base, t, scene_idx):
    """Slow push-in + drift, twinkle layer, rising motes. t in [0,1)."""
    zoom = lerp(1.0, 1.09, t) if scene_idx % 2 == 0 else lerp(1.09, 1.0, t)
    cw, ch = int(W / zoom), int(H / zoom)
    drift = int(lerp(-14, 14, t)) if scene_idx % 2 else int(lerp(14, -14, t))
    x0 = max(0, min(W - cw, (W - cw) // 2 + drift))
    y0 = max(0, min(H - ch, (H - ch) // 2 + int(lerp(10, -16, t))))
    frame = base.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(frame, "RGBA")
    rng = random.Random(900 + scene_idx)
    for _ in range(90):  # twinkles
        x, y = rng.uniform(0, W), rng.uniform(0, H * 0.9)
        ph = rng.uniform(0, math.tau)
        a = int(90 + 140 * (0.5 + 0.5 * math.sin(ph + t * math.tau * 3)))
        r = rng.choice([1.5, 2.2, 3.0])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 230, a))
    for i in range(26):  # magic motes rising
        seed = random.Random(scene_idx * 100 + i)
        x = seed.uniform(30, W - 30) + 26 * math.sin(t * math.tau + i)
        y = H - ((seed.uniform(0, H) + t * 420) % H)
        r = seed.uniform(2.2, 5.2)
        c = seed.choice([(255, 220, 150), (160, 240, 255), (255, 170, 220)])
        d.ellipse([x - r * 2, y - r * 2, x + r * 2, y + r * 2], fill=c + (46,))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (215,))
    if t < 0.06 or t > 0.94:  # gentle dip between shots, never black
        k = (0.06 - t) / 0.06 if t < 0.06 else (t - 0.94) / 0.06
        dark = Image.new("RGBA", (W, H), (10, 8, 34, int(120 * k)))
        frame.alpha_composite(dark)
    return frame.convert("RGB")


def synth_soundtrack(path, seconds=60.0, rate=44100):
    """Original synth pads: Am - F - C - G, soft arpeggio, slow swell."""
    n = int(seconds * rate)
    t = np.arange(n) / rate
    audio = np.zeros(n)
    chords = [[110.0, 164.81, 261.63, 329.63],      # Am
              [87.31, 130.81, 174.61, 261.63],       # F
              [130.81, 164.81, 196.0, 261.63],       # C
              [98.0, 146.83, 196.0, 246.94]]         # G
    bar = seconds / 8.0
    for i in range(8):
        chord = chords[i % 4]
        start, end = int(i * bar * rate), int((i + 1) * bar * rate)
        seg_t = t[start:end] - i * bar
        env = np.minimum(1, seg_t / 1.6) * np.minimum(1, (bar - seg_t) / 1.6)
        seg = np.zeros(end - start)
        for f in chord:
            seg += 0.16 * np.sin(2 * np.pi * f * seg_t)
            seg += 0.07 * np.sin(2 * np.pi * f * 2.003 * seg_t + 0.6)
            seg += 0.03 * np.sin(2 * np.pi * f * 0.5 * seg_t)
        audio[start:end] += seg * env
        for k in range(8):  # bell arpeggio
            f = chord[k % 4] * (4 if k >= 4 else 2)
            s0 = start + int(k * bar / 8 * rate)
            ln = int(1.4 * rate)
            tt = np.arange(min(ln, n - s0)) / rate
            audio[s0:s0 + len(tt)] += 0.10 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.6)
    shimmer = 0.05 * np.sin(2 * np.pi * 880 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 15))
    audio = audio + shimmer * np.linspace(0.3, 1.0, n)
    fade = np.minimum(1, np.minimum(t / 2.0, (seconds - t) / 3.0))
    audio = np.clip(audio * fade, -0.92, 0.92)
    pcm = (audio * 32767).astype(np.int16)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(stereo.tobytes())


def main():
    out_mp4 = os.path.join(HERE, "video.mp4")
    wav = os.path.join(HERE, "_soundtrack.wav")
    synth_soundtrack(wav, SCENE_SEC * N_SCENES)
    print("rendering scenes...", flush=True)
    bases = [fn() for fn in SCENES]
    for i, base in enumerate(bases):
        base.convert("RGB").save(os.path.join(HERE, f"_scene-{i}.jpg"), quality=88)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
           "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
           "-shortest", "-movflags", "+faststart", out_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = int(SCENE_SEC * FPS)
    for idx, base in enumerate(bases):
        for f in range(frames):
            frame = animate_frame(base, f / frames, idx)
            proc.stdin.write(frame.tobytes())
        print(f"scene {idx + 1}/{N_SCENES} done", flush=True)
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    print(out_mp4)
    return 0


if __name__ == "__main__":
    sys.exit(main())
