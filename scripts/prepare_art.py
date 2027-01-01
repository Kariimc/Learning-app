#!/usr/bin/env python3
"""Art pass: turn the raw generated art into the runtime set the app draws.

Every output is derived from art that already ships in this repository. No new
pictures are generated. Run from the repository root with Pillow, numpy, scipy
and fonttools installed:

    python scripts/prepare_art.py

The steps are idempotent: sprites that are already trimmed and sized are left
alone, and derived pieces are rebuilt from their sources.
"""
import glob
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "assets", "images")
SRC = os.path.join(ROOT, "assets", "source-art", "reading-land")

PILLS = {
    "pill_mint": "hf_20260624_124726_78ddae20-065c-4f9d-8013-3adca54766cd.png",
    "pill_coral": "hf_20260624_124727_cb13215e-83da-4430-91a6-68e5c7ed2a07.png",
    "pill_gold": "hf_20260624_124728_7e236b3f-f150-448e-bb39-1f5cd2ddef6d.png",
}


def _save(im, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path, optimize=True)
    print("wrote", os.path.relpath(path, ROOT), im.size)


def _fit(im, longest):
    if max(im.size) <= longest:
        return im
    k = longest / max(im.size)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))),
                     Image.LANCZOS)


def trim(im, pad=0.03):
    """Crop away transparent padding, ignoring faint stray pixels."""
    im = im.convert("RGBA")
    alpha = np.array(im.getchannel("A"))
    mask = alpha > 40
    labels, n = ndimage.label(mask)
    if n > 1:
        sizes = ndimage.sum(mask, labels, range(1, n + 1))
        keep = np.isin(labels, [i + 1 for i, s in enumerate(sizes) if s > sizes.max() * 0.01])
        mask = keep
    ys, xs = np.where(mask)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    out = im.crop(box)
    p = int(max(out.size) * pad)
    canvas = Image.new("RGBA", (out.width + 2 * p, out.height + 2 * p), (0, 0, 0, 0))
    canvas.paste(out, (p, p))
    return canvas


def sprite(path, longest):
    im = Image.open(path).convert("RGBA")
    alpha = np.array(im.getchannel("A"))
    ys, xs = np.where(alpha > 40)
    fill = max((xs.max() - xs.min()) / im.width, (ys.max() - ys.min()) / im.height)
    if max(im.size) <= longest and fill > 0.9:
        return
    _save(_fit(trim(im), longest), path)


def cut_pill(src, dest):
    """Lift a felt pill off its neutral checkerboard."""
    im = _fit(Image.open(src).convert("RGB"), 1400)
    a = np.asarray(im).astype(np.float32)
    chroma = a.max(2) - a.min(2)
    core = np.percentile(chroma[chroma > 28], 50)
    mask = (chroma > core * 0.55) & (a.max(2) > 110)
    mask = ndimage.binary_opening(mask, iterations=3)
    labels, n = ndimage.label(mask)
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    mask = ndimage.binary_fill_holes(labels == (int(np.argmax(sizes)) + 1))
    mask = ndimage.binary_closing(mask, iterations=8)
    mask = ndimage.gaussian_filter(mask.astype(np.float32), 10) > 0.5
    mask = ndimage.binary_erosion(mask, iterations=3)
    alpha = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    out = im.convert("RGBA")
    out.putalpha(alpha)
    _save(_fit(trim(out, pad=0.01), 900), dest)


def felt_texture(size=512):
    """A tileable felt grain taken from the middle of the gold pill."""
    pill = Image.open(os.path.join(IMG, "ui", "pill_gold.png")).convert("L")
    w, h = pill.size
    patch = pill.crop((int(w * 0.2), int(h * 0.3), int(w * 0.8), int(h * 0.62)))
    a = np.asarray(patch).astype(np.float32)
    grain = a - ndimage.gaussian_filter(a, 3)
    grain = np.clip(grain / (grain.std() + 1e-6), -2.5, 2.5)
    # Scatter overlapping soft-edged samples so no seam or stitch line repeats.
    rng = np.random.default_rng(7)
    n = 64
    win = np.outer(np.hanning(n), np.hanning(n))
    acc = np.zeros((size + n, size + n), np.float32)
    wts = np.zeros_like(acc)
    for y in range(0, size, n // 3):
        for x in range(0, size, n // 3):
            sy = rng.integers(0, grain.shape[0] - n)
            sx = rng.integers(0, grain.shape[1] - n)
            acc[y:y + n, x:x + n] += grain[sy:sy + n, sx:sx + n] * win
            wts[y:y + n, x:x + n] += win ** 2
    out = acc / np.sqrt(wts + 1e-3)
    return out[n // 2:n // 2 + size, n // 2:n // 2 + size]


def felt_shape(mask, color, grain, depth=18, stitch=False):
    """Shade a mask like a stuffed felt cushion."""
    m = mask.astype(np.float32)
    dist = ndimage.distance_transform_edt(mask)
    height = 1 - np.exp(-dist / (depth * 0.6))
    height = ndimage.gaussian_filter(height, 3)
    gy, gx = np.gradient(height)
    light = np.clip(0.97 + (gy * 7 + gx * 3), 0.7, 1.08)
    light = light + grain * 0.018
    rgb = np.array(color, np.float32)[None, None, :] * light[..., None]
    if stitch:
        ring = (dist > depth * 0.55) & (dist < depth * 0.55 + 3)
        yy, xx = np.mgrid[:mask.shape[0], :mask.shape[1]]
        dash = ((xx + yy) // 9) % 2 == 0
        s = ring & dash
        rgb[s] = rgb[s] * 0.82
    alpha = ndimage.gaussian_filter(m, 1.0)
    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def rounded_mask(w, h, r, inset=4):
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).rounded_rectangle((inset, inset, w - inset - 1, h - inset - 1), r, fill=255)
    return np.asarray(im) > 127


def build_felt():
    grain = felt_texture(512)
    ui = os.path.join(IMG, "ui")
    # Nine-slice felt card used behind letters, words and prompts.
    card = felt_shape(rounded_mask(512, 512, 90), (255, 246, 232), grain, depth=40)
    _save(card, os.path.join(ui, "felt_card.png"))
    # Round felt buttons for navigation icons.
    yy, xx = np.mgrid[:256, :256]
    disc = (xx - 128) ** 2 + (yy - 128) ** 2 < 120 ** 2
    g2 = grain[:256, :256]
    for name, col in (("disc_cream", (255, 244, 226)), ("disc_gold", (255, 206, 72)),
                      ("disc_mint", (110, 214, 160)), ("disc_coral", (255, 128, 120))):
        _save(felt_shape(disc, col, g2, depth=22, stitch=True), os.path.join(ui, name + ".png"))
    # Felt balloon for celebrations.
    yy, xx = np.mgrid[:320, :256]
    body = ((xx - 128) / 110) ** 2 + ((yy - 125) / 118) ** 2 < 1
    knot = (yy > 236) & (yy < 262) & (np.abs(xx - 128) < (yy - 232) * 0.7)
    balloon = felt_shape(body | knot, (255, 255, 255), grain[:320, :256], depth=40)
    d = ImageDraw.Draw(balloon)
    d.line([(128, 260), (122, 290), (132, 318)], fill=(120, 110, 120, 255), width=3)
    _save(balloon, os.path.join(IMG, "effects", "balloon.png"))


def build_presplash():
    w, h = 1280, 800
    y = np.linspace(0, 1, h)[:, None, None]
    top, bot = np.array([66, 128, 219]), np.array([255, 230, 168])
    bg = np.broadcast_to(top + (bot - top) * np.clip(y * 1.6, 0, 1), (h, w, 3)).astype(np.uint8)
    im = Image.fromarray(bg).convert("RGBA")
    wool = _fit(Image.open(os.path.join(IMG, "sky", "wool_1.png")).convert("RGBA"), 620)
    im.alpha_composite(wool, ((w - wool.width) // 2, 470))
    rabbit = _fit(Image.open(os.path.join(IMG, "characters", "reading_rabbit", "portrait.png")).convert("RGBA"), 460)
    im.alpha_composite(rabbit, ((w - rabbit.width) // 2, 150))
    _save(im.convert("RGB"), os.path.join(IMG, "ui", "presplash.png"))


def static_font():
    """Bake the variable Fredoka font to a fixed bold weight Kivy can render."""
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    path = os.path.join(ROOT, "assets", "fonts", "Fredoka-Bold.ttf")
    font = TTFont(path)
    if "fvar" not in font:
        return
    inst = instancer.instantiateVariableFont(font, {"wght": 600, "wdth": 100},
                                             updateFontNames=True)
    inst.save(path)
    print("wrote", os.path.relpath(path, ROOT))


def main():
    static_font()
    for name, src in PILLS.items():
        cut_pill(os.path.join(SRC, src), os.path.join(IMG, "ui", name + ".png"))
    build_felt()
    for p in glob.glob(os.path.join(IMG, "cards", "icon_*.png")):
        sprite(p, 512)
    for p in glob.glob(os.path.join(IMG, "characters", "*", "portrait.png")):
        sprite(p, 768)
    for p in glob.glob(os.path.join(IMG, "lands", "*.png")):
        sprite(p, 640)
    for p in glob.glob(os.path.join(IMG, "sky", "wool_*.png")):
        sprite(p, 800)
    for name in ("btn_mint", "btn_coral", "btn_gold", "icon_trace"):
        sprite(os.path.join(IMG, "ui", name + ".png"), 512)
    for p in glob.glob(os.path.join(IMG, "backgrounds", "*.png")):
        im = Image.open(p)
        if max(im.size) > 1920:
            _save(_fit(im.convert("RGB"), 1920), p)
    icon = os.path.join(IMG, "ui", "app_icon.png")
    im = Image.open(icon)
    if max(im.size) > 1024:
        _save(_fit(im.convert("RGB"), 1024), icon)
    build_presplash()


if __name__ == "__main__":
    main()
