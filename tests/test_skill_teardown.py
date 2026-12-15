"""The teardown skill's ledger script, run on a copy of the skill's own worked example."""
import csv, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "teardown"
SCRIPT = SKILL / "scripts" / "ledger.py"
EXAMPLE = SKILL / "examples" / "ledger"
GLOBEX = "globex-invoicing-2026-12-01.json"
ROW_START = ("| top", "| next", "| later", "| rejected", "| declined")


def run(folder):
    r = subprocess.run([sys.executable, str(SCRIPT), str(folder)], capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


class LedgerScript(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name) / "ledger"
        shutil.copytree(EXAMPLE, self.dir)
        self.run_file = self.dir / "runs" / GLOBEX

    def tearDown(self):
        self._tmp.cleanup()

    def edit(self, change):
        data = json.loads(self.run_file.read_text(encoding="utf-8"))
        change(data)
        self.run_file.write_text(json.dumps(data), encoding="utf-8")

    def table(self):
        return [line for line in (self.dir / "LEDGER.md").read_text(encoding="utf-8").splitlines()
                if line.startswith(ROW_START)]

    def expect_problem(self, text):
        code, out = run(self.dir)
        self.assertEqual(code, 1, out)
        self.assertIn(text, out)

    def test_example_page_shows_exactly_what_the_script_writes(self):
        code, out = run(self.dir)
        self.assertEqual(code, 0, out)
        page = (SKILL / "examples" / "acme-run.md").read_text(encoding="utf-8")
        shown = [line for line in page.splitlines() if line.startswith(ROW_START)]
        self.assertEqual(shown, self.table(), "examples/acme-run.md is out of date with ledger.py")

    def test_a_repeat_across_companies_outranks_a_single_sighting(self):
        run(self.dir)
        ids = [line.split(" | ")[2] for line in self.table()]
        self.assertLess(ids.index("globex-invoicing-01"), ids.index("globex-invoicing-02"))
        self.edit(lambda d: d["rows"][0].pop("patternKey"))
        run(self.dir)
        ids = [line.split(" | ")[2] for line in self.table()]
        self.assertGreater(ids.index("globex-invoicing-01"), ids.index("globex-invoicing-02"))

    def test_supersedes_drops_the_older_row(self):
        self.edit(lambda d: d["rows"].append({**d["rows"][1], "id": "globex-invoicing-05",
                                              "supersedes": "globex-invoicing-02"}))
        code, out = run(self.dir)
        self.assertEqual(code, 0, out)
        ids = [line.split(" | ")[2] for line in self.table()]
        self.assertIn("globex-invoicing-05", ids)
        self.assertNotIn("globex-invoicing-02", ids)

    def test_run_files_are_never_edited(self):
        before = self.run_file.read_bytes()
        run(self.dir)
        self.assertEqual(before, self.run_file.read_bytes())

    def test_a_byte_order_mark_is_accepted(self):
        self.run_file.write_bytes(b"\xef\xbb\xbf" + self.run_file.read_bytes())
        code, out = run(self.dir)
        self.assertEqual(code, 0, out)

    def test_duplicate_id_fails(self):
        self.edit(lambda d: d["rows"][1].update(id="globex-invoicing-01"))
        self.expect_problem("duplicate id globex-invoicing-01")

    def test_bad_scores_fail(self):
        def change(d):
            d["rows"][0]["fit"]["acme-books"]["effort"] = "XL"
            d["rows"][1]["fit"]["acme-books"]["value"] = True
        self.edit(change)
        code, out = run(self.dir)
        self.assertEqual(code, 1)
        self.assertIn("effort must be S, M or L", out)
        self.assertIn("value must be a whole number 1-5", out)

    def test_missing_evidence_fails(self):
        self.edit(lambda d: d["rows"][0].update(evidence=[{"url": "https://example.com"}]))
        self.expect_problem("needs read: YYYY-MM-DD")

    def test_fit_must_match_run_products(self):
        self.edit(lambda d: d["rows"][0]["fit"].update({"other-product": None}))
        self.expect_problem("is not in run.products")
        self.edit(lambda d: d["rows"][0].update(fit={}))
        self.expect_problem("fit has no 'acme-books'")

    def test_a_malformed_row_is_a_problem_not_a_crash(self):
        self.edit(lambda d: d["rows"][0].update(fit={"acme-books": "high"}))
        self.expect_problem("must be an object or null")

    def test_csv_cells_cannot_start_a_formula(self):
        self.edit(lambda d: d["rows"][0].update(idea="=HYPERLINK(\"https://example.com\")"))
        self.assertEqual(run(self.dir)[0], 0)
        with open(self.dir / "ledger.csv", encoding="utf-8", newline="") as f:
            ideas = [row["idea"] for row in csv.DictReader(f)]
        self.assertIn("'=HYPERLINK(\"https://example.com\")", ideas)


if __name__ == "__main__":
    unittest.main()
