"""The trigger evals' setup: the workspace the runs start in, the protocol that pins it, and held-out set v2.

Driven by the same stand-in CLI as test_run_evals.py, so no model is called.
"""
import json, subprocess, sys

from helpers import TOOLS, PackCase, tool
from test_run_evals import FAKE, GOOD, UNIQUE

sys.path.insert(0, str(TOOLS))
from skillpack import model, workspace  # noqa: E402


class EvalWorkspace(PackCase):
    def setUp(self):
        super().setUp()
        for name, (yes, no) in GOOD.items():
            self.write(f"evals/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")

    def run_evals(self, *args):
        return tool("run_evals", "--root", self.root, "--claude", FAKE, "--samples", "1", "--jobs", "2", *args)

    def test_heldout_v2_is_the_headline_and_may_not_reuse_older_prompts(self):
        for folder, tag, n in (("heldout", "a", 3), ("heldout-v2", "b", 5)):  # the v2 protocol fixes five a side
            for name in GOOD:
                self.write(f"evals/{folder}/{name}.json", json.dumps({
                    "should_trigger": [f"load:{name} {tag}{i}" for i in range(1, n + 1)],
                    "should_not_trigger": [f"answer {name}{tag}{i}" for i in range(n + 1, 2 * n + 1)]}) + "\n")
        self.assertValid()
        code, out = self.run_evals("--set", "heldout")  # v1 complete, v2 not run: no report may lead with v1
        self.assertIn("heldout-v2 prompts are not measured", out)
        self.assertNotIn("wrote evals/RESULTS.md", out)  # refused, so it must not claim to have written it
        self.assertFalse(self.path("evals/RESULTS.md").exists())
        self.assertEqual(self.run_evals()[0], 0)  # all three sets
        results = self.read("evals/RESULTS.md")
        v2, v1 = results.index("| Held-out prompts v2 (spent) |"), results.index("| Held-out prompts v1 (spent) |")
        self.assertLess(v2, v1)  # the newest held-out set comes first
        self.assertLess(v1, results.index("| Authored prompts |"))
        # A v2 prompt copied from v1, or from the authored set, is not held out.
        self.write("evals/heldout-v2/note-tidy.json", json.dumps({
            "should_trigger": ["load:note-tidy a1", "load:note-tidy 1", "load:note-tidy b3"],
            "should_not_trigger": ["answer x4", "answer x5", "answer x6"]}) + "\n")
        self.assertRed("evals/heldout-v2/note-tidy.json: 'load:note-tidy a1' is also a held-out prompt in "
                       "evals/heldout/", "evals/heldout-v2/note-tidy.json: 'load:note-tidy 1' is also an authored")
        self.path("evals/heldout-v2/garden-check.json").unlink()
        self.assertRed("evals/heldout-v2/garden-check.json: file is missing")

    def test_runs_start_in_a_git_copy_of_the_workspace(self):
        pack = model.load(self.root)
        dest = workspace.build(self.root, self.root.parent / "sandbox" / "proj", pack.skills)

        def git(*args):
            return subprocess.run(["git", *args], cwd=dest, capture_output=True, text=True).stdout
        try:
            self.assertTrue((dest / "README.md").is_file())
            self.assertEqual(sorted(p.name for p in (dest / ".claude" / "skills").iterdir()), sorted(GOOD))
            log = git("log", "--format=%H %an")
            self.assertEqual(len(log.splitlines()), 1)
            self.assertEqual(git("status", "--porcelain"), "")  # the installed pack does not show as a change
            workspace.build(self.root, dest, pack.skills)  # rebuilt over the old copy: the very same commit
            self.assertEqual(git("log", "--format=%H %an"), log)
        finally:
            workspace.remove(dest.parent)
        self.assertFalse(dest.parent.exists())  # git's read-only files are removed too

    def test_the_protocol_pins_the_workspace_and_the_call_limit(self):
        self.assertValid()
        self.write("evals/workspace/notes.txt", "added after the protocol\n")
        self.assertRed("evals/PROTOCOL.md: states workspace hash", "the fixture changed after the protocol")
        self.path("evals/workspace/notes.txt").unlink()
        self.replace("evals/PROTOCOL.md", "Call limit: 8", "Call limit: 4")
        self.assertRed("states call limit 4 but tools/skillpack/triggers.py has MAX_CALLS = 8")
        self.path("evals/PROTOCOL.md").unlink()
        self.assertRed("evals/PROTOCOL.md: file is missing")

    def test_a_changed_workspace_makes_every_run_stale(self):
        self.assertEqual(self.run_evals()[0], 0)
        self.assertIn("0 run(s) owed", self.run_evals("--dry-run")[1])
        self.write("evals/workspace/README.md", "# garden-log\n\nChanged.\n")
        self.assertIn(f"{UNIQUE} run(s) owed", self.run_evals("--dry-run")[1])

    def test_no_workspace_no_runs(self):
        workspace.remove(self.path("evals/workspace"))
        code, out = self.run_evals()
        self.assertNotEqual(code, 0)
        self.assertIn("evals/workspace/ is missing", out)
