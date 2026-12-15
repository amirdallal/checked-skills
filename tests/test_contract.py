"""A skill that breaks the contract cannot be merged: each check turns validate.py red on a copy of the fixture pack."""
import unittest

from helpers import PackCase

TIDY = "skills/note-tidy"
SOIL = "skills/garden-check-soil"


class FixturePasses(PackCase):
    def test_fixture_pack_is_valid(self):
        self.assertValid()


class FilesAndLinks(PackCase):
    def test_missing_referenced_file(self):
        self.path(f"{TIDY}/references/style.md").unlink()
        self.assertRed(f"{TIDY}/SKILL.md:18: references/style.md is referenced but does not exist")

    def test_missing_file_named_in_backticks(self):
        self.path(f"{TIDY}/scripts/count_words.py").unlink()
        self.assertRed("scripts/count_words.py is referenced but does not exist")

    def test_link_outside_the_skill_folder(self):
        self.replace(f"{SOIL}/SKILL.md", "(references/_shared/scale.md)", "(../../shared/garden-check/scale.md)")
        self.assertRed("points outside the skill folder")

    def test_file_never_referenced(self):
        self.write(f"{TIDY}/references/unused.md", "# Unused\n")
        self.assertRed(f"{TIDY}/references/unused.md: is never referenced from SKILL.md")

    def test_stray_top_level_file(self):
        self.write(f"{TIDY}/README.md", "# Notes\n")
        self.assertRed(f"{TIDY}/README.md: not part of a skill folder")

    def test_absolute_local_path(self):
        drive = "C" + ":"  # assembled, so the repo's own text holds no local path
        self.replace(f"{TIDY}/references/style.md", "Dates as", f"Save to {drive}\\Users\\someone\\notes. Dates as")
        self.assertRed("absolute local path")

    def test_script_with_a_third_party_import(self):
        self.write(f"{TIDY}/scripts/count_words.py", "import requests\n")
        self.assertRed("imports 'requests'")

    def test_template_marker_left_in(self):
        self.replace(f"{TIDY}/SKILL.md", "Two headed lists", "TODO(skill) Two headed lists")
        self.assertRed("still has a 'TODO(skill)'")

    def test_over_the_size_budget(self):
        self.replace(f"{TIDY}/SKILL.md", "## Output", "## Output\n" + "filler line\n" * 500)
        self.assertRed("the budget is 500 lines")


class Frontmatter(PackCase):
    def test_name_must_equal_folder(self):
        self.replace(f"{TIDY}/SKILL.md", "name: note-tidy", "name: notes-tidy")
        self.assertRed("must equal the folder name 'note-tidy'")

    def test_key_outside_the_spec(self):
        self.replace(f"{TIDY}/SKILL.md", "license: MIT", "license: MIT\nwhen_to_use: always")
        self.assertRed("frontmatter key 'when_to_use' is not in the Agent Skills spec")

    def test_reserved_word_in_name(self):
        self.replace(f"{TIDY}/SKILL.md", "name: note-tidy", "name: claude-notes")
        self.assertRed("reserved word")

    def test_description_without_use_when(self):
        self.replace(f"{TIDY}/SKILL.md", "Use when someone", "Handy if someone")
        self.assertRed("'Use when'")

    def test_description_in_the_first_person(self):
        self.replace(f"{TIDY}/SKILL.md", "Turns rough", "I turn rough")
        self.assertRed("third person (found 'I')")

    def test_description_too_short(self):
        self.replace(f"{TIDY}/SKILL.md", self.read(f"{TIDY}/SKILL.md").split("\n")[2],
                     'description: "Tidies notes. Use when asked."')
        self.assertRed("it must be 60-1024")

    def test_missing_never_section(self):
        self.replace(f"{TIDY}/SKILL.md", "## What it never does", "## Limits")
        self.assertRed("needs a '## What it never does' section")

    def test_internal_skill_outside_a_fixture_pack(self):
        self.edit_json("pack.json", lambda c: c.pop("internal_skills"))
        self.assertRed("metadata.internal hides the skill from installers")

    def test_unparseable_frontmatter(self):
        self.replace(f"{TIDY}/SKILL.md", "license: MIT", "license: MIT: or not")
        self.assertRed(f"{TIDY}/SKILL.md:4: quote this value")


class Metadata(PackCase):
    def test_unknown_key(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(stars=5))
        self.assertRed("unknown key 'stars'")

    def test_never_must_not_be_empty(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(never=[]))
        self.assertRed("never must list at least one thing")

    def test_unknown_category(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(category="cooking"))
        self.assertRed("category 'cooking' is not one of")

    def test_provenance_must_be_proven(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(provenance={"status": "UNKNOWN"}))
        self.assertRed("provenance.status must be WROTE or ADAPTED")

    def test_adapted_needs_source_and_licence(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(provenance={"status": "ADAPTED"}))
        self.assertRed("needs provenance.source")

    def test_changelog_must_lead_with_the_version(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(version="1.2.0"))
        self.assertRed("the newest changelog entry must be version 1.2.0")

    def test_profile_input_needs_a_template(self):
        self.path(f"{TIDY}/assets/profile.example.md").unlink()
        self.assertRed("a profile input needs a template file under assets/")

    def test_missing_skill_json(self):
        self.path(f"{TIDY}/skill.json").unlink()
        self.assertRed(f"{TIDY}/skill.json: file is missing")


class Suites(PackCase):
    def test_member_without_a_master(self):
        for f in ("SKILL.md", "skill.json"):
            self.path(f"skills/garden-check/{f}").unlink()
        self.path("skills/garden-check/references/_shared/scale.md").unlink()
        self.path("evals/garden-check.json").unlink()
        self.assertRed("suite 'garden-check' has members but no master")

    def test_member_named_outside_its_suite(self):
        self.edit_json(f"{TIDY}/skill.json", lambda m: m.update(suite="garden-check", role="member"))
        self.assertRed("must be named 'garden-check-<member>'")

    def test_descriptions_that_overlap(self):
        master = self.read("skills/garden-check/SKILL.md").split("\n")[2]
        self.replace(f"{SOIL}/SKILL.md", self.read(f"{SOIL}/SKILL.md").split("\n")[2], master)
        self.assertRed("description overlaps 'garden-check'")

    def test_shared_folder_without_a_suite(self):
        self.write("shared/orphan/scale.md", "# Scale\n")
        self.assertRed("shared/orphan: shared files belong to a suite")


class Evals(PackCase):
    def test_missing_evals(self):
        self.path("evals/note-tidy.json").unlink()
        self.assertRed("evals/note-tidy.json: file is missing")

    def test_too_few_prompts(self):
        self.edit_json("evals/note-tidy.json", lambda e: e.update(should_not_trigger=["one"]))
        self.assertRed("should_not_trigger needs at least 3 different prompts")

    def test_repeated_prompts_count_once(self):
        self.edit_json("evals/note-tidy.json", lambda e: e.update(should_trigger=["Tidy these", "tidy these", "Tidy these "]))
        self.assertRed("should_trigger needs at least 3 different prompts")

    def test_empty_evals_file(self):
        self.write("evals/note-tidy.json", "{}\n")
        self.assertRed("should_trigger needs at least 3 different prompts")

    def test_evals_for_no_skill(self):
        self.write("evals/ghost.json", '{"should_trigger": [], "should_not_trigger": []}\n')
        self.assertRed("evals/ghost.json: no skill has this name")


if __name__ == "__main__":
    unittest.main()
