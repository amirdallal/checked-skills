#!/usr/bin/env python3
"""Draw the pack's icon (tools/skillpack/icon.py) to the path pack.json names as "icon".

  python tools/draw_icon.py                  write the icon (then run build_catalog.py to copy it into plugins/)
  python tools/draw_icon.py --check          write nothing; exit 1 if the committed icon's pixels differ from a redraw
  python tools/draw_icon.py --sheet OUT.png  also write a review sheet: the icon at 512 px and at 32 px, on a
                                             light page and a dark one

--check compares decoded pixels, not bytes: the bytes also depend on the zlib that compressed them. The drawing is
antialiased in more than 256 colours and shipped as an indexed PNG (png_palette), so the redraw is compared after the
same reduction. Standard library only.
"""
import argparse, json, sys, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skillpack import icon, plugin_dirs, raster  # noqa: E402

LIGHT, DARK = "#eef2f0", "#111a18"  # the pages of the README pictures, light and dark
LARGE, SMALL = 512, 32


def sheet(rows):
    """At 512 px on light and dark, then the 32 px box-filtered copy on each, shown at 1:1 and at 8x, side by side."""
    size, big, pad = len(rows), LARGE, 48
    small = raster.downsample(rows, size, size // SMALL)
    rows = raster.downsample(rows, size, size // big)
    zoom = SMALL * 8
    width, height = pad + 2 * (big + pad), pad + big + pad + zoom + pad
    bg = [bytes((*raster.hex_rgb(c), 255)) for c in (LIGHT, DARK)]
    out = [bytearray(bg[0] * (width // 2) + bg[1] * (width - width // 2)) for _ in range(height)]

    def blit(src, x0, y0, scale=1):
        for y, line in enumerate(src):
            for dy in range(scale):
                row = out[y0 + y * scale + dy]
                for x in range(len(line) // 4):
                    r, g, b, a = line[4 * x:4 * x + 4]
                    for dx in range(scale):
                        i = 4 * (x0 + x * scale + dx)
                        under = row[i:i + 3]
                        row[i:i + 4] = bytes((round(r * a / 255 + under[0] * (255 - a) / 255),
                                              round(g * a / 255 + under[1] * (255 - a) / 255),
                                              round(b * a / 255 + under[2] * (255 - a) / 255), 255))

    half = width // 2
    for side in (0, 1):
        x = side * half + (half - big) // 2
        blit(rows, x, pad)
        y2 = pad + big + pad
        blit(small, x, y2 + (zoom - SMALL) // 2)
        blit(small, x + SMALL + pad, y2, scale=8)
    return raster.encode([bytes(r) for r in out], width, height)


def current(path):
    """The pixels of the icon on disk, or None when it is missing or not a PNG this tool reads (so it is redrawn)."""
    try:
        return raster.pixels(path.read_bytes())
    except (OSError, ValueError, IndexError, zlib.error):
        return None


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the pack's root folder (default: .)")
    ap.add_argument("--check", action="store_true", help="compare the committed icon with a redraw instead of writing")
    ap.add_argument("--sheet", help="also write a review sheet PNG here")
    a = ap.parse_args(argv)
    root = Path(a.root)
    rel = json.loads((root / "pack.json").read_text(encoding="utf-8")).get("icon")
    target = plugin_dirs.icon_file(root, rel)
    if target is None:
        print("draw_icon: pack.json must name an \"icon\" path inside the pack, outside plugins/", file=sys.stderr)
        return 1
    data = icon.png()
    want = raster.pixels(data)  # what ships: the drawing after its palette reduction
    if a.sheet:
        Path(a.sheet).write_bytes(sheet(want[2]))
        print(f"draw_icon: wrote the review sheet {a.sheet}")
    if a.check:
        if not target.is_file():
            print(f"{rel}: missing: run python tools/draw_icon.py")
            return 1
        if current(target) != want:
            print(f"{rel}: differs from tools/skillpack/icon.py: run python tools/draw_icon.py")
            return 1
        print(f"draw_icon: {rel} matches the drawing")
        return 0
    if current(target) == want:
        print(f"draw_icon: {rel} already matches the drawing")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    print(f"draw_icon: wrote {rel} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(run())
