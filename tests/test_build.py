"""The catalog, marketplace, skill pages and shared copies are generated; stale output fails; adding a skill needs no
edit outside its own folder and evals file."""
import json, os, shutil, subprocess, unittest
from unittest import mock

from helpers import REPO, PackCase, tool

TIDY = "skills/note-tidy"


class Staleness(PackCase):
    def test_build_is_idempotent(self):
        code, out = self.build()
        self.assertEqual(code, 0, out)
        self.assertIn("0 file(s) changed", out)

    def test_stale_catalog_after_a_metadata_edit(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(purpose="Turns notes into a list of actions only."))
        self.assertRed("CATALOG.md: generated file out of date", "docs/skills/note-tidy.md: generated file out of date")
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.build()
        self.assertValid()

    def test_hand_edited_shared_copy(self):
        self.replace("skills/garden-check-soil/references/_shared/scale.md", "Fix this year", "Whenever")
        self.assertRed("skills/garden-check-soil/references/_shared/scale.md: generated file out of date")

    def test_shared_source_reaches_every_suite_skill(self):
        self.replace("shared/garden-check/scale.md", "Fix this year", "Fix within the year")
        self.build()
        for s in ("garden-check", "garden-check-soil"):
            self.assertIn("Fix within the year", self.read(f"skills/{s}/references/_shared/scale.md"))
        self.assertNotIn("_shared", " ".join(p.as_posix() for p in self.path(TIDY).rglob("*")))

    def test_page_of_a_removed_skill_is_not_expected(self):
        shutil.rmtree(self.path(TIDY))
        self.path("evals/note-tidy.json").unlink()
        self.assertRed("docs/skills/note-tidy.md: generated file not expected")
        self.build()
        self.assertFalse(self.path("docs/skills/note-tidy.md").exists())
        self.assertNotIn("writing", self.read(".claude-plugin/marketplace.json"))
        self.assertValid()

    def test_plugins_are_disjoint(self):
        plugins = json.loads(self.read(".claude-plugin/marketplace.json"))["plugins"]
        held = {p["name"]: sorted(d.name for d in self.path(p["source"]).joinpath("skills").iterdir()) for p in plugins}
        seen = [s for names in held.values() for s in names]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(held, {"garden-check": ["garden-check", "garden-check-soil"], "writing": ["note-tidy"]})


class AddingASkill(PackCase):
    """The SUBJECT: adding a valid skill is add a folder, run one command, open a PR."""

    def setUp(self):
        super().setUp()
        shutil.copytree(REPO / "templates", self.root / "templates")

    def new(self, *args):
        return tool("new_skill", *args, "--root", self.root)

    def test_new_skill_is_red_until_the_template_is_filled(self):
        code, out = self.new("plant-list", "--category", "garden", "--purpose", "Lists the plants in a described bed.")
        self.assertEqual(code, 0, out)
        self.assertRed("skills/plant-list/SKILL.md:3: still has a 'TODO(skill)'", "evals/plant-list.json: still has")

    def test_filled_skill_passes_with_no_other_edit(self):
        self.new("plant-list", "--category", "garden", "--purpose", "Lists the plants in a described bed.")
        self.write("skills/plant-list/SKILL.md", "\n".join([
            "---", "name: plant-list",
            'description: "Lists every plant in a described garden bed with its spacing. Use when someone describes '
            'a bed and asks what is growing in it."',
            "license: MIT", "---", "", "# Plant list", "", "## What it needs", "", "A description of the bed.", "",
            "## What it never does", "", "- Guesses a plant it cannot name.", ""]))
        bed = {"name": "bed", "kind": "text", "required": True, "description": "A description of the bed."}
        self.edit_json("skills/plant-list/skill.json", lambda m: (m.update(never=["Guesses a plant it cannot name."],
                                                                           inputs=[bed]),
                                                                   m["provenance"].update(evidence="Written for this test.")))
        self.write("evals/plant-list.json", json.dumps({
            "should_trigger": ["What is in this bed?", "List the plants here", "Name what grows in my border"],
            "should_not_trigger": ["Check my soil", "Tidy my notes", "Full garden report"]}))
        code, out = self.build()
        self.assertEqual(code, 0, out)
        self.assertValid()
        self.assertIn("plant-list", self.read("CATALOG.md"))

    def test_member_of_an_unknown_suite_is_refused(self):
        code, out = self.new("x-y", "--category", "garden", "--purpose", "Ten chars at least.", "--suite", "nope",
                             "--role", "member")
        self.assertEqual(code, 2)
        self.assertIn("add suite 'nope' to pack.json first", out)


class WorksAlone(PackCase):
    """'Works without its siblings': one member copied alone, as an installer does, still passes the contract."""

    def test_member_copied_alone_is_valid(self):
        target = self.root.parent / "home" / ".claude" / "skills" / "garden-check-soil"
        shutil.copytree(self.path("skills/garden-check-soil"), target)
        code, out = tool("validate", "--skill", target)
        self.assertEqual(code, 0, out)

    def test_tilde_works_when_the_shell_does_not_expand_it(self):
        home = self.root.parent / "home"
        shutil.copytree(self.path("skills/note-tidy"), home / ".claude" / "skills" / "note-tidy")
        with mock.patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home)):
            code, out = tool("validate", "--skill", "~/.claude/skills/note-tidy")
        self.assertEqual(code, 0, out)

    def test_member_that_reaches_a_sibling_fails_alone(self):
        self.replace("skills/garden-check-soil/SKILL.md", "(references/_shared/scale.md)", "(../garden-check/SKILL.md)")
        target = self.root.parent / "home" / ".claude" / "skills" / "garden-check-soil"
        shutil.copytree(self.path("skills/garden-check-soil"), target)
        code, out = tool("validate", "--skill", target)
        self.assertEqual(code, 1, out)
        self.assertIn("points outside the skill folder", out)


class VersionBump(PackCase):
    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "init.defaultBranch=main",
                        "-c", "core.autocrlf=false", "-C", str(self.root), *args], check=True, capture_output=True)

    def test_changed_skill_without_a_new_version(self):
        self.git("init")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.replace("skills/note-tidy/references/style.md", "One line", "Exactly one line")
        code, out = self.validate("--base", "main")
        self.assertEqual(code, 1, out)
        self.assertIn("the skill changed since main: its version must go above 1.1.0", out)
        self.edit_json("skills/note-tidy/skill.json", lambda m: (m.update(version="1.1.1"), m["changelog"].insert(
            0, {"version": "1.1.1", "date": "2026-12-15", "notes": "Clearer style guide."})))
        self.build()
        code, out = self.validate("--base", "main")
        self.assertEqual(code, 1, out)
        self.assertIn("plugin 'writing' changed since main: its version must go above 1.0.0", out)
        self.edit_json("pack.json", lambda p: p["categories"]["writing"].update(version="1.0.1"))
        self.build()
        code, out = self.validate("--base", "main")
        self.assertEqual(code, 0, out)
        manifest = json.loads(self.read("plugins/fixture-pack-writing/.claude-plugin/plugin.json"))
        self.assertEqual(manifest["version"], "1.0.1")

    def test_a_skill_moving_plugin_bumps_both(self):
        self.git("init")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.edit_json("skills/note-tidy/skill.json", lambda m: (m.update(category="garden", version="1.1.1"),
                                                                  m["changelog"].insert(0, {"version": "1.1.1",
                                                                  "date": "2026-12-17", "notes": "Moved."})))
        self.build()
        code, out = self.validate("--base", "main")
        self.assertEqual(code, 1, out)
        self.assertIn("plugin 'writing' changed since main", out)  # it lost a skill
        self.assertIn("plugin 'garden' changed since main", out)  # it gained one


class PluginFolders(PackCase):
    """Each plugin is a folder a plugin directory can take alone: manifest, README, licence and its skills, copied."""

    BASE = "plugins/fixture-pack-garden-check"

    def test_each_folder_holds_its_skills_byte_for_byte(self):
        for plugin, skills in (("garden-check", ("garden-check", "garden-check-soil")), ("writing", ("note-tidy",))):
            base = self.path(f"plugins/fixture-pack-{plugin}")
            manifest = json.loads((base / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], f"fixture-pack-{plugin}")
            self.assertEqual(manifest["license"], "MIT")
            self.assertEqual({p.name for p in (base / "skills").iterdir()}, set(skills))
            for name in skills:
                src = self.path(f"skills/{name}")
                want = {p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*") if p.is_file()}
                got = {p.relative_to(base / "skills" / name).as_posix(): p.read_bytes()
                       for p in (base / "skills" / name).rglob("*") if p.is_file()}
                self.assertEqual(got, want)
            words = (base / "README.md").read_text(encoding="utf-8").split("```")[0::2]
            self.assertGreaterEqual(len(" ".join(words).split()), 40, "a plugin directory wants a README of 40+ words")

    def test_manifest_links_the_privacy_note_only_when_the_pack_has_one(self):
        rel = f"{self.BASE}/.claude-plugin/plugin.json"
        self.assertNotIn("privacyPolicyUrl", json.loads(self.read(rel)))
        self.path("PRIVACY.md").write_text("# Privacy\n", encoding="utf-8")
        self.build()
        self.assertEqual(json.loads(self.read(rel))["privacyPolicyUrl"],
                         "https://github.com/example/fixture-pack/blob/main/PRIVACY.md")

    def test_marketplace_points_at_the_folders_under_the_short_names(self):
        plugins = json.loads(self.read(".claude-plugin/marketplace.json"))["plugins"]
        self.assertEqual({p["name"]: p["source"] for p in plugins},
                         {"garden-check": f"./{self.BASE}", "writing": "./plugins/fixture-pack-writing"})

    def test_an_edited_skill_makes_its_copy_stale(self):
        self.write("skills/garden-check-soil/SKILL.md", self.read("skills/garden-check-soil/SKILL.md") + "\nOne more line.\n")
        self.assertRed(f"{self.BASE}/skills/garden-check-soil/SKILL.md: generated file out of date")
        self.build()
        self.assertValid()

    def test_a_hand_edit_in_a_copy_is_red(self):
        self.replace(f"{self.BASE}/skills/garden-check/SKILL.md", "garden", "yard")
        self.assertRed(f"{self.BASE}/skills/garden-check/SKILL.md: generated file out of date")

    def test_a_stray_file_in_a_folder_is_red_and_the_build_removes_it(self):
        self.write(f"{self.BASE}/skills/garden-check/extra.md", "# Not in skills/\n")
        self.assertRed(f"{self.BASE}/skills/garden-check/extra.md: generated file not expected")
        self.build()
        self.assertFalse(self.path(f"{self.BASE}/skills/garden-check/extra.md").exists())

    def test_a_removed_shared_file_leaves_no_copy_after_one_build(self):
        self.write("shared/garden-check/extra.md", "# Extra\n")
        self.build()
        self.assertTrue(self.path(f"{self.BASE}/skills/garden-check/references/_shared/extra.md").is_file())
        self.path("shared/garden-check/extra.md").unlink()
        self.build()
        code, out = self.build("--check")
        self.assertEqual(code, 0, out)

    def test_a_removed_skill_leaves_no_empty_folder(self):
        shutil.rmtree(self.path("skills/garden-check-soil"))
        self.path("evals/garden-check-soil.json").unlink()
        self.build()
        self.assertFalse(self.path(f"{self.BASE}/skills/garden-check-soil").exists())

    def test_the_pack_licence_is_copied_into_each_folder(self):
        self.write("LICENSE", "MIT License\n\nCopyright (c) 2026 Example Owner\n")
        self.build()
        for plugin in ("garden-check", "writing"):
            self.assertEqual(self.read(f"plugins/fixture-pack-{plugin}/LICENSE"), self.read("LICENSE"))
            self.assertIn("(see LICENSE)", self.read(f"plugins/fixture-pack-{plugin}/README.md"))

    def test_a_binary_copy_is_compared_exactly(self):
        png = b"\x89PNG\r\n\x1a\n" + bytes(range(256))
        self.path("skills/note-tidy/assets/pic.png").write_bytes(png)
        self.build()
        copy = self.path("plugins/fixture-pack-writing/skills/note-tidy/assets/pic.png")
        self.assertEqual(copy.read_bytes(), png)  # the CRLF inside a PNG signature survives
        code, out = self.build("--check")
        self.assertEqual(code, 0, out)
        copy.write_bytes(png.replace(b"\r\n", b"\n"))
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("pic.png: out of date", out)


if __name__ == "__main__":
    unittest.main()
