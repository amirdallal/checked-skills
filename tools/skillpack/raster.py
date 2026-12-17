"""A small flat-colour rasterizer with the standard library only: shapes as signed distances, edges antialiased by
coverage, written as an 8-bit RGBA PNG and shrunk to an indexed one (png_palette).

Every shape is a function of a point that returns its signed distance in pixels (negative inside). A pixel takes the
shape's colour in proportion to its coverage, clamp(0.5 - distance), painted over what is already there. The same
input always gives the same pixels; the bytes also depend on zlib, so a caller that compares files across machines
compares decoded pixels (`pixels`), not bytes.
"""
import math, struct, zlib

from . import png_palette


def hex_rgb(colour):
    c = colour.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def rounded_rect(x0, y0, x1, y1, r):
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - r, (y1 - y0) / 2 - r

    def d(x, y):
        qx, qy = abs(x - cx) - hx, abs(y - cy) - hy
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
    return d, (x0, y0, x1, y1)


def outline(shape, width):
    """A stroke of `width` centred on a shape's edge."""
    d, (x0, y0, x1, y1) = shape
    h = width / 2
    return (lambda x, y: abs(d(x, y)) - h), (x0 - h, y0 - h, x1 + h, y1 + h)


def circle(cx, cy, r):
    return (lambda x, y: math.hypot(x - cx, y - cy) - r), (cx - r, cy - r, cx + r, cy + r)


def ring(cx, cy, r, width):
    return (lambda x, y: abs(math.hypot(x - cx, y - cy) - r) - width / 2), \
        (cx - r - width, cy - r - width, cx + r + width, cy + r + width)


def polyline(points, width):
    """A stroke through `points` with round caps and joins."""
    segs = list(zip(points, points[1:]))
    half = width / 2

    def d(x, y):
        best = math.inf
        for (ax, ay), (bx, by) in segs:
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
        return best - half
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return d, (min(xs) - half, min(ys) - half, max(xs) + half, max(ys) + half)


def subtract(a, b):
    """Shape a with shape b cut out of it."""
    (da, box), (db, _) = a, b
    return (lambda x, y: max(da(x, y), -db(x, y))), box


class Canvas:
    """size x size pixels, RGBA, starting fully transparent (or filled with `background`)."""

    def __init__(self, size, background=None):
        self.size = size
        fill = (*hex_rgb(background), 1.0) if background else (0, 0, 0, 0.0)
        self.px = [list(fill) for _ in range(size * size)]

    def paint(self, shape, colour, opacity=1.0):
        d, (x0, y0, x1, y1) = shape
        r, g, b = hex_rgb(colour)
        n = self.size
        for py in range(max(0, int(y0) - 1), min(n, int(math.ceil(y1)) + 1)):
            for px in range(max(0, int(x0) - 1), min(n, int(math.ceil(x1)) + 1)):
                cover = min(1.0, max(0.0, 0.5 - d(px + 0.5, py + 0.5))) * opacity
                if cover <= 0:
                    continue
                p = self.px[py * n + px]
                a = cover + p[3] * (1 - cover)
                p[0] = (r * cover + p[0] * p[3] * (1 - cover)) / a
                p[1] = (g * cover + p[1] * p[3] * (1 - cover)) / a
                p[2] = (b * cover + p[2] * p[3] * (1 - cover)) / a
                p[3] = a

    def rgba(self):
        """The pixels as 8-bit RGBA rows (bytes per row)."""
        n, rows = self.size, []
        for y in range(n):
            row = bytearray()
            for p in self.px[y * n:(y + 1) * n]:
                a = round(p[3] * 255)
                row += bytes((round(p[0]), round(p[1]), round(p[2]), a) if a else (0, 0, 0, 0))
            rows.append(bytes(row))
        return rows


def encode(rows, width, height):
    """8-bit RGBA rows as a PNG, then indexed when that is smaller (png_palette)."""
    raw = b"".join(b"\0" + r for r in rows)
    png = (png_palette.SIG + png_palette.chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
           + png_palette.chunk(b"IDAT", zlib.compress(raw, 9)) + png_palette.chunk(b"IEND", b""))
    return png_palette.to_palette(png)


def pixels(png):
    """(width, height, rows of RGBA bytes) of a PNG this module or png_palette wrote: 8-bit RGBA or indexed."""
    head, idat, plte, trns = None, bytearray(), b"", b""
    for kind, body in png_palette.chunks(png):
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        elif kind == b"PLTE":
            plte = body
        elif kind == b"tRNS":
            trns = body
    width, height, depth, kind = head[0], head[1], head[2], head[3]
    if depth != 8 or kind not in (3, 6):
        raise ValueError("only 8-bit RGBA or indexed PNGs are read here")
    rows = png_palette.unfilter(zlib.decompress(bytes(idat)), width, height, 4 if kind == 6 else 1)
    if kind == 6:
        return width, height, rows
    lut = [plte[3 * i:3 * i + 3] + bytes((trns[i] if i < len(trns) else 255,)) for i in range(len(plte) // 3)]
    return width, height, [b"".join(lut[i] for i in row) for row in rows]


def downsample(rows, size, factor):
    """Box-filter RGBA rows of a size x size image down by an integer factor (alpha-weighted), for small previews."""
    out, n, k = [], size // factor, factor * factor
    for by in range(n):
        row = bytearray()
        for bx in range(n):
            r = g = b = a = 0
            for y in range(by * factor, (by + 1) * factor):
                line = rows[y]
                for x in range(bx * factor, (bx + 1) * factor):
                    pa = line[4 * x + 3]
                    r += line[4 * x] * pa
                    g += line[4 * x + 1] * pa
                    b += line[4 * x + 2] * pa
                    a += pa
            row += bytes((r // a, g // a, b // a, a // k)) if a else bytes(4)
        out.append(bytes(row))
    return out
