"""site-launch: the page checks (robots meta and sitemap) against a small site served on this machine."""
import contextlib, http.server, io, sys, threading, unittest

sys.dont_write_bytecode = True  # no __pycache__ inside the skill folder: the validator would refuse it
from test_skill_site_launch import GOOD, check_live, site  # noqa: E402

X = {"Content-Type": "application/xml"}
PREVIEW = b"<urlset><url><loc>https://preview.example.net/</loc></url></urlset>"


class Pages(unittest.TestCase):
    def serve(self, routes):
        server = http.server.HTTPServer(("127.0.0.1", 0), site(routes))
        server.origin = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.origin

    def run_check(self, routes):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_live.main(["--main", self.serve(routes), "--delay", "0"])
        return code, out.getvalue()

    def test_a_sitemap_must_parse_and_every_url_must_be_on_the_main_host(self):
        utf16 = '<!DOCTYPE x [<!ENTITY a "{origin}/">]><urlset><url><loc>&a;</loc></url></urlset>'.encode("utf-16")
        for label, body in {"not XML": b"broken", "empty": b"<urlset></urlset>", "no loc": b"<urlset><url/></urlset>",
                            "preview after main": b"<urlset><url><loc>{origin}/</loc></url><url><loc>"
                                                  b"https://preview.example.net/</loc></url></urlset>",
                            "entities": b'<!DOCTYPE x [<!ENTITY a "b">]><urlset><url><loc>{origin}/</loc></url></urlset>',
                            "entities in UTF-16": utf16,
                            "not http": b"<urlset><url><loc>file:///etc/passwd</loc></url></urlset>",
                            "another root": b"<html><loc>{origin}/</loc></html>"}.items():
            with self.subTest(label):
                code, out = self.run_check({**GOOD, "/sitemap.xml": (200, X, body)})
                self.assertEqual(code, 1, out)
                self.assertIn("FAIL  sitemap", out)
        code, out = self.run_check(GOOD)
        self.assertIn("2 URLs, all on 127.0.0.1", out)
        mention = b"<!-- no <!DOCTYPE here --><urlset><url><loc>{origin}/</loc></url></urlset>"
        self.assertEqual(self.run_check({**GOOD, "/sitemap.xml": (200, X, mention)})[0], 0)

    def test_a_sitemap_index_is_read_down_to_its_sitemaps(self):
        index = (200, X, b"<sitemapindex><sitemap><loc>{origin}/pages.xml</loc></sitemap></sitemapindex>")
        good = {**GOOD, "/sitemap.xml": index, "/pages.xml": GOOD["/sitemap.xml"]}
        code, out = self.run_check(good)
        self.assertEqual(code, 0, out)
        self.assertIn("PASS  sitemap", out)
        self.assertIn("2 URLs", out)
        code, out = self.run_check({**good, "/pages.xml": (200, X, PREVIEW)})
        self.assertEqual(code, 1, out)
        self.assertIn("pages.xml (listed in", out)
        self.assertIn("lists preview.example.net", out)

    def test_a_sitemap_over_the_read_cap_is_read_as_far_as_it_goes(self):
        many = b"<urlset>" + b"<url><loc>{origin}/page-000000</loc></url>" * 60_000 + b"</urlset>"
        code, out = self.run_check({**GOOD, "/sitemap.xml": (200, X, many)})
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  sitemap", out)
        self.assertIn("were read, not parsed", out)
        late = many.replace(b"{origin}/page-000000", b"https://preview.example.net/x", 1)
        code, out = self.run_check({**GOOD, "/sitemap.xml": (200, X, late)})
        self.assertEqual(code, 1, out)

    def test_robots_meta_is_read_as_the_browser_parses_it(self):
        for label, head, code in (("spaces around =", b'<meta name = "robots" content = "noindex">', 1),
                                  ("upper case, no quotes", b"<META NAME=GoogleBot CONTENT=NOINDEX>", 1),
                                  ("inside a comment", b'<!-- <meta name="robots" content="noindex"> -->', 0)):
            with self.subTest(label):
                home = b"<html><head>" + head + b"</head><body>Acme</body></html>"
                got, out = self.run_check({**GOOD, "/": (200, {"Content-Type": "text/html"}, home)})
                self.assertEqual(got, code, out)


if __name__ == "__main__":
    unittest.main()
