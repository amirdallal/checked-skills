"""png_palette turns the map's RGBA PNG into an indexed one: same pixels when it can, near ones when it cannot."""
import struct, sys, unittest, zlib

from helpers import TOOLS

sys.path.insert(0, str(TOOLS))
from skillpack import png_palette  # noqa: E402


def predictor(kind, a, b, c):
    if kind == 1:
        return a
    if kind == 2:
        return b
    if kind == 3:
        return (a + b) // 2
    if kind == 4:
        pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
        return a if pa <= pb and pa <= pc else b if pb <= pc else c
    return 0


def rgba_png(rows):
    """An 8-bit RGBA PNG of `rows` (lists of (r, g, b, a)), row y filtered with type y % 5, so every filter is read."""
    width, height, bpp = len(rows[0]), len(rows), 4
    prev, data = bytes(width * bpp), bytearray()
    for y, row in enumerate(rows):
        line, kind = bytes(v for px in row for v in px), y % 5
        data.append(kind)
        for i, x in enumerate(line):
            a = line[i - bpp] if i >= bpp else 0
            c = prev[i - bpp] if i >= bpp else 0
            data.append((x - predictor(kind, a, prev[i], c)) & 255)
        prev = line
    return (png_palette.SIG + png_palette.chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + png_palette.chunk(b"IDAT", zlib.compress(bytes(data))) + png_palette.chunk(b"IEND", b""))


def pixels(png):
    """Every pixel of an indexed or RGBA PNG, as (r, g, b, a) rows."""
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
    width, height, _, colour = head[:4]
    bpp = 4 if colour == 6 else 1
    rows = png_palette.unfilter(zlib.decompress(bytes(idat)), width, height, bpp)
    if colour == 6:
        return [[tuple(r[i:i + 4]) for i in range(0, len(r), 4)] for r in rows]
    alpha = trns + b"\xff" * (len(plte) // 3 - len(trns))
    return [[(*plte[3 * i:3 * i + 3], alpha[i]) for i in r] for r in rows]


def pattern(width, height, colours):
    return [[colours[(x * 7 + y * 3) % len(colours)] for x in range(width)] for y in range(height)]


class PaletteTest(unittest.TestCase):
    def test_reads_every_png_filter(self):
        rows = pattern(9, 10, [(10, 200, 30, 255), (250, 1, 128, 40), (0, 0, 0, 0), (77, 77, 77, 255)])
        self.assertEqual(pixels(rgba_png(rows)), rows)

    def test_few_colours_convert_without_loss(self):
        rows = pattern(40, 30, [(i * 9 % 256, 255 - i, i * 3, 255 if i % 3 else 90) for i in range(50)])
        png = rgba_png(rows)
        out = png_palette.to_palette(png)
        self.assertEqual(struct.unpack(">IIBBBBB", next(png_palette.chunks(out))[1])[3], 3, "not an indexed PNG")
        self.assertEqual(pixels(out), rows)
        self.assertLess(len(out), len(png))

    def test_many_colours_fit_the_palette_and_area_colours_stay_exact(self):
        # Three large fills, and 900 near-unique edge colours in a thin band, as antialiased text gives.
        fills = [(230, 244, 236, 255), (20, 110, 90, 255), (255, 255, 255, 0)]
        rows = pattern(120, 120, fills)
        for x in range(120):
            for y in range(110, 120):
                rows[y][x] = (x * 2, (y * 17 + x) % 256, (x * y) % 256, 128 + x % 128)
        png = rgba_png(rows)
        out = png_palette.to_palette(png)
        self.assertEqual(out, png_palette.to_palette(png), "the same input must give the same bytes")
        plte = dict(png_palette.chunks(out))[b"PLTE"]
        self.assertLessEqual(len(plte) // 3, 256)
        got = pixels(out)
        for y in range(110):
            self.assertEqual(got[y], rows[y], f"row {y}: an area colour moved")
        # The edge colours take a near palette colour, not any one: at most a 40-step move per premultiplied channel.
        pre = png_palette.premultiplied
        worst = max(png_palette.distance(pre(int.from_bytes(bytes(a), sys.byteorder)), pre(int.from_bytes(bytes(b), sys.byteorder)))
                    for y in range(110, 120) for a, b in zip(rows[y], got[y]))
        self.assertLessEqual(worst, 4 * 40 * 40, "an edge colour moved too far")

    def test_anything_else_is_returned_unchanged(self):
        rgb = (png_palette.SIG + png_palette.chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
               + png_palette.chunk(b"IDAT", zlib.compress(b"\0\1\2\3")) + png_palette.chunk(b"IEND", b""))
        self.assertEqual(png_palette.to_palette(rgb), rgb)
        self.assertEqual(png_palette.to_palette(b"not a png"), b"not a png")


if __name__ == "__main__":
    unittest.main()
