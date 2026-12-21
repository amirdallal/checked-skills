"""tools/builtin_eval.py: cases for `claude plugin eval`, and the two rates read from its result. No model is called."""
import json, re
from pathlib import Path

from helpers import REPO, PackCase, tool

TRICKY = ['---\nname: "x"\n---\nkey: value # not YAML',
          "Say 'yes': \"no\"\\n, then {{input.x}} é", "  two\n\nlines  \n"]


class BuiltinEval(PackCase):
    def setUp(self):
        super().setUp()
        self.build()
        self.out = self.root.parent / "out"

    def cases(self, *args, out=None):
        return tool("builtin_eval", "write", "--root", self.root, "--out", out or self.out, *args)

    def evals(self, plugin="fixture-pack-garden-check"):
        return self.out / plugin / "evals"

    def pattern(self, case, side):
        text = (self.evals() / case / "graders" / f"{side}.md").read_text(encoding="utf-8")
        return re.compile(re.search(r"^input_match: '(.*)'$", text, re.M).group(1)), text

    def refused(self, got, *needles):
        code, out = got
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)
        for n in needles:
            self.assertIn(n, out)


class Write(BuiltinEval):
    def test_one_case_per_prompt_with_the_prompt_unchanged(self):
        self.edit_json("evals/garden-check.json", lambda d: d.update(should_trigger=TRICKY))
        code, out = self.cases("--skill", "garden-check")
        self.assertEqual(code, 0, out)
        names = [f"garden-check--authored--{s}-0{i}" for s in ("load", "quiet") for i in (1, 2, 3)]
        self.assertEqual(sorted(p.name for p in self.evals().iterdir()), names)
        for i, prompt in enumerate(TRICKY, 1):
            raw = (self.evals() / f"garden-check--authored--load-0{i}" / "prompt.md").read_bytes()
            head, body = raw.split(b"\n---\n", 1)  # the first closing line ends the frontmatter
            self.assertTrue(head.startswith(b"---\nmax_turns: "))
            self.assertEqual(body, prompt.encode("utf-8"))
        manifest = json.loads((self.out / "cases.json").read_text(encoding="utf-8"))
        self.assertEqual([c["name"] for c in manifest["cases"]], names)

    def test_a_skill_name_that_starts_another_is_told_apart(self):
        self.cases("--plugin", "garden-check")
        short, load = self.pattern("garden-check--authored--load-01", "load")
        long, quiet = self.pattern("garden-check-soil--authored--quiet-01", "quiet")
        call = '{"skill":"%s","args":"x"}'
        for prefix in ("", "fixture-pack-garden-check:"):
            self.assertTrue(short.search(call % f"{prefix}garden-check"))
            self.assertFalse(short.search(call % f"{prefix}garden-check-soil"))
            self.assertTrue(long.search(call % f"{prefix}garden-check-soil"))
            self.assertFalse(long.search(call % f"{prefix}garden-check"))
            self.assertFalse(short.search(call % f"{prefix}my-garden-check"))  # nor a name that ends in it
        self.assertIn("\nmin: 1\n", load)
        self.assertIn("\nmin: 0\nmax: 0\n", quiet)

    def test_the_output_is_deterministic_and_the_pack_is_untouched(self):
        def tree(base):
            return {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob("*") if p.is_file()}
        before, again = tree(self.root), self.root.parent / "again"
        self.assertEqual(self.cases("--plugin", "garden-check")[0], 0)
        self.assertEqual(self.cases("--plugin", "garden-check", out=again)[0], 0)
        self.assertEqual(tree(self.out), tree(again))
        self.assertEqual(tree(self.root), before)

    def test_it_refuses_a_destination_in_the_pack_or_in_use(self):
        for bad in (self.root / "plugins" / "x", self.root, self.root.parent, self.root / "a" / ".." / "b"):
            self.refused(self.cases("--skill", "note-tidy", out=bad), "outside the pack")
        # --root names another pack, and the checkout the tool runs from is still refused.
        self.refused(self.cases("--skill", "note-tidy", out=REPO / "x"), "outside the pack")
        self.assertFalse((self.root / "plugins" / "x").exists())
        self.out.mkdir()
        (self.out / "mine.txt").write_text("keep", encoding="utf-8")
        self.refused(self.cases("--skill", "note-tidy"), "new or empty")

    def test_it_refuses_what_it_cannot_convert(self):
        self.refused(self.cases("--skill", "no-such"), "is in 0 plugin(s)")
        self.refused(self.cases("--skill", "*"), "is in 0 plugin(s)")
        self.refused(self.cases("--plugin", "no-such"), "no plugin 'no-such'")
        self.refused(self.cases("--skill", "note-tidy", "--set", "heldout"), "no readable 'heldout' prompts")
        self.refused(self.cases("--skill", "note-tidy", "--limit", "0"), "--limit")
        self.write("skills/note-tidy/SKILL.md", self.read("skills/note-tidy/SKILL.md") + "\nMore.\n")
        self.refused(self.cases("--skill", "note-tidy"), "out of date")
        self.assertFalse(self.out.exists())


class Rates(BuiltinEval):
    """The result has the shape Claude Code 2.1.328 wrote for these cases, cut to the fields the reader uses."""

    def setUp(self):
        super().setUp()
        # Unequal sides, so a rate divided by the wrong side shows.
        self.edit_json("evals/garden-check.json", lambda d: d["should_trigger"].append("One more look"))
        self.assertEqual(self.cases("--plugin", "garden-check")[0], 0)
        cases = json.loads((self.out / "cases.json").read_text(encoding="utf-8"))["cases"]
        self.result = {"schemaVersion": 1, "claudeVersion": "2.1.328", "costUsd": 0.12, "partial": False,
                       "suite": {"modelOverride": "haiku"},
                       "cases": [{"name": c["name"], "arms": {"with": [self.one(c["side"], True) for _ in "ab"]}}
                                 for c in cases]}

    @staticmethod
    def one(side, passed):
        return {"score": int(passed), "passed": passed, "error": None,
                "graders": [{"name": side, "passed": passed, "scored": True}]}

    def runs(self, name):
        return next(c for c in self.result["cases"] if c["name"] == name)["arms"]["with"]

    def rates(self):
        path = Path(self.out) / "aggregate-result.json"
        path.write_text(json.dumps(self.result), encoding="utf-8")
        return tool("builtin_eval", "rates", self.out, path)

    def test_the_two_rates(self):
        self.runs("garden-check--authored--load-02")[0] = self.one("load", False)  # missed once
        self.runs("garden-check-soil--authored--quiet-01")[1] = self.one("quiet", False)  # loaded once
        code, out = self.rates()
        self.assertEqual(code, 0, out)
        self.assertIn("authored prompts, 2 run(s) each, model haiku,", out)
        self.assertIn("garden-check: loaded when it should 7/8 (87.5%), loaded when it should not 0/6 (0.0%)", out)
        self.assertIn("garden-check-soil: loaded when it should 6/6 (100.0%), "
                      "loaded when it should not 1/6 (16.7%)", out)
        self.assertIn("all: loaded when it should 13/14 (92.9%), loaded when it should not 1/12 (8.3%)", out)

    def test_no_rate_from_an_incomplete_or_failed_run(self):
        name = "garden-check--authored--quiet-01"
        first = self.result["cases"][0]
        breaks = {
            "partial (cost_ceiling)": lambda: self.result.update(partial=True, partialReason="cost_ceiling"),
            f"{name} run 1 failed: timed out": lambda: self.runs(name)[0].update(error="timed out after 300s"),
            f"{name} run 1 was aborted": lambda: self.runs(name)[0].update(aborted={"reason": "x"}),
            "missing ['garden-check--authored--load-01']": lambda: self.result["cases"].pop(0),
            "14 in all": lambda: self.result["cases"].append(first),
            "unexpected ['garden-check--heldout--load-01']":
                lambda: first.update(name="garden-check--heldout--load-01"),
            "same number of runs": lambda: self.runs(name).pop(),
            f"{name} has no runs": lambda: self.runs(name).clear(),
            "--ablation none": lambda: first["arms"].update(without=[self.one("load", False)]),
            "exactly the one 'quiet' grader": lambda: self.runs(name)[0]["graders"][0].update(scored=False),
            "does not match its grader": lambda: self.runs(name)[0].update(score=0.5),
            "score 1 does not match": lambda: self.runs(name)[0]["graders"][0].update(passed="yes"),
            "not in the expected form": lambda: self.runs(name)[0].pop("graders"),
            "schemaVersion is 2": lambda: self.result.update(schemaVersion=2),
        }
        clean = json.dumps(self.result)
        for needle, spoil in breaks.items():
            with self.subTest(needle):
                self.result = json.loads(clean)
                first = self.result["cases"][0]
                spoil()
                got = self.rates()
                self.refused(got, needle)
                self.assertNotIn("loaded when", got[1])
