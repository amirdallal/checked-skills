"""The eval runner's two safety limits, driven by the stand-in CLI (fixtures/fake_claude.py), so no model is called:
the cost cap and deleting only the folders it made itself (the "review incident" in an outside review)."""
import contextlib, hashlib, io, json, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from helpers import TOOLS, PackCase, tool
from test_run_evals import FAKE, GOOD

sys.path.insert(0, str(TOOLS))
import run_evals  # noqa: E402
from skillpack import headless, model, spend, triggers, workspace  # noqa: E402

# Haiku's list price is $0.10 per million input tokens (spend.PRICES), so 20M input tokens are a $2 run.
TWO_DOLLARS = "cost:20000000"


class CostCap(PackCase):
    def setUp(self):
        super().setUp()
        for name, (yes, no) in GOOD.items():
            self.set_evals(name, yes, no)

    def set_evals(self, name, yes, no):
        self.write(f"evals/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")

    def run_evals(self, *args):
        return tool("run_evals", "--root", self.root, "--claude", FAKE, "--samples", "1", "--skill", "note-tidy", *args)

    def saved(self):
        path = self.path("evals/runs.jsonl")
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []

    def test_no_run_starts_that_could_pass_the_cap(self):
        self.set_evals("note-tidy", [f"{TWO_DOLLARS} load:note-tidy {i}" for i in range(3)], ["a 5", "a 6", "a 7"])
        code, out = self.run_evals("--jobs", "1")  # the fixture's PROTOCOL.md caps spend at $5
        self.assertEqual(code, 2, out)
        self.assertIn("stopped at the cost cap: $4.00 spent ($0.00 on failed runs) of $5.00; 4 run(s) not started", out)
        self.assertEqual(len(self.saved()), 2)  # $2, then $4; a third $2 run could reach $6
        code, out = self.run_evals("--jobs", "1")  # saved runs of this measurement count: nothing more starts
        self.assertEqual(code, 2, out)
        self.assertIn("$4.00 spent ($0.00 on failed runs) of $5.00; 4 run(s) not started", out)
        self.assertEqual(len(self.saved()), 2)
        self.assertIn("$4.00 of the $5.00 cost cap already spent", self.run_evals("--dry-run")[1])

    def test_a_first_run_over_the_cap_stops_the_rest(self):
        # The review's evidence: one run worth $21 against the $20 cap, one worker, three runs owed; all three ran.
        self.set_evals("note-tidy", [f"cost:210000000 load:note-tidy {i}" for i in range(3)], ["a 5", "a 6", "a 7"])
        code, out = self.run_evals("--jobs", "1", "--cost-cap", "20")
        self.assertEqual(code, 2, out)
        self.assertIn("$21.00 spent ($0.00 on failed runs) of $20.00; 5 run(s) not started", out)
        self.assertEqual(len(self.saved()), 1)

    def test_failed_runs_are_paid_for(self):
        self.set_evals("note-tidy", [f"look: fail: {TWO_DOLLARS} {i}" for i in range(3)], ["a 5", "a 6", "a 7"])
        code, out = self.run_evals("--jobs", "1")
        self.assertEqual(code, 2, out)
        self.assertIn("stopped at the cost cap: $4.00 spent ($4.00 on failed runs) of $5.00; 4 run(s) not started", out)
        self.assertEqual(self.saved(), [])  # never saved as verdicts, but counted
        ledger = self.path("evals/failed-runs.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([round(json.loads(l)["dollars"], 2) for l in ledger], [2.0, 2.0])
        code, out = self.run_evals("--jobs", "1")  # the next invocation still counts what the failed runs cost
        self.assertIn("$4.00 spent ($4.00 on failed runs) of $5.00; 6 run(s) not started", out)

    def test_a_failed_run_without_tokens_is_charged_the_reserve(self):
        b = spend.Budget(5, spend.price("haiku"))
        b.add({"input_tokens": 20_000_000})
        self.assertEqual(b.add({}, failed=True), 2.0)  # a timeout reports nothing, but it ran
        self.assertEqual((b.spent, b.failed), (4.0, 2.0))

    def test_until_a_run_has_a_cost_runs_start_one_at_a_time(self):
        self.assertFalse(spend.Budget(0, spend.price("haiku")).can_start(0))  # --cost-cap 0 starts nothing
        b = spend.Budget(5, spend.price("haiku"))
        self.assertTrue(b.can_start(0))
        self.assertFalse(b.can_start(1))

    def test_no_cap_or_no_price_starts_nothing(self):
        self.replace("evals/PROTOCOL.md", "Stop if the estimated total spend passes $5.", "")
        code, out = self.run_evals()
        self.assertNotEqual(code, 0)
        self.assertIn("no cost cap", out)
        code, out = self.run_evals("--cost-cap", "5", "--model", "no-such-model")
        self.assertIn("no cost cap", out)
        self.assertEqual(self.saved(), [])

    def test_the_cap_is_parsed_from_the_protocol(self):
        self.assertEqual(spend.protocol_cap(self.root), 5.0)
        self.assertEqual(spend.protocol_cap(Path(__file__).resolve().parents[1]), 25.0)  # this pack's PROTOCOL-v2.md


class OwnFoldersOnly(PackCase):
    def setUp(self):
        super().setUp()
        self._outer = tempfile.TemporaryDirectory()
        self.outer = Path(self._outer.name)  # stands in for the user's own temp folder
        (self.outer / "someone-elses-file.txt").write_text("keep me\n", encoding="utf-8")

    def tearDown(self):
        self._outer.cleanup()
        super().tearDown()

    def test_the_review_incident_a_folder_one_level_too_high_is_left_alone(self):
        # The reviewer handed the runner a sandbox whose parent was the machine's temp folder, and the runner removed it.
        pack = model.load(self.root)
        proj = self.outer / "proj"

        def wrong_sandbox(_pack):
            workspace.build(self.root, proj, pack.skills)
            headless.prepare(proj)
            return proj
        a = SimpleNamespace(jobs=1, model="haiku", timeout=60)
        owed = [(triggers.run_key("load:note-tidy 1", "haiku", "9.9.9", "c", 0), "load:note-tidy 1", 0)]
        budget = spend.Budget(5, spend.price("haiku"))
        err = io.StringIO()
        with mock.patch.object(run_evals, "sandbox", wrong_sandbox), contextlib.redirect_stderr(err):
            run_evals.run_all(self.root, pack, owed, [sys.executable, str(FAKE)], a, "9.9.9", "c", [], "w", budget)
        self.assertTrue((self.outer / "someone-elses-file.txt").is_file())
        self.assertIn("the runner did not make it, so it is not deleted", err.getvalue())

    def test_only_a_marked_sandbox_is_removed(self):
        self.assertFalse(workspace.remove_sandbox(self.outer))  # no mark, wrong name
        named = self.outer / "checked-skills-evals-0123abcd"
        named.mkdir()
        (named / "x.txt").write_text("x", encoding="utf-8")
        self.assertFalse(workspace.remove_sandbox(named))  # right name, no mark
        with self.assertRaises(ValueError):
            workspace.claim_sandbox(named)  # exists, and the runner did not make it
        with self.assertRaises(ValueError):
            workspace.claim_sandbox(self.outer)  # not a sandbox name
        self.assertTrue((named / "x.txt").is_file())
        mine = workspace.claim_sandbox(self.outer / "checked-skills-evals-89abcdef")
        self.assertTrue(workspace.remove_sandbox(mine))
        self.assertFalse(mine.exists())

    def test_build_never_replaces_a_folder_it_did_not_make(self):
        pack = model.load(self.root)
        with self.assertRaises(ValueError):
            workspace.build(self.root, self.outer, pack.skills)
        self.assertTrue((self.outer / "someone-elses-file.txt").is_file())

    def box(self):
        tag = hashlib.sha256(str(self.root.resolve()).encode("utf-8")).hexdigest()[:8]
        return Path(tempfile.gettempdir()) / f"checked-skills-evals-{tag}"

    def test_a_normal_run_removes_its_own_sandbox(self):
        code, out = tool("run_evals", "--root", self.root, "--claude", FAKE, "--samples", "1", "--skill", "note-tidy")
        self.assertIn("6 run(s) owed", out)
        self.assertNotIn("not deleted", out)
        self.assertFalse(self.box().exists(), out)

    def test_a_foreign_folder_at_the_sandbox_path_stops_the_run_with_a_message(self):
        box = self.box()
        box.mkdir()
        try:
            code, out = tool("run_evals", "--root", self.root, "--claude", FAKE, "--samples", "1", "--skill", "note-tidy")
            self.assertEqual(code, 1, out)
            self.assertIn("exists but the eval runner did not make it", out)
            self.assertNotIn("Traceback", out)
            self.assertTrue(box.is_dir())
        finally:
            box.rmdir()

    def test_the_built_copy_leaves_interpreter_caches_behind(self):
        self.write("skills/note-tidy/scripts/__pycache__/x.cpython-314.pyc", "")
        pack = model.load(self.root)
        dest = workspace.build(self.root, self.outer / "built", pack.skills)
        skill = dest / ".claude" / "skills" / "note-tidy"
        self.assertTrue(skill.is_dir())
        self.assertFalse((skill / "scripts" / "__pycache__").exists())
