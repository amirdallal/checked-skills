"""evals/description-edits.json: the published results stay visible for exactly the recorded edit, with a note that
nothing was measured again. Any other difference hides them, a wrong record fails, and scoring never uses it."""
import json, sys, unittest

from helpers import REPO, TOOLS, PackCase
from test_run_evals import FAKE, GOOD, UNIQUE
from test_skills_map import README, SVGS, results

sys.path.insert(0, str(TOOLS))
from helpers import tool  # noqa: E402
from skillpack import map_data, model, recorded_edits, triggers  # noqa: E402

EDITS = "evals/description-edits.json"
SKILL = "skills/garden-check/SKILL.md"
WAS, NOW = "Runs every installed garden check", "Runs every garden check"
NOTE = ('The rates were measured when the garden-check description said "every installed garden check" (it now says '
        '"every garden check"). They were not measured again after that edit.')
HIDDEN = "Descriptions changed since the last trigger measurement"
STALE = f"{EDITS}: "
BLOCK = "\n<!-- results-note:start -->\n<!-- results-note:end -->\n"


class RecordedEdit(PackCase):
    def setUp(self):
        super().setUp()
        self.write("README.md", README + BLOCK)
        self.write("evals/README.md", "# Evals\n" + BLOCK)
        self.write("evals/RESULTS.md", results(triggers.catalog_hash(model.load(self.root).skills)))
        measured = self.description()
        self.replace(SKILL, WAS, NOW)
        self.edit = {"skill": "garden-check", "measured": measured, "current": self.description(),
                     "date": "2026-01-02", "why": "A reason."}
        self.record(self.edit)

    def description(self, name="garden-check"):
        return model.load(self.root).by_name()[name].fields["description"]

    def record(self, *edits):
        self.write(EDITS, json.dumps({"edits": list(edits)}, indent=2) + "\n")

    def shown(self):
        """Build, then every place that shows results: (file, its text)."""
        code, out = self.build()
        self.assertEqual(code, 0, out)
        return {rel: self.read(rel) for rel in (*SVGS, "README.md", "site/index.html", "site/skills.json")}

    def assertHidden(self):
        for rel, text in self.shown().items():
            self.assertNotRegex(text, r"(?i)(met|below) its bar \d", rel)
            self.assertIn(HIDDEN, text, rel)
            self.assertNotIn("They were not measured again", text, rel)
        for rel in ("README.md", "evals/README.md"):  # hand-typed or linked rates stay there: called outdated
            self.assertIn(f"do not edit by hand. -->\n{map_data.OUTDATED}\n", self.read(rel), rel)

    def test_the_recorded_edit_shows_the_results_and_the_note(self):
        for rel, text in self.shown().items():
            self.assertRegex(text, r"(?i)met its bar 5/5", rel)
            self.assertNotIn(HIDDEN, text, rel)
        self.assertEqual(map_data.reader_note(model.load(self.root)), NOTE)
        self.assertEqual(self.read("README.md").count(f"\n{NOTE}\n"), 2, "under the map's table and in the note block")
        self.assertIn(f"\n{NOTE}\n", self.read("evals/README.md"))
        self.assertIn(NOTE, json.loads(self.read("site/skills.json"))["legend"])
        self.assertIn("They were not measured again after that edit.", self.read("site/index.html"))
        self.assertIn("They were not measured again after that edit.", self.read(SVGS[0]))
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertNotIn("warning", out)

    def test_without_the_record_the_edit_hides_the_results_and_validate_warns(self):
        self.path(EDITS).unlink()
        self.assertHidden()
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn("warning: evals/RESULTS.md: hidden", out)

    def test_one_more_character_in_the_same_skill_hides_them(self):
        self.replace(SKILL, NOW, NOW + ",")
        self.assertHidden()
        self.assertRed(STALE, "the description of 'garden-check' is not the recorded current text")

    def test_a_change_to_another_skill_hides_them(self):
        self.replace("skills/note-tidy/SKILL.md", "Turns rough", "Turns  rough")
        self.assertHidden()
        self.assertRed(STALE, "with the measured text put back, the descriptions are not the ones")

    def test_a_wrong_measured_text_hides_them(self):
        self.record({**self.edit, "measured": self.edit["measured"] + " "})
        self.assertHidden()
        self.assertRed(STALE, "with the measured text put back")

    def test_a_current_text_that_is_not_the_skills_hides_them(self):
        self.record({**self.edit, "current": self.edit["current"] + " Also this."})
        self.assertHidden()
        self.assertRed("is not the recorded current text")

    def test_a_record_left_after_a_new_measurement_fails(self):
        self.write("evals/RESULTS.md", results(triggers.catalog_hash(model.load(self.root).skills)))
        self.assertNotIn("They were not measured again", self.shown()["README.md"])  # measured: no note to give
        self.assertRegex(self.read("evals/README.md"), r"do not edit by hand\. -->\n<!-- results-note:end -->\n")
        self.assertRed(STALE, "this record is stale")

    def test_undoing_the_edit_makes_the_record_stale(self):
        self.replace(SKILL, NOW, WAS)
        self.assertNotIn("They were not measured again", self.shown()["README.md"])
        self.assertRed(STALE, "this record is stale")

    def test_two_edits_need_two_records(self):
        was = self.description("note-tidy")
        self.replace("skills/note-tidy/SKILL.md", "Turns rough meeting", "Turns meeting")
        self.assertHidden()
        second = {**self.edit, "skill": "note-tidy", "measured": was, "current": self.description("note-tidy")}
        self.record(self.edit, second)
        self.assertIn('said "Turns rough meeting notes" (it now says "Turns meeting notes")',
                      map_data.reader_note(model.load(self.root)))
        self.shown()
        self.assertValid()

    def test_a_malformed_record_fails_and_hides_them(self):
        good = self.edit
        keys, shape = "needs exactly these keys", 'must be {"edits": [...]}'
        bad = [([{k: v for k, v in good.items() if k != "why"}], keys), ([{**good, "x": "y"}], keys),
               ([{**good, "why": " "}], keys), (["garden-check"], keys), ([{**good, "date": "yesterday"}], "date must"),
               ([], shape), ([good, good], "is recorded twice"), ([good, {**good, "skill": "nobody"}], "no skill is named"),
               ([good, {**good, "skill": "note-tidy", "measured": "a b", "current": "a  b"}], "have the same words")]
        files = [({"edits": edits}, why) for edits, why in bad] + [([good], shape), ({"edits": [good], "x": 1}, shape)]
        for data, why in files:
            with self.subTest(why, data=data):
                self.write(EDITS, json.dumps(data))
                pack, out = model.load(self.root), []
                self.assertIsNone(map_data.measurement(pack)[0])
                recorded_edits.check(pack, out)
                self.assertEqual({rel for rel, _ in out}, {EDITS})
                self.assertIn(why, " ".join(msg for _, msg in out))
        self.write(EDITS, "{")
        self.assertIsNone(map_data.measurement(model.load(self.root))[0])
        self.assertRed(STALE, "not valid JSON")

    def test_broken_note_markers_are_reported(self):
        self.shown()
        self.replace("evals/README.md", "<!-- results-note:end -->", "")
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("evals/README.md: the results-note markers must appear once each", out)


class Scoring(PackCase):
    """The exception is for display only: the runner treats every saved run as stale for the new description."""

    def run_evals(self, *args):
        return tool("run_evals", "--root", self.root, "--claude", FAKE, "--samples", "1", "--jobs", "2", *args)

    def test_a_recorded_edit_never_reuses_an_old_run(self):
        for name, (yes, no) in GOOD.items():
            self.write(f"evals/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")
        self.assertEqual(self.run_evals()[0], 0)
        before = self.read("evals/RESULTS.md")
        pack = model.load(self.root)
        was = pack.by_name()["garden-check"].fields["description"]
        self.replace(SKILL, WAS, NOW)
        self.write(EDITS, json.dumps({"edits": [{"skill": "garden-check", "measured": was, "date": "2026-01-02",
                                                 "current": was.replace(WAS, NOW), "why": "A reason."}]}))
        self.assertTrue(recorded_edits.covering(model.load(self.root)), "the record must hold, or this proves nothing")
        code, out = self.run_evals("--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn(f"{UNIQUE} run(s) owed", out)
        self.assertIn("RESULTS.md does not match the current descriptions", out)
        self.assertIn("still shown, with a note", out)
        self.assertIn("display only", out)
        code, out = self.run_evals("--report")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.read("evals/RESULTS.md"), before)


@unittest.skipUnless((REPO / EDITS).is_file(), "no recorded edit: the pack was measured with its own descriptions")
class ThisPack(unittest.TestCase):
    """The one approved edit, word for word: recording any other one here needs a change to this test, in review."""

    def test_the_published_results_are_shown_for_the_approved_edit_only(self):
        pack = model.load(REPO)
        res, note = map_data.measurement(pack)
        self.assertIsNotNone(res, note)
        self.assertEqual(set(res["rows"]), {s.name for s in pack.skills})
        edits, _ = recorded_edits.read(REPO)
        self.assertEqual([e["skill"] for e in edits], ["webaudit"])
        self.assertEqual(edits[0]["measured"].replace("the installed webaudit", "the webaudit"), edits[0]["current"])
        self.assertEqual(res["edited"], 'The rates were measured when the webaudit description said "the installed '
                         'webaudit audits" (it now says "the webaudit audits"). They were not measured again after '
                         "that edit.")


if __name__ == "__main__":
    unittest.main()
