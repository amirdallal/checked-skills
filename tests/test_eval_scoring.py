"""The trigger judge and the scoring of saved runs, with no model and no CLI."""
import sys, unittest
from types import SimpleNamespace

from helpers import TOOLS

sys.path.insert(0, str(TOOLS))
from skillpack import eval_report, triggers  # noqa: E402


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
