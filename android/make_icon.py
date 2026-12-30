"""
Draw the app icon.

No drawing library is used - the picture is worked out pixel by pixel and
written as a PNG with Python's own zlib, so the app is built with nothing
beyond what Python already carries.
"""
import math
import os
import struct
import zlib

NAVY = (15, 42, 74)
BLUE = (29, 78, 137)
WHITE = (255, 255, 255)
AMBER = (240, 176, 62)


def shade(top, bottom, t):
    return tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))


def rounded(x, y, size, radius):
    """Inside a rounded square, with a soft edge."""
    cx = min(max(x, radius), size - radius)
    cy = min(max(y, radius), size - radius)
    d = math.hypot(x - cx, y - cy)
    return max(0.0, min(1.0, (radius - d) + 0.5)) if d > 0 else 1.0


def basket(x, y, size):
    """A shopping basket: a tapered body, a handle, and two slats."""
    u = size / 100.0                      # work in hundredths, then scale
    px, py = x / u, y / u

    cover = 0.0

    # Body: a trapezoid, wider at the top, with rounded lower corners.
    top, bottom = 44.0, 78.0
    if top <= py <= bottom:
        t = (py - top) / (bottom - top)
        half = 30.0 - 8.0 * t
        edge = abs(px - 50.0)
        soft = max(0.0, min(1.0, (half - edge) + 0.5))
        cover = max(cover, soft)

    # Handle: a half ring standing on the rim.
    r_out, r_in = 19.0, 14.0
    dx, dy = px - 50.0, py - 44.0
    if dy <= 0:
        d = math.hypot(dx, dy)
        ring = min(max((d - r_in) + 0.5, 0.0), 1.0) * \
               min(max((r_out - d) + 0.5, 0.0), 1.0)
        cover = max(cover, ring)

    return max(0.0, min(1.0, cover))


def slats(x, y, size):
    """Two darker lines across the basket, so it reads as a basket."""
    u = size / 100.0
    px, py = x / u, y / u
    for line_y in (56.0, 67.0):
        if abs(py - line_y) <= 1.6:
            t = (py - 44.0) / 34.0
            half = 30.0 - 8.0 * t - 5.0
            if abs(px - 50.0) <= half:
                return min(1.0, (1.6 - abs(py - line_y)) + 0.5)
    return 0.0


def draw(size):
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            bg = shade(BLUE, NAVY, y / max(1, size - 1))
            a = rounded(x + 0.5, y + 0.5, size, size * 0.21)
            r, g, b = bg

            cover = basket(x + 0.5, y + 0.5, size)
            if cover > 0:
                r, g, b = (round(c + (w - c) * cover)
                           for c, w in zip((r, g, b), WHITE))
            cut = slats(x + 0.5, y + 0.5, size)
            if cut > 0 and cover > 0:
                r, g, b = (round(c + (w - c) * cut * cover)
                           for c, w in zip((r, g, b), BLUE))

            # A small amber dot: the price tag.
            u = size / 100.0
            if math.hypot(x / u - 69.0, y / u - 32.0) <= 7.0:
                r, g, b = AMBER

            row += bytes((r, g, b, round(255 * a)))
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    size = len(rows)
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    res = os.path.join(here, "app", "src", "main", "res")
    for folder, size in (("mipmap-mdpi", 48), ("mipmap-hdpi", 72),
                         ("mipmap-xhdpi", 96), ("mipmap-xxhdpi", 144),
                         ("mipmap-xxxhdpi", 192)):
        target = os.path.join(res, folder, "ic_launcher.png")
        write_png(target, draw(size))
        print(f"  {folder:<16} {size}x{size}")
    print("icon drawn")
