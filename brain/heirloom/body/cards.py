"""What the projector draws besides the photo itself (Nov 18).

    date_stamp(image, when)   the orange date a film camera burns into the corner of a print
    tape_label(when, said)    a cassette label for a voice memory: when it was recorded, and its first words

Both are drawn here in the brain, so the projector in Unity (and on the real droid) just shows a picture.
Riya: "date stamps on everything".
"""
from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path

ORANGE = (255, 138, 36)        # the LED orange of a 90s point-and-shoot date back
CREAM = (239, 230, 210)
OXBLOOD = (110, 31, 26)
INK = (42, 36, 32)


def _font(size: int):
    from PIL import ImageFont
    for name in ("consola.ttf", "cour.ttf", "DejaVuSansMono.ttf"):     # Windows first, then Linux
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def date_stamp(im, when: datetime | None):
    """Burn the date into the bottom right corner, film camera style: 11 18 '26."""
    if when is None:
        return im
    from PIL import Image, ImageDraw, ImageFilter
    im = im.convert("RGB")
    w, h = im.size
    text = when.strftime("%m %d '%y")
    font = _font(max(14, int(h * 0.055)))
    box = ImageDraw.Draw(im).textbbox((0, 0), text, font=font)
    x, y = w - (box[2] - box[0]) - int(w * 0.04), h - (box[3] - box[1]) - int(h * 0.07)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((x, y), text, font=font, fill=ORANGE + (255,))
    glow = layer.filter(ImageFilter.GaussianBlur(radius=max(2, h // 200)))
    out = Image.alpha_composite(im.convert("RGBA"), glow)
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def tape_label(when: datetime | None, said: str) -> Path:
    """A cassette label card for a voice memory. Returns a png in the temp folder."""
    from PIL import Image, ImageDraw
    w, h = 1024, 640
    im = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 70], fill=OXBLOOD)
    d.rectangle([0, h - 40, w, h], fill=OXBLOOD)
    d.text((40, 16), "VOICE MEMORY", font=_font(38), fill=CREAM)
    big = when.strftime("%b %d %Y").upper() if when else "UNDATED"
    small = when.strftime("%I:%M %p").lstrip("0") if when else ""
    d.text((40, 120), big, font=_font(96), fill=INK)
    d.text((44, 240), small, font=_font(52), fill=OXBLOOD)
    words = said.split()
    first = " ".join(words[:12]) + ("..." if len(words) > 12 else "")
    lines, line = [], ""
    for word in f'"{first}"'.split():
        if len(line) + len(word) > 34:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    lines.append(line)
    for i, ln in enumerate(lines[:3]):
        d.text((44, 340 + i * 62), ln, font=_font(46), fill=INK)
    path = Path(tempfile.gettempdir()) / "heirloom_tape_label.png"
    im.save(path)
    return path

