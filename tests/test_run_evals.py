"""The trigger-eval runner, driven by a stand-in CLI (fixtures/fake_claude.py) so no model is called.

The stand-in reads directives in the prompt: 'load:<skill>' calls the Skill tool, 'tool:<name>' calls another tool,
'plan:' calls TodoWrite first, 'look:' calls Glob first, 'fail:' errors, 'hide:' leaves a skill out of the init event, 'hang:' never answers.
"""
import json, unittest

from helpers import FIXTURE, PackCase, tool

FAKE = FIXTURE.parent / "fake_claude.py"
GOOD = {
    "note-tidy": (["load:note-tidy 1", "look: load:note-tidy 2", "plan: load:note-tidy 3", "load:note-tidy 4"],
                  ["tool:WebSearch 5", "load:garden-check 6", "just answer 7"]),
    "garden-check": (["load:garden-check 1", "load:garden-check 2", "load:garden-check 3"],
                     ["load:garden-check-soil 4", "tool:Bash 5", "answer 6"]),
    "garden-check-soil": (["load:garden-check-soil 1", "load:garden-check-soil 2", "load:garden-check-soil 3"],
                          ["load:garden-check 4", "answer 5", "answer 6"]),
}
# Two skills share the prompt "answer 6": it runs once and counts for both.
UNIQUE = len({p for yes, no in GOOD.values() for p in yes + no})


class RunEvals(PackCase):
    def setUp(self):
        super().setUp()
        for name, (yes, no) in GOOD.items():
            self.set_evals(name, yes, no)

    def set_evals(self, name, yes, no):
        self.write(f"evals/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")

    def run_evals(self, *args):
        return tool("run_evals", "--root", self.root, "--claude", FAKE, "--samples", "1", "--jobs", "2", *args)

    def test_all_pass_writes_results_and_caches_runs(self):
        code, out = self.run_evals()
        self.assertEqual(code, 0, out)
        self.assertIn(f"{UNIQUE} run(s) owed", out)
        results = self.read("evals/RESULTS.md")
        self.assertIn("| `note-tidy` | 4/4 (100%) | 0/3 (0%) | pass |", results)
        self.assertIn("**Pack: loads for 10/10 (100%)", results)
        self.assertIn("| Authored prompts | `fake-model-1` | 10/10 (100%) | 0/9 (0%) | 3/3 | PASS |", results)
        self.assertIn("- Claude Code 9.9.9, default effort.", results)
        self.assertNotIn("Held-out prompts", results)  # the fixture has no evals/heldout/
        self.assertIn('`note-tidy` "load:garden-check 6": garden-check', results)  # a sibling took a near-miss
        self.assertEqual(len(self.read("evals/runs.jsonl").splitlines()), UNIQUE)
        code, out = self.run_evals()
        self.assertEqual(code, 0, out)
        self.assertIn("0 run(s) owed", out)  # every run came from the cache

    def test_a_missed_prompt_drops_recall_below_the_bar(self):
        yes, no = GOOD["note-tidy"]
        self.set_evals("note-tidy", ["tool:Bash 1", "answer 2"] + yes[2:], no)
        code, out = self.run_evals()
        self.assertEqual(code, 1, out)
        self.assertIn("note-tidy: should 2/4 (50%)", out)
        results = self.read("evals/RESULTS.md")
        self.assertIn("| `note-tidy` | 2/4 (50%) | 0/3 (0%) | FAIL |", results)
        self.assertIn('`note-tidy` "tool:Bash 1": loaded 0/1; instead: tool Bash', results)
        self.assertIn('`note-tidy` "answer 2": loaded 0/1; instead: no tool', results)

    def test_a_false_trigger_fails_the_skill(self):
        yes, no = GOOD["garden-check"]
        self.set_evals("garden-check", yes, no[:2] + ["load:garden-check 9"])
        code, out = self.run_evals()
        self.assertEqual(code, 1, out)
        self.assertIn("| `garden-check` | 3/3 (100%) | 1/3 (33%) | FAIL |", self.read("evals/RESULTS.md"))

    def test_majority_of_samples_decides(self):
        code, out = tool("run_evals", "--root", self.root, "--claude", FAKE, "--samples", "3", "--skill", "note-tidy")
        self.assertEqual(code, 0, out)
        self.assertIn("21 run(s) owed", out)
        self.assertIn("missing across the pack", out)  # one skill run: RESULTS.md waits for the whole pack
        self.assertFalse(self.path("evals/RESULTS.md").exists())

    def test_changing_any_description_makes_every_run_stale(self):
        self.assertEqual(self.run_evals()[0], 0)
        self.assertIn("RESULTS.md matches the current descriptions", self.run_evals("--dry-run")[1])
        self.replace("skills/garden-check-soil/SKILL.md", "description: ", "description: Soil only. ")
        code, out = self.run_evals("--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn(f"{UNIQUE} run(s) owed", out)  # note-tidy's runs too: a sibling's description changes the race
        self.assertIn("RESULTS.md does not match the current descriptions", out)
        code, out = self.run_evals("--report")  # stale runs are never reported as current
        self.assertEqual(code, 2, out)
        self.assertIn("not rewritten", out)

    def test_runs_judged_by_older_rules_are_pruned(self):
        self.assertEqual(self.run_evals()[0], 0)
        runs = [json.loads(l) for l in self.read("evals/runs.jsonl").splitlines()]
        stale = dict(runs[0], run="0" * 20, rules="older-rules")  # same descriptions, other judging rules
        self.write("evals/runs.jsonl", "".join(json.dumps(r) + "\n" for r in runs + [stale]))
        self.assertEqual(self.run_evals("--report")[0], 0)
        self.assertNotIn("older-rules", self.read("evals/runs.jsonl"))
        self.assertEqual(len(self.read("evals/runs.jsonl").splitlines()), UNIQUE)

    def test_report_rewrites_results_from_saved_runs_only(self):
        self.assertEqual(self.run_evals()[0], 0)
        self.path("evals/RESULTS.md").unlink()
        code, out = self.run_evals("--report")
        self.assertEqual(code, 0, out)
        self.assertIn("0 run(s) owed", out)
        self.assertIn("| `garden-check` | 3/3 (100%) | 0/3 (0%) | pass |", self.read("evals/RESULTS.md"))

    def test_heldout_set_is_run_and_reported_first(self):
        code, out = self.run_evals("--set", "heldout")
        self.assertEqual(code, 2, out)  # no held-out prompts yet: nothing measured is not a pass
        self.assertIn("nothing measured", out)
        self.write("evals/heldout/note-tidy.json", json.dumps({
            "should_trigger": ["load:note-tidy h1", "answer h2", "load:note-tidy h3"],
            "should_not_trigger": ["answer h4", "tool:Bash h5", "load:garden-check h6"]}) + "\n")
        for name in ("garden-check", "garden-check-soil"):
            self.write(f"evals/heldout/{name}.json", json.dumps({
                "should_trigger": [f"load:{name} {name}{i}" for i in (1, 2, 3)],
                "should_not_trigger": [f"answer {name}{i}" for i in (4, 5, 6)]}) + "\n")
        self.assertValid()
        code, out = self.run_evals("--set", "authored")
        self.assertEqual(code, 0, out)
        self.assertNotIn("h1", self.read("evals/runs.jsonl"))  # --set authored leaves the held-out prompts alone
        code, out = self.run_evals("--set", "heldout")
        self.assertEqual(code, 1, out)  # 2/3 held out is below the 75% bar even though the authored set passes
        self.assertIn("18 run(s) owed for 3 skill(s), heldout prompts", out)
        self.assertIn("note-tidy: should 2/3 (67%)", out)
        results = self.read("evals/RESULTS.md")
        held, authored = results.index("| Held-out prompts v1 (spent) | `fake-model-1` | 8/9 (89%)"), results.index("| Authored")
        self.assertLess(held, authored)  # the held-out number is the headline
        self.assertIn('`note-tidy` "answer h2": loaded 0/1; instead: no tool', results)
        self.assertIn("the held-out prompts were not tuned against", results)
        self.assertIn("descriptions were later tuned against them, so they are spent", results)  # v1
        self.assertIn("Should-trigger misses, by what most of their other runs did instead: 1 answered directly.",
                      results)
        self.assertIn("8 runs answered without acting (no tool call beyond looking); 0 were still looking after 8 calls", results)

    def test_a_heldout_prompt_that_is_also_authored_is_refused(self):
        yes, no = GOOD["note-tidy"]
        self.write("evals/heldout/note-tidy.json", json.dumps({"should_trigger": [yes[0], "a", "b"],
                                                               "should_not_trigger": ["c", "d", "e"]}) + "\n")
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        self.assertIn("evals/heldout/note-tidy.json: 'load:note-tidy 1' is also an authored prompt", out)
        out = self.validate()[1]
        self.assertIn("evals/heldout/garden-check.json: file is missing", out)  # all or none
        self.write("evals/heldout/no-such-skill.json", "{}\n")
        self.assertIn("evals/heldout/no-such-skill.json: no skill has this name", self.validate()[1])

    def test_failed_runs_are_never_counted(self):
        for prompt, why in (("fail: 9", "run ended with error_during_execution"),
                            ("hide: 9", "pack skills not listed to the model"),
                            ("mcp: 9", "MCP tools or servers reached the run"),
                            ("hang: 9", "timed out")):
            with self.subTest(prompt):
                yes, no = GOOD["note-tidy"]
                self.set_evals("note-tidy", yes, no[:2] + [prompt])
                code, out = self.run_evals("--skill", "note-tidy", "--timeout", "5")
                self.assertEqual(code, 2, out)
                self.assertIn(why, out)
                self.assertNotIn(prompt, self.read("evals/runs.jsonl"))


if __name__ == "__main__":
    unittest.main()
