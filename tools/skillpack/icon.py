"""The pack's icon: one mark on every plugin, drawn here so it can be redrawn and checked, not edited by hand.

A white checkbox on a full-bleed teal square, its check breaking out through the box's top-right corner: the pack's
name drawn literally, in the teal of the README card. Two colours, no text, everything within 0.41 of the centre so a
round or rounded crop keeps it whole; opaque and square because a directory may mask the corners or not.

Geometry is in a unit square (y down) and scaled to SIZE. tools/draw_icon.py writes it to pack.json's "icon" path;
the build copies that file into every plugin folder (plugin_dirs.py).
"""
from . import raster

SIZE = 1024
TEAL = "#0f6e5c"  # the README card's primary
WHITE = "#ffffff"
BOX = (0.22, 0.28, 0.72, 0.78)  # sits left and low: the check's overhang balances it
BOX_RADIUS, BOX_STROKE = 0.11, 0.075
CHECK = ((0.34, 0.52), (0.46, 0.65), (0.78, 0.27))
CHECK_STROKE, GAP_STROKE = 0.095, 0.19  # the gap: teal either side of the check where it crosses the box
GAP_FROM = 0.4# the gap starts this far along the check's long stroke, so it cuts only the corner it breaks through


def draw(size=SIZE):
    """The icon as size x size 8-bit RGBA rows."""
    s = size
    c = raster.Canvas(s, background=TEAL)
    x0, y0, x1, y1 = (v * s for v in BOX)
    c.paint(raster.outline(raster.rounded_rect(x0, y0, x1, y1, BOX_RADIUS * s), BOX_STROKE * s), WHITE)
    points = [(x * s, y * s) for x, y in CHECK]
    (ax, ay), (bx, by) = points[1:]
    gap = [(ax + (bx - ax) * GAP_FROM, ay + (by - ay) * GAP_FROM), (bx, by)]
    c.paint(raster.polyline(gap, GAP_STROKE * s), TEAL)
    c.paint(raster.polyline(points, CHECK_STROKE * s), WHITE)
    return c.rgba()


def png(size=SIZE):
    return raster.encode(draw(size), size, size)
