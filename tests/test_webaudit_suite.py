"""Suite-level promises of the webaudit skills that the generic contract cannot see.

- One filled-in profile works for every member: the master's template holds every field of the shared schema, and
  each member's template uses only field names from it.
- Every member works installed alone: `validate.py --skill` passes on a lone copy of it.
- The master names every member it runs, and every member links the shared rules it must follow.
"""
import re, shutil, tempfile, unittest
from pathlib import Path

from helpers import REPO, tool

SUITE = "webaudit"
SKILLS = REPO / "skills"
SCHEMA = REPO / "shared" / SUITE / "profile-fields.md"
FIELD = re.compile(r"^- ([a-z_]+):", re.M)
SHARED_LINKS = ("references/_shared/rules.md", "references/_shared/report-format.md", "references/_shared/severity.md")


def members():
    return sorted(p.name for p in SKILLS.glob(f"{SUITE}-*") if (p / "SKILL.md").is_file())


def fields(path):
    return FIELD.findall(path.read_text(encoding="utf-8"))


@unittest.skipUnless((SKILLS / SUITE / "SKILL.md").is_file(), "the webaudit suite is not in this checkout")
class WebauditSuite(unittest.TestCase):
    def test_has_nine_members(self):
        self.assertEqual(len(members()), 9, members())

    def test_master_profile_has_every_schema_field_in_order(self):
        self.assertEqual(fields(SKILLS / SUITE / "assets" / "profile.md"), fields(SCHEMA))

    def test_member_profiles_use_only_schema_fields_in_schema_order(self):
        schema = fields(SCHEMA)
        for m in members():
            got = fields(SKILLS / m / "assets" / "profile.md")
            with self.subTest(member=m):
                self.assertTrue(got, "empty profile template")
                self.assertTrue(set(got) <= set(schema), set(got) - set(schema))
                self.assertEqual(got, [f for f in schema if f in got], "fields out of schema order")
                self.assertEqual(len(got), len(set(got)), "a field appears twice")

    def test_master_names_every_member(self):
        text = (SKILLS / SUITE / "SKILL.md").read_text(encoding="utf-8")
        for m in members():
            with self.subTest(member=m):
                self.assertIn(f"`{m}`", text)

    def test_every_skill_links_the_shared_rules(self):
        for name in [SUITE, *members()]:
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            for link in SHARED_LINKS:
                with self.subTest(skill=name, link=link):
                    self.assertIn(f"]({link})", text)

    def test_each_member_validates_installed_alone(self):
        for m in members():
            with self.subTest(member=m), tempfile.TemporaryDirectory() as tmp:
                lone = Path(tmp) / m
                shutil.copytree(SKILLS / m, lone)
                code, out = tool("validate", "--skill", lone)
                self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
