"""The pack's icon: drawn by tools/draw_icon.py, held to a plugin directory's limits, copied into every plugin folder by
the build (so --check covers the copies), and red when a copy or the drawing drifts."""
import json, struct, sys, tempfile, unittest
from pathlib import Path

from helpers import REPO, TOOLS, PackCase, tool

sys.path.insert(0, str(TOOLS))
from skillpack import icon, plugin_dirs, raster  # noqa: E402

ICON = "assets/icon.png"
PLUGINS = ("garden-check", "writing")


def solid_png(width, height, colour="#0f6e5c"):
    row = bytes((*raster.hex_rgb(colour), 255)) * width
    return raster.encode([row] * height, width, height)


def header_png(width, height):
    """Only a PNG's signature and IHDR: enough for the size check, which reads no pixels."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return raster.png_palette.SIG + raster.png_palette.chunk(b"IHDR", ihdr)


class Drawing(unittest.TestCase):
    """The committed icon is what icon.py draws, within the directory's limits, in the pack's two colours."""

    def test_the_committed_icon_matches_a_redraw(self):
        code, out = tool("draw_icon", "--check", "--root", REPO)
        self.assertEqual(code, 0, out)

    def test_the_pack_names_the_icon_and_it_fits_a_plugin_directory(self):
        pack = json.loads((REPO / "pack.json").read_text(encoding="utf-8"))
        self.assertEqual(pack["icon"], ICON)
        data = (REPO / ICON).read_bytes()
        width, height, _ = raster.pixels(data)
        self.assertEqual((width, height), (icon.SIZE, icon.SIZE))
        self.assertTrue(plugin_dirs.ICON_PX[0] <= width <= plugin_dirs.ICON_PX[1])
        self.assertLess(len(data), plugin_dirs.ICON_BYTES)

    def test_opaque_and_only_teal_white_and_their_blends(self):
        """Opaque, so a directory's mask or page colour cannot change it; and no third colour crept in."""
        _, _, rows = raster.pixels((REPO / ICON).read_bytes())
        teal, white = raster.hex_rgb(icon.TEAL), raster.hex_rgb(icon.WHITE)
        for row in rows:
            for i in range(0, len(row), 4):
                r, g, b, a = row[i:i + 4]
                self.assertEqual(a, 255)
                t = (r - teal[0]) / (white[0] - teal[0])  # how far towards white; g and b must agree
                for got, lo, hi in ((g, teal[1], white[1]), (b, teal[2], white[2])):
                    self.assertLessEqual(abs(got - (lo + t * (hi - lo))), 6, (r, g, b))

    def test_the_mark_survives_32_px(self):
        """At 32 px the box, the check and the gap are still there: white in the box's left side and in the check's
        top end, teal inside the box, and teal in the gap where the check breaks out of the box's top edge."""
        _, _, rows = raster.pixels((REPO / ICON).read_bytes())
        small = raster.downsample(rows, icon.SIZE, icon.SIZE // 32)

        def lum(x, y):
            return sum(small[int(y * 32)][4 * int(x * 32):4 * int(x * 32) + 3]) / 3

        teal = sum(raster.hex_rgb(icon.TEAL)) / 3
        self.assertGreater(lum(icon.BOX[0], 0.55), 180, "the box's left side")
        self.assertGreater(lum(*icon.CHECK[2]), 180, "the check's top end")
        self.assertLess(abs(lum(0.40, 0.40) - teal), 20, "inside the box stays teal")
        self.assertGreater(lum(0.50, icon.BOX[1]), 180, "the box's top edge, left of the check")
        # (0.678, 0.30) lies on the box's top-right corner stroke, 0.059 from the check's centre line: outside the check
        # (0.0475) and inside the gap (0.095). Without the gap this cell is white.
        self.assertLess(abs(lum(0.678, 0.30) - teal), 20, "the gap where the check breaks out of the corner")

    def test_a_changed_drawing_is_red(self):
        tmp = Path(self._tmp()) / "pack"
        tmp.mkdir()
        (tmp / "pack.json").write_text(json.dumps({"icon": ICON}), encoding="utf-8")
        (tmp / "assets").mkdir()
        (tmp / ICON).write_bytes(solid_png(icon.SIZE, icon.SIZE))
        code, out = tool("draw_icon", "--check", "--root", tmp)
        self.assertEqual(code, 1, out)
        self.assertIn(f"{ICON}: differs from tools/skillpack/icon.py", out)
        code, out = tool("draw_icon", "--root", tmp)
        self.assertEqual(code, 0, out)
        code, out = tool("draw_icon", "--check", "--root", tmp)
        self.assertEqual(code, 0, out)

    def test_a_damaged_icon_is_red_then_redrawn(self):
        tmp = Path(self._tmp())
        (tmp / "pack.json").write_text(json.dumps({"icon": ICON}), encoding="utf-8")
        (tmp / "assets").mkdir()
        (tmp / ICON).write_bytes(b"not a png")
        code, out = tool("draw_icon", "--check", "--root", tmp)
        self.assertEqual(code, 1, out)
        self.assertIn(f"{ICON}: differs from tools/skillpack/icon.py", out)
        self.assertNotIn("Traceback", out)
        code, out = tool("draw_icon", "--root", tmp)
        self.assertEqual(code, 0, out)
        self.assertIn(f"draw_icon: wrote {ICON}", out)

    def test_an_icon_path_outside_the_pack_is_refused(self):
        tmp = Path(self._tmp()) / "pack"
        tmp.mkdir()
        (tmp / "pack.json").write_text(json.dumps({"icon": "../escaped.png"}), encoding="utf-8")
        code, out = tool("draw_icon", "--root", tmp)
        self.assertEqual(code, 1, out)
        self.assertIn("inside the pack, outside plugins/", out)
        self.assertFalse((tmp.parent / "escaped.png").exists())

    def _tmp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return d.name


class Raster(unittest.TestCase):
    def test_pixels_reads_back_rgba_and_indexed_with_alpha(self):
        small = [b"".join(bytes((40 * x, 50 * y, 7, 255 - 60 * x)) for x in range(4)) for y in range(4)]
        big = [b"".join(bytes((x // 16 * 30, y // 16 * 30, 99, 255 - x // 32 * 60)) for x in range(128))
               for y in range(128)]  # 64 flat blocks, part transparent: indexed with a tRNS chunk is smaller
        for rows, size, kind in ((small, 4, 6), (big, 128, 3)):
            png = raster.encode(rows, size, size)
            head = dict(raster.png_palette.chunks(png))
            self.assertEqual(head[b"IHDR"][9], kind)
            if kind == 3:
                self.assertIn(b"tRNS", head)
            self.assertEqual(raster.pixels(png), (size, size, rows))

    def test_a_file_that_is_not_a_png_is_a_clean_error(self):
        for data in (b"", b"GIF89a", raster.png_palette.SIG + bytes(8)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                raster.pixels(data)


class PluginIcon(PackCase):
    """pack.json "icon" reaches every plugin folder as a byte copy, and is held to a plugin directory's limits."""

    def add_icon(self, data=None):
        self.path("assets").mkdir(exist_ok=True)
        self.path(ICON).write_bytes(data if data is not None else solid_png(512, 512))
        self.edit_json("pack.json", lambda p: p.update(icon=ICON))

    def copy(self, plugin):
        return self.path(f"plugins/fixture-pack-{plugin}/{plugin_dirs.ICON}")

    def test_no_icon_named_means_no_icon_copied(self):
        for plugin in PLUGINS:
            self.assertFalse(self.copy(plugin).exists())
        self.assertValid()

    def test_the_icon_is_copied_into_every_plugin_and_checked(self):
        self.add_icon()
        self.assertRed(f"fixture-pack-writing/{plugin_dirs.ICON}: generated file missing")
        self.build()
        for plugin in PLUGINS:
            self.assertEqual(self.copy(plugin).read_bytes(), self.path(ICON).read_bytes())
        self.assertValid()

    def test_a_hand_edited_copy_is_red_and_a_rebuild_restores_it(self):
        self.add_icon()
        self.build()
        self.copy("writing").write_bytes(solid_png(512, 512, "#ffffff"))
        self.assertRed(f"fixture-pack-writing/{plugin_dirs.ICON}: generated file out of date")
        self.build()
        self.assertValid()

    def test_a_dropped_icon_leaves_no_copy(self):
        self.add_icon()
        self.build()
        self.edit_json("pack.json", lambda p: p.pop("icon"))
        self.assertRed(f"fixture-pack-garden-check/{plugin_dirs.ICON}: generated file not expected")
        self.build()
        for plugin in PLUGINS:
            self.assertFalse(self.copy(plugin).exists())

    def test_the_directory_limits(self):
        cases = (
            (solid_png(512, 400), "the icon must be square, 512 to 2048 px a side (it is 512x400)"),
            (solid_png(256, 256), "the icon must be square, 512 to 2048 px a side (it is 256x256)"),
            (header_png(4096, 4096), "the icon must be square, 512 to 2048 px a side (it is 4096x4096)"),
            (b"GIF89a" + bytes(40), "the icon must be a PNG"),
            (raster.png_palette.SIG + bytes(12), "the icon must be a PNG"),  # too short to hold its size
        )
        for data, needle in cases:
            with self.subTest(needle=needle):
                self.add_icon(data)
                self.assertRed(f"{ICON}: {needle}")
        self.add_icon(solid_png(512, 512)[:-12] + bytes(plugin_dirs.ICON_BYTES) + solid_png(512, 512)[-12:])
        self.assertRed(f"{ICON}: the icon must be under 2 MB")

    def test_a_missing_or_outside_icon_is_red(self):
        self.edit_json("pack.json", lambda p: p.update(icon="assets/none.png"))
        self.assertRed("pack.json: icon 'assets/none.png' does not exist")
        for bad in ("../icon.png", "/icon.png", "plugins/icon.png", "Plugins/icon.png", "plugins./icon.png",
                    "C:/icon.png", "assets\\icon.png"):
            with self.subTest(bad=bad):
                self.edit_json("pack.json", lambda p: p.update(icon=bad))
                self.assertRed("pack.json: icon must be a path inside the pack, outside plugins/")


if __name__ == "__main__":
    unittest.main()
