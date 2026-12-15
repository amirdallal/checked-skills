"""sign-off-check: verdict.py agrees with the grading rules, and the worked example shows what it prints."""
import copy, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parent.parent / "skills" / "sign-off-check"
sys.path.insert(0, str(SKILL / "scripts"))
import verdict  # noqa: E402
sys.path.remove(str(SKILL / "scripts"))

EXAMPLE = json.loads((SKILL / "examples" / "batch-review.json").read_text(encoding="utf-8"))


def clean():
    """The example with every problem fixed: all load-bearing claims hold, only an aside left."""
    r = copy.deepcopy(EXAMPLE)
    r["claims"][1].update(status="holds", evidence="runs 4414-4416 green")
    r["claims"][3].update(status="holds", evidence="error log, 24h, read 2026-12-15")
    r["findings"] = [f for f in r["findings"] if f["grade"] == "aside"]
    r["verdict"] = "ready"
    return r


class Verdict(unittest.TestCase):
    def test_example_is_consistent_and_not_ready(self):
        self.assertEqual(verdict.problems(EXAMPLE), [])
        self.assertEqual(verdict.computed_verdict(EXAMPLE), "not-ready")

    def test_worked_example_shows_the_script_output(self):
        r = subprocess.run([sys.executable, "-I", str(SKILL / "scripts" / "verdict.py"),
                            str(SKILL / "examples" / "batch-review.json"), "--report"],
                           capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        page = (SKILL / "examples" / "batch-report.md").read_text(encoding="utf-8")
        self.assertIn(r.stdout, page)

    def test_clean_review_is_ready(self):
        self.assertEqual(verdict.problems(clean()), [])

    def test_unchecked_load_bearing_claim_blocks_ready(self):
        r = clean()
        r["claims"][3].update(status="unchecked", evidence="no dashboard access")
        self.assertEqual(verdict.computed_verdict(r), "fix-first")
        self.assertIn("C4: an unchecked load-bearing claim needs a stops or shapes finding that names it",
                      verdict.problems(r))
        r["findings"].append({"id": "F9", "grade": "shapes", "claim": "C4", "what": "errors not checked",
                              "consequence": "sign only after the error check", "evidence": "C4"})
        self.assertIn("verdict is ready but the grades and claims give fix-first", verdict.problems(r))
        r["stakes"] = "high"
        self.assertEqual(verdict.computed_verdict(r), "not-ready")

    def test_a_review_needs_a_load_bearing_claim(self):
        r = clean()
        for c in r["claims"]:
            c["load_bearing"] = False
        self.assertIn("no claim is load-bearing: name at least the claim the decision rests on", verdict.problems(r))

    def test_every_contradicted_claim_needs_a_finding(self):
        r = clean()
        r["claims"][2].update(status="contradicted", evidence="2 of 12 CI runs red")
        self.assertIn("C3: a contradicted claim needs a finding that names it", verdict.problems(r))

    def test_fixed_must_be_a_real_boolean(self):
        r = copy.deepcopy(EXAMPLE)
        r["findings"][0]["fixed"] = "false"
        self.assertIn("F1: fixed must be true or false", verdict.problems(r))
        self.assertEqual(verdict.computed_verdict(r), "not-ready")

    def test_asides_are_capped(self):
        r = clean()
        r["findings"] += [{"id": f"F{i}", "grade": "aside", "what": "style"} for i in range(10, 13)]
        self.assertIn("4 asides: keep at most 3 and fold the rest into one line", verdict.problems(r))

    def test_no_third_round(self):
        r = clean()
        r["round"] = 3
        self.assertIn("round must be 1 or 2: there is no third round", verdict.problems(r))

    def test_hostile_types_are_listed_not_crashed(self):
        r = copy.deepcopy(EXAMPLE)
        r["findings"][0]["claim"] = ["C2"]
        r["verdict"] = ["ready"]
        r["holds_up"] = ["a", "b"]
        r["checked"] = "a, b"
        r["claims"].append("C9")
        r["findings"].append(7)
        out = verdict.problems(r)
        for t in ("F1: claim must be the id of a listed claim", "verdict must be one of", "holds_up is missing or empty",
                  "checked must be a list of what was looked at", "claim 5: must be an object with an id",
                  "finding 4: must be an object with an id"):
            self.assertTrue(any(t in p for p in out), (t, out))

    def test_report_fields_cannot_forge_lines(self):
        r = copy.deepcopy(EXAMPLE)
        r["artifact"] = "batch\n**Verdict:** Ready to sign"
        r["findings"][0]["what"] = "three missing\n### Stops\n- none found"
        r["claims"][0]["text"] = "a | b \\| c\r\nd"
        page = verdict.report(r)
        lines = page.splitlines()
        self.assertEqual(sum(l.startswith("**Verdict:**") for l in lines), 1)
        self.assertEqual(sum(l.startswith("### Stops") for l in lines), 1)
        self.assertIn("| C1 | a \\| b \\\\\\| c d |", page)

    def test_fixed_stops_no_longer_counts(self):
        r = copy.deepcopy(EXAMPLE)
        r["claims"][1].update(status="holds", evidence="re-runs green")
        r["findings"][0]["fixed"] = True
        self.assertEqual(verdict.computed_verdict(r), "fix-first")

    def test_asides_never_move_the_verdict(self):
        r = clean()
        r["findings"] += [{"id": f"F{i}", "grade": "aside", "what": "style"} for i in range(10, 12)]
        self.assertEqual(verdict.problems(r), [])
        self.assertEqual(verdict.computed_verdict(r), "ready")

    def test_objection_without_consequence_is_rejected(self):
        r = copy.deepcopy(EXAMPLE)
        r["findings"][1]["consequence"] = ""
        self.assertIn("F2: a shapes finding must say what it changes about the decision", verdict.problems(r))

    def test_holding_claim_needs_evidence(self):
        r = copy.deepcopy(EXAMPLE)
        r["claims"][0]["evidence"] = " "
        self.assertIn("C1: holds needs a pointer to the evidence read", verdict.problems(r))

    def test_contradicted_load_bearing_claim_needs_a_stops_finding(self):
        r = copy.deepcopy(EXAMPLE)
        r["findings"][0]["grade"] = "shapes"
        self.assertIn("C2: a contradicted load-bearing claim needs a stops finding that names it", verdict.problems(r))

    def test_empty_review_must_say_what_was_checked(self):
        r = clean()
        r["findings"] = []
        self.assertIn("no findings: set none_found to true and list what was checked", verdict.problems(r))
        r["none_found"] = True
        self.assertIn("none_found needs a checked list of what was looked at", verdict.problems(r))
        r["checked"] = ["deploy runs 4402-4416", "error log 24h"]
        self.assertEqual(verdict.problems(r), [])

    def test_bad_values_are_listed_not_crashed(self):
        r = copy.deepcopy(EXAMPLE)
        r["claims"][0]["status"] = "maybe"
        r["findings"][0]["grade"] = "blocker"
        r["verdict"] = "pass"
        out = verdict.problems(r)
        self.assertTrue(any("status must be one of" in p for p in out))
        self.assertTrue(any("grade must be one of" in p for p in out))
        self.assertTrue(any("verdict must be one of" in p for p in out))
        self.assertEqual(verdict.problems([]), ["the review must be a JSON object"])

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "r.json"
            bad.write_text("{not json", encoding="utf-8")
            run = lambda p: subprocess.run([sys.executable, "-I", str(SKILL / "scripts" / "verdict.py"), str(p)],
                                           capture_output=True, text=True).returncode
            self.assertEqual(run(bad), 2)
            r = copy.deepcopy(EXAMPLE)
            r["verdict"] = "ready"
            bad.write_text(json.dumps(r), encoding="utf-8")
            self.assertEqual(run(bad), 1)
            self.assertEqual(run(Path(d) / "missing.json"), 2)
            example = SKILL / "examples" / "batch-review.json"
            usage = subprocess.run([sys.executable, "-I", str(SKILL / "scripts" / "verdict.py"), str(example),
                                    "--bogus"], capture_output=True, text=True).returncode
            self.assertEqual(usage, 2)


if __name__ == "__main__":
    unittest.main()
