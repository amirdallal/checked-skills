"""The trigger-eval runner, driven by a stand-in CLI (fixtures/fake_claude.py) so no model is called.

The stand-in reads directives in the prompt: 'load:<skill>' calls the Skill tool, 'tool:<name>' calls another tool,
'plan:' calls TodoWrite first, 'look:' calls Glob first, 'fail:' errors, 'hide:' leaves a skill out of the init event, 'hang:' never answers.
"""
import json, sys, unittest
from types import SimpleNamespace

from helpers import FIXTURE, TOOLS, PackCase, tool

sys.path.insert(0, str(TOOLS))
from skillpack import eval_report, triggers  # noqa: E402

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


class Judge(unittest.TestCase):
    def verdict(self, *calls):
        j = triggers.Judge(["a"])
        self.assertIsNone(j.feed({"type": "system", "subtype": "init", "skills": ["a", "b"]}))
        for name, inp in calls:
            v = j.feed({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}})
            if v:
                return v

    def test_planning_and_looking_are_let_through_but_acting_is_not(self):
        self.assertEqual(self.verdict(("TodoWrite", {}), ("Glob", {}), ("Skill", {"skill": "a"})),
                         {"outcome": "skill", "skill": "a", "after": ["TodoWrite", "Glob"]})
        self.assertEqual(self.verdict(("Bash", {}), ("Skill", {"skill": "a"})), {"outcome": "tool", "tool": "Bash"})
        looks = [("Glob", {}), ("Read", {}), ("Grep", {}), ("LS", {})] * 2  # eight looks: the limit
        self.assertIsNone(self.verdict(*looks[:7]))  # seven looks and still deciding
        self.assertEqual(self.verdict(*looks),
                         {"outcome": "undecided", "tool": "LS", "after": [n for n, _ in looks[:7]]})
        self.assertEqual(triggers.MAX_CALLS, 8)

    def test_a_shell_command_that_only_lists_files_is_looking(self):
        ls = ("Bash", {"command": 'ls -la && find . -name "*.sql" | head -20'})
        self.assertEqual(self.verdict(ls, ("Skill", {"skill": "a"})),
                         {"outcome": "skill", "skill": "a", "after": ["Bash"]})
        for looking in ("ls -la && git status 2>&1 | head -5", 'ls -la "C:/x" 2>/dev/null | head -80',
                        "git log --oneline -5 2> /dev/null", "Get-ChildItem 2>$null", "ls &>/dev/null; git diff --stat"):
            with self.subTest(looking):
                self.assertTrue(triggers.only_looks(looking))
        for acting in ("npm test", "ls && rm -rf build", "find . -name x -delete", "cat a > b", "ls $(curl x)",
                       "ls 2>err.txt", "git status > out.txt", "git commit -m x", "git branch -D main",
                       "git diff --output=patch.txt", "ls 2>&1 > all.txt", "cat a > nul.txt", "echo x >nul",
                       "echo x > /dev/null.bak", "ls & rm -rf build", "git status & git push", "git diff --ext-diff",
                       "cat <(rm x)", "sort -o out.txt a", "find . -fprint out.txt"):
            with self.subTest(acting):
                self.assertEqual(self.verdict(("Bash", {"command": acting}), ("Skill", {"skill": "a"})),
                                 {"outcome": "tool", "tool": "Bash"})
        self.assertEqual(self.verdict(("mcp__acme__lookup", {}))["outcome"], "error")

    def test_a_plugin_skill_of_the_same_name_is_not_the_pack_skill(self):
        self.assertEqual(self.verdict(("Skill", {"skill": "other:a"})), {"outcome": "skill", "skill": "other:a"})
        self.assertEqual(self.verdict(("Skill", {"skill": "/a"})), {"outcome": "skill", "skill": "a"})


class Score(unittest.TestCase):
    """Majority on the should side, any run on the should-not side, and only runs whose key matches."""

    def skill(self, name, yes, no):
        return SimpleNamespace(name=name, evals={"should_trigger": yes, "should_not_trigger": no}, fields={})

    def runs(self, prompt, loaded, cli="1.0"):
        return [{"run": triggers.run_key(prompt, "m", cli, "c", n), "prompt": prompt, "sample": n,
                 "verdict": {"outcome": "skill", "skill": s} if s else {"outcome": "none"}} for n, s in enumerate(loaded)]

    def score(self, skills, records, cli="1.0"):
        return triggers.score(skills, records, lambda p, n: triggers.run_key(p, "m", cli, "c", n), 3)

    def test_majority_on_should_any_run_on_should_not(self):
        s = self.skill("a", ["y1", "y2", "y3", "y4"], ["n1", "n2", "n3"])
        recs = (self.runs("y1", "aa_") + self.runs("y2", "a__") + self.runs("y3", "aaa") + self.runs("y4", "aa_")
                + self.runs("n1", "a__") + self.runs("n2", "___") + self.runs("n3", "___"))
        recs = [dict(r, verdict={"outcome": "none"}) if r["verdict"].get("skill") == "_" else r for r in recs]
        rows, pack, missing, used = self.score([s], recs)
        self.assertEqual((rows[0]["recall"], rows[0]["false"], missing, len(used)), ((3, 4), (1, 3), 0, 21))
        self.assertFalse(rows[0]["pass"])  # 3/4 is enough, but one run of n1 loaded it

    def test_every_skill_passing_can_still_fail_the_pack_bar(self):
        skills = [self.skill(x, [f"{x}{i}" for i in range(4)], [f"{x}n{i}" for i in range(3)]) for x in "abc"]
        recs = []
        for x in "abc":
            for i in range(4):
                recs += self.runs(f"{x}{i}", x * 3 if i < 3 else "___")
            for i in range(3):
                recs += self.runs(f"{x}n{i}", "___")
        recs = [dict(r, verdict={"outcome": "none"}) if r["verdict"].get("skill") == "_" else r for r in recs]
        rows, pack, missing, _ = self.score(skills, recs)
        self.assertTrue(all(r["pass"] for r in rows))  # each 3/4 = 75%
        self.assertEqual(pack["recall"], (9, 12))
        self.assertFalse(pack["pass"])  # 75% < 85% across the pack

    def test_a_tie_among_the_other_outcomes_is_reported_as_mixed(self):
        s = self.skill("a", ["y1", "y2", "y3", "y4"], ["n1", "n2", "n3"])
        verdicts = {"y1": [{"outcome": "skill", "skill": "a"}, {"outcome": "tool", "tool": "Bash"},
                           {"outcome": "undecided", "tool": "Read"}],
                    "y2": [{"outcome": "tool", "tool": "Bash"}, {"outcome": "tool", "tool": "Bash"}, {"outcome": "none"}],
                    "y3": [{"outcome": "skill", "skill": "b"}, {"outcome": "none"}, {"outcome": "skill", "skill": "a"}],
                    "y4": [{"outcome": "undecided", "tool": "Read"}, {"outcome": "undecided", "tool": "Glob"},
                           {"outcome": "tool", "tool": "Bash"}]}
        recs = [{"run": triggers.run_key(p, "m", "1.0", "c", n), "verdict": v}
                for p, vs in verdicts.items() for n, v in enumerate(vs)]
        recs += [r for p in ("n1", "n2", "n3") for r in self.runs(p, "___")]
        recs = [dict(r, verdict={"outcome": "none"}) if r["verdict"].get("skill") == "_" else r for r in recs]
        rows, pack, missing, _ = self.score([s], recs)
        by = {p["prompt"]: p for p in rows[0]["trigger"]}
        self.assertEqual(missing, 0)
        self.assertEqual(by["y1"]["instead"], "mixed")  # one Bash, one undecided: neither explains the miss
        self.assertEqual(by["y2"]["instead"], "tool Bash")  # two of three: a real majority
        self.assertEqual(by["y3"]["instead"], "mixed")
        self.assertEqual(by["y4"]["instead"], "mixed")  # two labels tie, but both runs were still looking
        self.assertEqual(rows[0]["recall"], (0, 4))  # the scores do not move, only the explanation
        meta = {"model": "m", "cli": "1.0", "samples": 3, "runs": 21, "tokens": {}, "dates": ("d", "d"),
                "looked": 0, "undecided": 3, "answered": 0}
        text = eval_report.render([{"set": "authored", "rows": rows, "pack": pack, "meta": meta}], "c", "m")
        self.assertIn("by what most of their other runs did instead: 1 undecided, 1 another tool first, 2 mixed.",
                      text)
        self.assertIn('`a` "y1": loaded 1/3; instead: mixed (tool Bash 1, still looking (Read) 1)', text)

    def test_runs_from_another_cli_version_do_not_count(self):
        s = self.skill("a", ["y1", "y2", "y3"], ["n1", "n2", "n3"])
        recs = [r for p in ("y1", "y2", "y3") for r in self.runs(p, "aaa", cli="0.9")]
        rows, pack, missing, used = self.score([s], recs)
        self.assertEqual((missing, used), (18, []))  # 6 prompts x 3 runs, none under this CLI version
        self.assertEqual(len(self.score([s], recs, cli="0.9")[3]), 9)


if __name__ == "__main__":
    unittest.main()
