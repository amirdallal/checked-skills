"""The catalog, marketplace, skill pages and shared copies are generated; stale output fails; adding a skill needs no
edit outside its own folder and evals file."""
import json, shutil, subprocess, unittest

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
        seen = [s for p in plugins for s in p["skills"]]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual({p["name"]: p["skills"] for p in plugins}, {
            "garden-check": ["./skills/garden-check", "./skills/garden-check-soil"],
            "writing": ["./skills/note-tidy"]})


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
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
