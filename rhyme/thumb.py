"""
Thumbnails for small children, who can't read: no words. Big laughing faces, bright colours, sun rays, and things a
child points at (balloons, stars, hearts, and what the song is about). Used by rkit.py.

    hero    the song's star fills the frame, Golu peeks in beside it, in the song's own place
    group   everybody together in front of a rainbow
"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from critters import KINDS
from motion import CAST_ART, cover, sprite

TW, TH = 1280, 720
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
SKIES = [((255, 214, 64), (255, 140, 60)), ((110, 220, 255), (40, 130, 245)), ((255, 170, 210), (245, 90, 160)),
         ((180, 240, 120), (50, 185, 95)), ((205, 170, 255), (130, 90, 235))]
# words in the song -> things to float around it
PROPS = [(("बारिश", "बरस", "बूँद", "बूंद", "बादल", "छाता", "सावन"), "☔💧🌈"), (("नहा", "साबुन"), "🛁🫧"), (("पानी", "छप-छप", "छपाक"), "💦🫧"),
         (("परेड", "ढोल", "बैंड"), "🥁🎺"), (("लड्डू", "मिठाई"), "🧁🍬"), (("आम",), "🥭"), (("केला", "केले"), "🍌"),
         (("फूल", "बाग", "बगिया"), "🌸🌻"), (("गेंद",), "⚽"), (("पतंग",), "🪁"), (("रंग",), "🎨🌈"), (("रेल", "स्टेशन"), "🎒🎉"),
         (("नींद", "सो जा", "लोरी"), "🌙💤"), (("नाच",), "🎉"), (("छींक",), "🤧"), (("गाजर",), "🥕"), (("मछली",), "🐠")]


def props_for(script):
    text = " ".join(b.get("say_hi", "") for s in script["scenes"] for b in s["beats"])
    words = text.split()
    found = []
    for keys, icons in PROPS:
        # whole words (or their beginnings): "आम" must not match inside another word
        if any((k in text) if " " in k else any(w == k or (len(k) > 2 and w.startswith(k)) for w in words) for k in keys):
            found += list(icons)
    return list(dict.fromkeys(found))[:4] + ["🎈", "⭐", "💖"]


def emoji(ch, size):
    if not os.path.exists(EMOJI):
        return None
    im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), ch, font=ImageFont.truetype(EMOJI, 109), embedded_color=True)
    box = im.getbbox()
    if not box:
        return None
    im = im.crop(box)
    s = size / max(im.size)
    return im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)


def face(kind):
    """The character as a bust (laughing if happy.py has made it), or whole for the train, sun, star ..."""
    import happy
    path = happy.path_of(kind)
    if os.path.exists(path) and kind not in happy.needed([kind]):
        cut = os.path.join(CAST_ART, f"{kind}_happy_cut.png")
        if not os.path.exists(cut) or os.path.getmtime(cut) < os.path.getmtime(path):
            import cutout
            cutout.cut(Image.open(path)).save(cut)
        return Image.open(cut).convert("RGBA")
    spr = sprite(kind)
    if spr is None:
        from critters import Critter
        return Critter(kind).image(0.7, False, 0.2)
    if kind in happy.SKIP:
        return spr
    return spr.crop((0, 0, spr.width, int(spr.height * happy.CROP.get(kind, 0.58))))


def sticker(spr, height, max_w, angle, outline=11):
    """Scaled, tilted, vivid, with a thick white edge and a soft shadow, like a cut-out sticker."""
    s = min(height / spr.height, max_w / spr.width)
    spr = spr.resize((int(spr.width * s), int(spr.height * s)), Image.LANCZOS)
    alpha = spr.getchannel("A")
    rgb = ImageEnhance.Brightness(ImageEnhance.Color(spr.convert("RGB")).enhance(1.2)).enhance(1.06)
    rgb.putalpha(alpha)
    pad = outline * 4
    body = Image.new("RGBA", (rgb.width + 2 * pad, rgb.height + 2 * pad), (0, 0, 0, 0))
    body.paste(rgb, (pad, pad))
    body = body.rotate(angle, resample=Image.BICUBIC, expand=True)
    a = body.getchannel("A")
    edge = a.point(lambda v: 255 if v > 110 else 0).filter(ImageFilter.GaussianBlur(outline))
    edge = edge.point(lambda v: min(255, max(0, (v - 12) * 12)))
    shadow = ImageChops.offset(edge, 8, 12).filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * 0.5))
    out = Image.new("RGBA", body.size, (20, 20, 60, 0))
    out.putalpha(shadow)
    white = Image.new("RGBA", body.size, (255, 255, 255, 0))
    white.putalpha(edge)
    out.alpha_composite(white)
    out.alpha_composite(body)
    return out, pad


def rays(img, cx, cy, colour=(255, 255, 255), strength=90, n=14):
    layer = Image.new("L", (TW, TH), 0)
    d = ImageDraw.Draw(layer)
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 0.5) / n
        d.polygon([(cx, cy), (cx + 2000 * math.cos(a), cy + 2000 * math.sin(a)),
                   (cx + 2000 * math.cos(b), cy + 2000 * math.sin(b))], fill=strength)
    tint = Image.new("RGBA", (TW, TH), colour + (0,))
    tint.putalpha(layer.filter(ImageFilter.GaussianBlur(3)))
    img.alpha_composite(tint)
    glow = Image.new("L", (TW, TH), 0)
    ImageDraw.Draw(glow).ellipse([cx - 430, cy - 360, cx + 430, cy + 360], fill=190)
    tint = Image.new("RGBA", (TW, TH), (255, 252, 215, 0))
    tint.putalpha(glow.filter(ImageFilter.GaussianBlur(90)))
    img.alpha_composite(tint)


def rainbow(img):
    layer = Image.new("RGBA", (TW * 2, TH * 2), (0, 0, 0, 0))   # twice the size, then shrunk: smooth edges
    d = ImageDraw.Draw(layer)
    for k, c in enumerate([(255, 70, 80), (255, 150, 40), (255, 225, 60), (70, 205, 90), (50, 150, 255), (150, 90, 240)]):
        r = 1180 - k * 80
        d.arc([TW - r, TH * 2 - r, TW + r, TH * 2 + r], 180, 360, fill=c + (235,), width=82)
    img.alpha_composite(layer.resize((TW, TH), Image.LANCZOS))


def make(layout, kinds, script, background=None):
    """One thumbnail (RGBA). kinds: the song's star first. background: the song's own picture without its characters."""
    rng = random.Random(sum(map(ord, script["title"])) + len(layout))
    kinds = [k for k in kinds if k in KINDS][:3]
    lead, rest = kinds[0], kinds[1:]
    if layout == "group" or background is None:
        top, bottom = SKIES[sum(map(ord, script["title"])) % len(SKIES)]
        strip = Image.new("RGB", (1, TH))
        for y in range(TH):
            strip.putpixel((0, y), tuple(int(a + (b - a) * y / TH) for a, b in zip(top, bottom)))
        img = strip.resize((TW, TH)).convert("RGBA")
        rays(img, TW / 2, TH * 0.55)
        if layout == "group":
            rainbow(img)
    else:
        img = cover(background.convert("RGB"), TW, TH).filter(ImageFilter.GaussianBlur(4))
        img = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(1.15)).enhance(1.1).convert("RGBA")
        rays(img, TW * 0.4, TH * 0.45, colour=(255, 250, 190), strength=80)

    # who stands where: (kind, middle x, height, widest, tilt), drawn back to front
    if not rest:
        spots = [(lead, 0.5, 0.98, 0.8, -4)]
    elif layout == "group" and len(rest) == 2:
        spots = [(rest[0], 0.17, 0.66, 0.36, 7), (rest[1], 0.83, 0.66, 0.36, -7), (lead, 0.5, 0.9, 0.5, 0)]
    elif layout == "group":
        spots = [(lead, 0.69, 0.84, 0.54, -5), (rest[0], 0.28, 0.82, 0.46, 5)]
    else:
        spots = [(lead, 0.36, 0.98, 0.66, 5), (rest[0], 0.81, 0.76, 0.42, -7)]
    taken = Image.new("L", (TW, TH), 0)
    for kind, x, h, w, tilt in spots:
        art, pad = sticker(face(kind), TH * h * (0.9 if kind == "train" else 1), TW * w, tilt)
        floats = KINDS[kind][4]
        px = int(TW * x - art.width / 2)
        # busts are cut straight at the bottom: pushed below the edge, deep enough to hide the tilted cut
        sink = pad + int(abs(math.sin(math.radians(tilt))) * art.width)
        py = int((TH - art.height) / 2) if floats else TH - art.height + sink
        if kind == "train":   # whole, not a bust: its wheels stay in the picture
            py = TH - art.height + pad // 2
        img.paste(art, (px, py), art)
        taken.paste(255, (px, py), art.getchannel("A").point(lambda v: 255 if v > 60 else 0))
    taken.paste(255, (TW - 220, TH - 110, TW, TH))   # YouTube writes the length there

    # things to point at, only where they don't cover anyone
    icons = props_for(script)
    count = 0
    for tries in range(400):
        size = rng.randint(105, 150) if count < 5 else rng.randint(60, 90)
        art = emoji(icons[count % len(icons)], size)
        if art is None or count >= 10:
            break
        art = art.rotate(rng.uniform(-18, 18), resample=Image.BICUBIC, expand=True)
        x, y = rng.randint(8, TW - art.width - 8), rng.randint(8, TH - art.height - 8)
        box = (x - 8, y - 8, x + art.width + 8, y + art.height + 8)
        if taken.crop(box).getbbox():
            continue
        white = Image.new("RGBA", (art.width + 24, art.height + 24), (0, 0, 0, 0))
        white.paste(art, (12, 12))
        edge = white.getchannel("A").filter(ImageFilter.GaussianBlur(4)).point(lambda v: min(255, max(0, (v - 12) * 12)))
        base = Image.new("RGBA", white.size, (255, 255, 255, 0))
        base.putalpha(edge)
        base.alpha_composite(white)
        img.alpha_composite(base, (max(0, x - 12), max(0, y - 12)))
        taken.paste(255, box)
        count += 1
    return img
