"""The lead-scout scripts: leads.py on a copy of the worked example, fingerprint.py's page analysis offline."""
import contextlib, csv, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "lead-scout"
SCRIPTS = SKILL / "scripts"
ROWS = ("| 1", "| 2", "| 3", "| 4", "| 5", "| 6", "| 7", "| 8", "| 9")


def leads(folder):
    r = subprocess.run([sys.executable, str(SCRIPTS / "leads.py"), str(folder)], capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


class LeadsScript(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name) / "scout"
        shutil.copytree(SKILL / "examples" / "scout", self.dir)
        self.sites = self.dir / "data" / "sites.json"

    def tearDown(self):
        self._tmp.cleanup()

    def edit(self, change):
        rows = json.loads(self.sites.read_text(encoding="utf-8"))
        change(rows)
        self.sites.write_text(json.dumps(rows), encoding="utf-8")

    def table(self):
        return [l for l in (self.dir / "LEADS.md").read_text(encoding="utf-8").splitlines() if l.startswith(ROWS)]

    def test_example_page_shows_exactly_what_the_script_writes(self):
        code, out = leads(self.dir)
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out), {"checked": 3, "leads": 2, "skipped": 1,
                                           "wrote": ["LEADS.md", "leads.csv"]})
        page = (SKILL / "examples" / "one-lead.md").read_text(encoding="utf-8")
        self.assertEqual([l for l in page.splitlines() if l.startswith(ROWS)], self.table())

    def test_supporting_misses_alone_never_make_a_lead(self):
        self.edit(lambda rows: rows[0].update(misses=["slow", "stale", "pdf-menu", "dated"]))
        leads(self.dir)
        self.assertNotIn("Lucky Noodle", "\n".join(self.table()))

    def test_supporting_points_are_capped_at_three(self):
        self.edit(lambda rows: rows[0].update(misses=["main-job", "slow", "stale", "pdf-menu", "dated", "access"]))
        leads(self.dir)
        self.assertTrue(self.table()[0].startswith("| 11 | Lucky Noodle"), self.table())

    def test_a_lead_needs_evidence(self):
        self.edit(lambda rows: rows[0].update(evidence=[]))
        code, out = leads(self.dir)
        self.assertEqual(code, 1)
        self.assertIn("a lead needs evidence", out)

    def test_unknown_tags_and_bad_rows_are_listed(self):
        self.edit(lambda rows: rows[0].update(misses=["ugly"]) or rows[1].update(type="bar", canPay=True))
        code, out = leads(self.dir)
        self.assertEqual(code, 1)
        self.assertIn("misses must be tags from", out)
        self.assertIn("type must be one of", out)
        self.assertIn("canPay must be 0, 1 or 2", out)

    def test_no_website_rows_need_the_tag(self):
        self.edit(lambda rows: rows[2].update(site="none", url=None))
        code, out = leads(self.dir)
        self.assertEqual(code, 1)
        self.assertIn("site none needs the no-website tag", out)

    def test_site_and_tags_must_agree(self):
        self.edit(lambda rows: rows[0].update(site="broken") or rows[1]["misses"].append("no-website"))
        code, out = leads(self.dir)
        self.assertEqual(code, 1)
        self.assertIn("site broken needs the broken tag", out)
        self.assertIn("the no-website tag needs site none", out)

    def test_wrong_types_are_listed_not_crashed(self):
        self.edit(lambda rows: rows[0].update(type=["food"], status=["new"], offers=[1], canPay=1.0,
                                              checked="2026-99-99", contact={"kind": "email", "name": "Pat"})
                  or rows[1].update(misses=[["main-job"]]) or rows[3].update(skipReason="maybe"))
        code, out = leads(self.dir)
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", out)
        for text in ("type must be one of", "status must be one of", "offers must be a list of offer names",
                     "canPay must be 0, 1 or 2", "checked must be a real date", "contact must be exactly",
                     "misses must be tags from", "skipReason must be one of"):
            self.assertIn(text, out)

    def test_repeated_tags_and_offers_count_once(self):
        self.edit(lambda rows: rows[0].update(misses=["main-job", "slow", "slow", "slow"],
                                              offers=["website", "website"]))
        leads(self.dir)
        # main-job 3 + slow 1 + canPay 2 + one offer 1 + quick win 1
        self.assertTrue(self.table()[0].startswith("| 8 | Lucky Noodle"), self.table())

    def test_closed_leads_sort_last(self):
        self.edit(lambda rows: rows[0].update(status="not-interested"))
        leads(self.dir)
        self.assertIn("Glow Studio", self.table()[0])
        self.assertIn("Lucky Noodle", self.table()[1])

    def test_csv_keeps_phones_and_escapes_formulas(self):
        self.edit(lambda rows: rows[1].update(notes="=HYPERLINK(1)"))
        leads(self.dir)
        with open(self.dir / "leads.csv", encoding="utf-8", newline="") as f:
            rows = {r["id"]: r for r in csv.DictReader(f)}
        self.assertEqual(rows["lucky-noodle-springfield"]["contact"], "+1 555 0100")
        self.assertEqual(rows["glow-studio-springfield"]["notes"], "'=HYPERLINK(1)")
        self.assertNotIn("big-burger-springfield", rows)
        self.assertEqual(rows["corner-books-springfield"]["lead"], "no")


class FingerprintAnalysis(unittest.TestCase):
    def setUp(self):
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(SCRIPTS))
        import fingerprint
        self.fp = fingerprint
        sys.path.remove(str(SCRIPTS))
        self.calls = []
        self._fetch = fingerprint.fetch

    def tearDown(self):
        self.fp.fetch = self._fetch

    def stub(self, answers):
        """Replace the network: each call pops the next answer (an exception or a 4-tuple)."""
        def fake(url, ua, timeout):
            self.calls.append((url, ua))
            a = answers.pop(0)
            if isinstance(a, Exception):
                raise a
            return a
        self.fp.fetch = fake

    def test_a_refusal_is_never_retried(self):
        import urllib.error
        self.stub([urllib.error.HTTPError("https://x.example", 403, "Forbidden", {}, None)])
        out = self.fp.fingerprint("x.example", this_year=2026)
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(out["blocked"])
        self.assertFalse(out["down"])
        self.assertEqual(out["error"], "HTTP 403")

    def test_tls_failure_tries_http_once_and_keeps_the_error(self):
        import urllib.error
        page = "<meta name='viewport' content='width=device-width'><p>(c) 2025</p>"
        self.stub([urllib.error.URLError("certificate has expired"), (200, "http://x.example/", page, "")])
        out = self.fp.fingerprint("https://x.example", this_year=2026)
        self.assertEqual([c[0] for c in self.calls], ["https://x.example", "http://x.example"])
        self.assertEqual(out["httpsError"], "certificate has expired")
        self.assertFalse(out["https"])
        self.assertTrue(out["age"]["datedBuild"])
        self.assertEqual(out["age"]["copyrightYear"], 2025)

    def test_out_creates_the_folder_and_is_reused(self):
        self.stub([(200, "https://x.example/", "<meta name='viewport'>", "")])
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "fp" / "x.json"
            with contextlib.redirect_stdout(io.StringIO()):
                self.fp.main(["x.example", "--out", str(target)])
                self.fp.main(["x.example", "--out", str(target)])
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["finalUrl"], "https://x.example/")

    def test_history_skips_ip_addresses(self):
        self.assertEqual(self.fp.history("127.0.0.1", 1), (None, None))

    def test_booking_patterns_need_the_real_domain(self):
        out = self.fp.analyse("<a href='https://maps.example/sunset-boulevard'>Map</a>"
                              "<a href='https://freshairhvac.example'>x</a>"
                              "<a href='https://www.fresha.com/a/glow'>Book</a>", "", 2026)
        self.assertEqual(out["links"]["booking"], ["https://www.fresha.com/a/glow"])

    def test_old_diy_site(self):
        html = ("<html><head><script src='https://static.wixstatic.com/x.js'></script>"
                "<script src='/js/jquery-1.12.4.min.js'></script>"
                "<script src='https://cdn.userway.org/widget.js'></script></head>"
                "<body><font>Hi</font><a href='tel:+15555550100'>Call</a>"
                "<a href='/menu.pdf'>Menu</a><p>&copy; 2019 Lucky Noodle</p></body></html>")
        out = self.fp.analyse(html, "", 2026)
        self.assertEqual(out["builder"], "Wix")
        self.assertTrue(out["diyBuilder"])
        self.assertEqual(out["overlay"], "UserWay")
        self.assertEqual(out["age"]["copyrightYear"], 2019)
        self.assertTrue(out["age"]["copyrightStale"])
        self.assertTrue(out["age"]["oldJquery"])
        self.assertTrue(out["age"]["noViewport"])
        self.assertEqual(out["age"]["fontTags"], 1)
        self.assertEqual(out["links"]["tel"], ["tel:+15555550100"])
        self.assertEqual(out["links"]["booking"], [])

    def test_only_role_mailboxes_and_business_numbers_are_kept(self):
        html = ("<a href='mailto:jane.doe@acme.example'>Jane</a><a href='mailto:Info@Acme.example?subject=Hi'>Mail</a>"
                "<a href='mailto:bookings@acme.example'>Book</a><a href='tel:+1-555-0100'>Call us</a>"
                "<a href='tel:+15550199'>Jane's <b>cell</b></a><a href='tel:+15550100;ext=12'>Front</a>"
                "<a href='mailto:hi.jane.doe@acme.example'>Hi</a><a href='mailto:jane@acme.example?subject=calendly.com'>"
                "x</a><a href='tel:+15550122p12'>x</a><a href='tel:+15550133%3Bext%3D12'>x</a>"
                "<a href='tel:+15550155'><img alt=\"Jane's mobile\"></a><a href='tel:+15550144'>Call 555-0144, 7 days</a>")
        links = self.fp.analyse(html, "", 2026)["links"]
        self.assertEqual(links["mailto"], ["mailto:bookings@acme.example", "mailto:info@acme.example"])
        self.assertEqual(links["tel"], ["tel:+1-555-0100", "tel:+15550144"])
        self.assertEqual(links["notKept"], {"mailto": 3, "tel": 5})
        self.assertEqual(links["booking"], [])  # a mailto is never a booking link

    def test_modern_site_with_booking(self):
        html = ("<meta name='viewport' content='width=device-width'>"
                "<a href='https://www.vagaro.com/glow'>Book</a><form></form><p>© 2025</p>")
        out = self.fp.analyse(html, "", 2026)
        self.assertFalse(out["age"]["noViewport"])
        self.assertFalse(out["age"]["copyrightStale"])
        self.assertEqual(out["links"]["booking"], ["https://www.vagaro.com/glow"])
        self.assertEqual(out["links"]["forms"], 1)
        self.assertIsNone(out["builder"])


if __name__ == "__main__":
    unittest.main()
