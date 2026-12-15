"""README.md's skill table is written by hand: every skill in skills/ must appear in it, linked to its page."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SKILLS = sorted(p.name for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").exists()) if (ROOT / "skills").is_dir() else []


class ReadmeListsEverySkill(unittest.TestCase):
    def test_every_skill_is_linked(self):
        if not SKILLS or not README.exists():
            self.skipTest("no skills or no README in this pack")
        text = README.read_text(encoding="utf-8")
        missing = [s for s in SKILLS if f"(docs/skills/{s}.md)" not in text]
        self.assertEqual(missing, [], "add these skills to the table under '## The skills' in README.md")

    def test_skill_count_in_readme_is_current(self):
        if not SKILLS or not README.exists():
            self.skipTest("no skills or no README in this pack")
        text = README.read_text(encoding="utf-8")
        self.assertIn(f"{len(SKILLS)} agent skills", text, "update the skill count in README.md")
        self.assertIn(f"validate: ok ({len(SKILLS)} skills)", text)
        spec = ROOT / "signature.json"
        if spec.exists():  # the picture's subline states the count too; re-render it with make_signature.py
            self.assertIn(f"{len(SKILLS)} agent skills", spec.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
