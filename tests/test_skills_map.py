"""The skills map (four SVGs and the README block) is generated from skill.json and evals/RESULTS.md: deterministic,
stale when either changes, and a skill below its bar is shown as below."""
import struct, sys, unittest, zlib

from helpers import TOOLS, PackCase

sys.path.insert(0, str(TOOLS))
from skillpack import model, triggers  # noqa: E402

SVGS = [f".github/skills-map-{f}.svg" for f in ("light", "dark", "narrow-light", "narrow-dark")]
README = "# fixture-pack\n\n## The skills\n\n<!-- skills-map:start -->\n<!-- skills-map:end -->\n\nAfter the map.\n"


def results(catalog, soil="FAIL", soil_hits=1):
    """A RESULTS.md in the shape eval_report.py writes, for the fixture's three skills."""
    rows = [("garden-check", 5, "pass"), ("garden-check-soil", soil_hits, soil), ("note-tidy", 4, "pass")]
    table = "\n".join(f"| `{n}` | {h}/5 ({h * 20}%) | 0/5 (0%) | {v} |" for n, h, v in rows)
    return (f"# Trigger eval results\n\nSkill descriptions hash `{catalog}`: these numbers hold for exactly these "
            "descriptions.\n\n## Held-out prompts v3, `test-model`\n\n"
            "| Skill | Loads when it should | Loads when it should not | Verdict |\n|---|---|---|---|\n"
            f"{table}\n\n## Held-out prompts v2 (spent), `test-model`\n\n| `note-tidy` | 0/5 (0%) | 0/5 (0%) | FAIL |\n")


class SkillsMap(PackCase):
    def svgs(self):
        return {rel: self.path(rel).read_bytes() for rel in SVGS}

    def add_results(self, **kw):
        catalog = triggers.catalog_hash(model.load(self.root).skills)
        self.write("evals/RESULTS.md", results(catalog, **kw))
        return catalog

    def test_map_is_generated_for_every_form(self):
        for rel in SVGS:
            self.path(rel).unlink()
        self.assertEqual(self.build("--check")[0], 1)
        self.build()
        for rel in SVGS:
            text = self.read(rel)
            self.assertTrue(text.startswith("<svg"), rel)
            for name in ("garden-check", "garden-check-soil", "note-tidy"):
                self.assertIn(f">{name}</text>", text, rel)
            self.assertIn("Rates soil drainage, texture and acidity", text)

    def test_build_is_deterministic(self):
        self.add_results()
        self.build()
        first = self.svgs()
        for rel in SVGS:
            self.path(rel).unlink()
        code, out = self.build()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.svgs(), first, "the same inputs must give byte-identical SVGs")
        self.assertNotRegex(self.read(SVGS[0]), r"20\d\d-\d\d-\d\d", "no dates in the map")

    def test_purpose_edit_makes_the_map_stale(self):
        self.edit_json("skills/note-tidy/skill.json", lambda m: m.update(purpose="Turns notes into a list of actions."))
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        for rel in SVGS:
            self.assertIn(f"{rel}: out of date", out)
        self.build()
        self.assertIn("Turns notes into a list of actions.", self.read(SVGS[0]))
        self.assertEqual(self.build("--check")[0], 0)

    def test_saved_result_edit_makes_the_map_stale(self):
        self.add_results()
        self.build()
        self.add_results(soil="pass", soil_hits=4)
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn(f"{SVGS[0]}: out of date", out)

    def test_below_bar_skill_is_shown_as_below(self):
        self.add_results()
        self.build()
        for rel in SVGS:
            text = self.read(rel)
            self.assertIn("BELOW ITS BAR 1/5", text, rel)
            self.assertEqual(text.count("BELOW ITS BAR"), 1, rel)
            self.assertIn("MET ITS BAR 5/5", text, rel)
        warn = "#955200"  # the light theme's amber: a below-bar card is outlined in it
        self.assertIn("1 BELOW THEIR BAR", self.read(SVGS[0]))  # the header tally, seen before any card
        self.assertIn(f'stroke="{warn}" stroke-width="2"', self.read(SVGS[0]))
        self.assertIn("garden-check-soil (below its bar 1/5)", self.read(SVGS[0]))

    def test_no_result_is_shown_rather_than_guessed(self):
        self.build()
        text = self.read(SVGS[0])
        self.assertNotIn("ITS BAR", text)
        self.assertEqual(text.count("NO V3 RESULT"), 3)
        self.assertIn("No held-out v3 trigger results saved yet.", text)

    def test_results_for_older_descriptions_are_not_shown(self):
        self.write("evals/RESULTS.md", results("0000000000000000"))
        self.build()
        text = self.read(SVGS[0])
        self.assertNotIn("ITS BAR", text)
        self.assertIn("Descriptions changed since the last trigger measurement", text)

    def test_a_side_without_prompts_still_reads(self):
        catalog = self.add_results()
        self.replace("evals/RESULTS.md", "| `garden-check-soil` | 1/5 (20%) | 0/5 (0%) | FAIL |",
                     "| `garden-check-soil` | 1/5 (20%) | - | FAIL |")
        self.build()
        self.assertIn("BELOW ITS BAR 1/5", self.read(SVGS[0]))
        self.write("evals/RESULTS.md", results(catalog).replace("| 0/5 (0%) | pass |", "| 0 of 5 | pass |", 1))
        self.build()
        text = self.read(SVGS[0])
        self.assertNotIn("ITS BAR", text, "a row the parser cannot read must not leave the others half shown")
        self.assertIn("could not be read", text)

    def test_broken_markers_are_stale(self):
        self.write("README.md", "# fixture-pack\n\n<!-- skills-map:end -->\n<!-- skills-map:start -->\n")
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("skills-map markers must appear once each", out)
        self.assertEqual(self.build()[0], 1)

    def test_png_records_the_svg_it_came_from(self):
        sys.path.insert(0, str(TOOLS))
        from skillpack import map_readme
        self.assertFalse(map_readme.png_current(self.root))
        png = self.path(".github/skills-map-light.png")
        ihdr = b"IHDR" + b"\0" * 13  # a stand-in for rsvg-convert's output: signature, IHDR, IEND
        fake = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + ihdr + struct.pack(">I", zlib.crc32(ihdr)) \
            + struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND"))
        png.write_bytes(map_readme.stamp(fake, map_readme.source_hash(self.root)))
        self.assertTrue(map_readme.png_current(self.root))
        self.edit_json("skills/note-tidy/skill.json", lambda m: m.update(purpose="Turns notes into a list of actions."))
        self.build()
        self.assertFalse(map_readme.png_current(self.root), "a changed map must leave the PNG marked stale")

    def test_pack_without_a_repository_links_the_png_relatively(self):
        self.edit_json("pack.json", lambda m: m.pop("repository"))
        self.write("README.md", README)
        self.build()
        self.assertIn('<img src=".github/skills-map-light.png"', self.read("README.md"))

    def test_readme_block_carries_the_same_facts(self):
        self.add_results()
        self.write("README.md", README)
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("README.md: out of date", out)
        self.build()
        text = self.read("README.md")
        self.assertTrue(text.endswith("<!-- skills-map:end -->\n\nAfter the map.\n"))
        self.assertIn('srcset=".github/skills-map-narrow-dark.svg"', text)
        self.assertIn("raw.githubusercontent.com/example/fixture-pack/main/.github/skills-map-light.png", text)
        self.assertIn("| [`garden-check-soil`](docs/skills/garden-check-soil.md) (in `garden-check`) | Rates soil "
                      "drainage, texture and acidity from a description. | below its bar 1/5 |", text)
        self.assertIn('alt="Map of the 3 skills in fixture-pack', text)
        self.assertEqual(self.build("--check")[0], 0)
        self.replace("README.md", "below its bar 1/5 |", "met its bar 1/5 |")
        self.assertEqual(self.build("--check")[0], 1, "a hand edit inside the block must be caught")


if __name__ == "__main__":
    unittest.main()
