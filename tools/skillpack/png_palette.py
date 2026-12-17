"""Shrink an 8-bit RGBA PNG to an indexed one (at most 256 colours, alpha kept), with the standard library only.

The skills map is flat colour and antialiased text: a few dozen colours cover nearly every pixel, and the rest are edge
blends. The palette is chosen deterministically (most frequent colours first, each at least a set distance from the
ones already kept, the distance the smallest that fits the palette), and every pixel takes its nearest palette colour.
Distances are measured on alpha-premultiplied values, so a faint edge pixel may move a little and an opaque one barely.
A PNG with 256 colours or fewer converts without loss. Anything this module does not read (16-bit, interlaced, not
RGBA) is returned unchanged.
"""
import struct, sys, zlib
from array import array
from collections import Counter

SIG = b"\x89PNG\r\n\x1a\n"


def chunks(png):
    i = len(SIG)
    while i + 8 <= len(png):
        n, kind = struct.unpack(">I4s", png[i:i + 8])
        yield kind, png[i + 8:i + 8 + n]
        i += 12 + n


def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def unfilter(raw, width, height, bpp=4):
    """The pixel rows of a decompressed IDAT stream, filters undone."""
    stride, prev, rows = width * bpp, bytearray(width * bpp), []
    for y in range(height):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if kind == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif kind == 2:
            line = bytearray((x + p) & 255 for x, p in zip(line, prev))
        elif kind == 3:
            for i in range(stride):
                line[i] = (line[i] + ((line[i - bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
        elif kind == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b, c = prev[i], (prev[i - bpp] if i >= bpp else 0)
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif kind != 0:
            raise ValueError(f"row {y}: unknown PNG filter {kind}")
        rows.append(bytes(line))
        prev = line
    return rows


def premultiplied(key):
    r, g, b, a = key.to_bytes(4, sys.byteorder)
    return r * a // 255, g * a // 255, b * a // 255, a


def distance(p, q):
    return sum((x - y) * (x - y) for x, y in zip(p, q))


def pick(counts, size):
    """At most `size` colours. Every colour that covers an area (1 pixel in 5,000 or more, up to half the palette) is
    kept exactly, so no fill or text colour moves. The rest are taken by frequency, each at least `gap` from those
    kept, with the smallest gap that fits."""
    order = [k for k, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    pre = {k: premultiplied(k) for k in order}
    area = sum(counts.values()) / 5000
    solid = [k for k in order[:size // 2] if counts[k] >= area]

    def greedy(gap):
        kept = list(solid)
        for k in order[len(solid):]:
            if all(distance(pre[k], pre[c]) >= gap for c in kept):
                kept.append(k)
                if len(kept) > size:
                    return None
        return kept

    lo, hi = 1, 4 * 255 * 255 + 1
    while lo < hi:
        mid = (lo + hi) // 2
        if greedy(mid) is None:
            lo = mid + 1
        else:
            hi = mid
    return greedy(lo), pre


def to_palette(png, size=256):
    """The PNG as an indexed PNG of at most `size` colours, or the input unchanged if it is not plain 8-bit RGBA."""
    if not png.startswith(SIG):
        return png
    head, idat = None, bytearray()
    for kind, body in chunks(png):
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
    if head is None or head[2:] != (8, 6, 0, 0, 0) or array("I").itemsize != 4:
        return png
    width, height = head[:2]
    rows = [array("I", row) for row in unfilter(zlib.decompress(bytes(idat)), width, height)]
    counts = Counter()
    for row in rows:
        counts.update(row)
    if len(counts) <= size:
        palette, lut = sorted(counts), None
    else:
        palette, pre = pick(counts, size)
        lut = {k: min(range(len(palette)), key=lambda i: distance(pre[k], pre[palette[i]])) for k in counts}
    index = lut or {k: i for i, k in enumerate(palette)}
    data = b"".join(b"\0" + bytes(index[p] for p in row) for row in rows)
    rgba = [k.to_bytes(4, sys.byteorder) for k in palette]
    alpha = bytes(c[3] for c in rgba).rstrip(b"\xff")
    out = SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
    out += chunk(b"PLTE", b"".join(c[:3] for c in rgba))
    if alpha:
        out += chunk(b"tRNS", alpha)
    out += chunk(b"IDAT", zlib.compress(data, 9)) + chunk(b"IEND", b"")
    return out if len(out) < len(png) else png
