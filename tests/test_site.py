"""The skills page (site/) is generated from the same data as the skills map: deterministic, stale when a skill or a
saved result changes, every skill present without JavaScript, and a skill below its bar shown as below."""
import json, re, sys, unittest

from helpers import TOOLS, PackCase
from test_skills_map import results

sys.path.insert(0, str(TOOLS))
from skillpack import model, triggers  # noqa: E402

SITE = ["site/index.html", "site/style.css", "site/app.js", "site/skills.json"]
NAMES = ("garden-check", "garden-check-soil", "note-tidy")


class SkillsPage(PackCase):
    def add_results(self, **kw):
        self.write("evals/RESULTS.md", results(triggers.catalog_hash(model.load(self.root).skills), **kw))

    def built(self):
        code, out = self.build()
        self.assertEqual(code, 0, out)
        return self.read("site/index.html"), json.loads(self.read("site/skills.json"))

    def card(self, html, name):
        m = re.search(rf'<li class="card[^"]*" id="skill-{re.escape(name)}"[^>]*>\n[^\n]*</li>', html)
        self.assertIsNotNone(m, f"no card for {name}")
        return m.group(0)

    def test_every_skill_is_on_the_page_without_javascript(self):
        html, data = self.built()
        self.assertEqual(sorted(s["name"] for s in data["skills"]), sorted(NAMES))
        for name in NAMES:
            c = self.card(html, name)
            self.assertNotIn(" hidden", c.split(">", 1)[0], "cards are visible until app.js filters them")
            self.assertIn(f'data-copy="npx skills add example/fixture-pack --skill {name}"', c)
            self.assertIn(f"<span>--skill</span> <span>{name}</span></code>", c, "the command is on the page as text")
            self.assertIn(f"/blob/main/docs/skills/{name}.md", c)
        self.assertIn("Rates soil drainage, texture and acidity", html)
        self.assertIn('class="controls" data-controls hidden', html, "controls only appear when the script runs")

    def test_page_makes_no_outside_requests(self):
        html, _ = self.built()
        for tag in re.findall(r"<(?:script|link|img)[^>]*>", html):
            self.assertNotRegex(tag, r'(?:src|href)="(?:https?:)?//(?!example\.github\.io/)', tag)
        css, js = self.read("site/style.css"), self.read("site/app.js")
        self.assertNotRegex(css, r"@import|@font-face|url\(", "no web fonts or remote images")
        self.assertNotRegex(js, r"https?://|document\.cookie|localStorage|sessionStorage", "no tracking, no storage")

    def test_build_is_deterministic(self):
        self.add_results()
        self.built()
        first = {rel: self.path(rel).read_bytes() for rel in SITE}
        for rel in SITE:
            self.path(rel).unlink()
        self.built()
        self.assertEqual({rel: self.path(rel).read_bytes() for rel in SITE}, first)
        for rel in SITE:
            self.assertNotRegex(self.read(rel), r"20\d\d-\d\d-\d\d", f"no dates in {rel}")

    def test_purpose_edit_makes_the_page_stale(self):
        self.built()
        self.edit_json("skills/note-tidy/skill.json", lambda m: m.update(purpose="Turns notes into a list of actions."))
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("site/index.html: out of date", out)
        self.assertIn("site/skills.json: out of date", out)

    def test_stray_and_missing_files_are_stale(self):
        self.built()
        self.write("site/old.html", "<p>left behind</p>\n")
        self.path("site/app.js").unlink()
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("site/old.html: not expected", out)
        self.assertIn("site/app.js: missing", out)
        self.built()
        self.assertFalse(self.path("site/old.html").exists(), "the build removes a file it no longer writes")

    def test_a_skill_below_its_bar_is_shown_as_below(self):
        self.add_results(soil="FAIL", soil_hits=1)
        html, data = self.built()
        soil = self.card(html, "garden-check-soil")
        self.assertIn('class="card is-below"', soil)
        self.assertIn('data-below="1"', soil)
        self.assertIn('<span class="badge warn">', soil)
        self.assertIn("<span>below its bar 1/5</span>", soil)
        self.assertIn("Loaded for 1 of the 5 held-out prompts", soil)
        self.assertIn('data-below="0"', self.card(html, "note-tidy"))
        self.assertIn("<span>met its bar 4/5</span>", self.card(html, "note-tidy"))
        self.assertRegex(html, r"data-below aria-pressed=\"false\">.*Below its bar <span>1</span>")
        self.assertIn("<span>2 met their bar</span>", html)
        self.assertIn("<span>1 below their bar</span>", html)
        self.assertIn('Below it: <a href="#skill-garden-check-soil">garden-check-soil</a>.', html,
                      "the below-bar skills are named and linked, so they are findable with JavaScript off")
        self.assertEqual([s["name"] for s in data["skills"] if s["below"]], ["garden-check-soil"])

    def test_flipping_a_saved_result_changes_the_card_and_the_count(self):
        self.add_results(soil="pass", soil_hits=5)
        html, _ = self.built()
        self.assertIn("<span>met its bar 5/5</span>", self.card(html, "garden-check-soil"))
        self.assertIn("Below its bar <span>0</span>", html)
        self.add_results(soil="FAIL", soil_hits=2)
        code, out = self.build("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("site/index.html: out of date", out)
        html, _ = self.built()
        self.assertIn("<span>below its bar 2/5</span>", self.card(html, "garden-check-soil"))
        self.assertIn("Below its bar <span>1</span>", html)

    def test_page_agrees_with_the_map(self):
        self.add_results()
        html, data = self.built()
        svg = self.read(".github/skills-map-light.svg")
        for s in data["skills"]:
            self.assertIn(f">{s['label'].upper()}</text>", svg, "the page's label is the map's label")
            self.assertIn(f"<span>{s['label']}</span>", self.card(html, s["name"]))

    def test_a_false_load_is_named_as_the_reason(self):
        from skillpack.site_cards import why_below
        self.assertEqual(why_below({"loaded": 5, "of": 5, "false": 1, "not_of": 5}),
                         "Loaded for 1 of the 5 that should not, where the bar allows none.")
        self.assertEqual(why_below({"loaded": 2, "of": 5, "false": 0, "not_of": 5}),
                         "Loaded for 2 of the 5 held-out prompts that should load it, under the 75% bar.")

    def test_a_skill_with_no_result_is_not_counted_as_met(self):
        self.add_results(soil="incomplete", soil_hits=1)
        html, _ = self.built()
        self.assertIn("<span>2 met their bar</span>", html)
        self.assertIn("Of 3 skills, 2 met their bar on the held-out trigger prompts. 1 has no result.", html)
        self.assertNotIn("All 3 skills met", html)
        self.assertIn("<span>no v3 result</span>", self.card(html, "garden-check-soil"))

    def frames(self, html):
        return re.findall(r'<div class="suite-group" role="group" aria-labelledby="suite-garden-([^"]+)" '
                          r'data-suite="\1">\n<p class="suite-label" id="suite-garden-\1">([^<]*)</p>\n(.*?)\n</ul>\n'
                          r'</div>', html, re.S)

    def test_a_suite_is_one_named_frame_with_its_master_first(self):
        self.edit_json("pack.json", lambda p: p["suites"]["garden-check"].update(title="Yard check"))
        html, _ = self.built()
        frames = self.frames(html)
        self.assertEqual([(sid, label) for sid, label, _ in frames],
                         [("garden-check", "Yard check suite · 1 master + 1 member, each also works alone")],
                         "one frame per suite, named from pack.json and counted from the skills, as on the map")
        inside = re.findall(r'<li class="([^"]*)" id="skill-([^"]+)"', frames[0][2])
        self.assertEqual(inside, [("card is-master", "garden-check"), ("card", "garden-check-soil")],
                         "every member is inside, the master first and marked to span the row")
        self.assertNotIn("note-tidy", frames[0][2], "a skill outside the suite stays outside the frame")
        self.assertIn("Suite master · runs the members", self.card(html, "garden-check"))
        self.assertNotIn('class="suite"', self.card(html, "garden-check-soil"), "the frame already names a member")

    def test_a_member_without_the_suite_field_leaves_the_frame(self):
        self.edit_json("skills/garden-check-soil/skill.json", lambda m: (m.pop("suite"), m.pop("role")))
        html, _ = self.built()
        inside = re.findall(r'id="skill-([^"]+)"', self.frames(html)[0][2])
        self.assertEqual(inside, ["garden-check"], "the frame holds what the suite data says, not a name list")
        self.assertIn('id="skill-garden-check-soil"', html, "the skill is still on the page, outside the frame")

    def test_a_pack_with_no_suite_renders_no_frame(self):
        for name in ("garden-check", "garden-check-soil"):
            self.edit_json(f"skills/{name}/skill.json", lambda m: (m.pop("suite"), m.pop("role")))
        html, _ = self.built()
        self.assertEqual(self.frames(html), [])
        self.assertNotIn("suite-group", html)
        self.assertNotIn("is-master", html)

    def test_skill_text_is_escaped(self):
        hostile = '<script>alert("x")</script> & `code`'
        self.edit_json("skills/note-tidy/skill.json", lambda m: (m.update(purpose=hostile),
                                                                  m["never"].append(hostile)))
        html, data = self.built()
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; <code>code</code>", html)
        self.assertEqual(data["skills"][-1]["purpose"], hostile, "skills.json keeps the text as written")

    def test_without_results_no_skill_claims_a_result(self):
        html, data = self.built()
        self.assertTrue(all(s["result"] is None and not s["below"] for s in data["skills"]))
        self.assertEqual(html.count("<span>no v3 result</span>"), len(NAMES))
        self.assertIn("No held-out v3 trigger results saved yet.", html)


if __name__ == "__main__":
    unittest.main()
