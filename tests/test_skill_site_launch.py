"""site-launch: check_live.py against a small site served on this machine, as a user would run it."""
import contextlib, http.server, importlib, io, sys, tempfile, threading, unittest
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the skill folder: the validator would refuse it
from helpers import REPO  # noqa: E402

SKILL = REPO / "skills" / "site-launch"
sys.path.insert(0, str(SKILL / "scripts"))
check_live = importlib.import_module("check_live")
live_net = importlib.import_module("live_net")

LIVE_HOME = b'<html><head><meta name="robots" content="index,follow"></head><body>Acme</body></html>'
HELD_HOME = b'<html><head><meta name="robots" content="noindex"></head><body>Acme</body></html>'


def site(routes):
    """A handler class answering GET from {path: (status, headers, body)}; anything else is 404."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            status, headers, body = routes.get(self.path, (404, {}, b"not found"))
            body = body.replace(b"{origin}", self.server.origin.encode())
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v.replace("{origin}", self.server.origin))
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    return Handler


GOOD = {
    "/": (200, {"Content-Type": "text/html"}, LIVE_HOME),
    "/robots.txt": (200, {"Content-Type": "text/plain"}, b"User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n"),
    "/sitemap.xml": (200, {"Content-Type": "application/xml"},
                     b'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                     b"<url><loc>{origin}/</loc></url><url><loc>{origin}/about</loc></url></urlset>"),
    "/about-us": (301, {"Location": "/about"}, b""),
    "/about": (200, {"Content-Type": "text/html"}, b"<p>About</p>"),
    "/services/": (308, {"Location": "{origin}/services"}, b""),
    "/services": (200, {"Content-Type": "text/html"}, b"<p>Services</p>"),
    "/contact.html": (302, {"Location": "/contact"}, b""),
    "/contact": (200, {"Content-Type": "text/html"}, b"<p>Contact</p>"),
    "/old-offer": (301, {"Location": "/"}, b""),
}
MAP = """old_url,new_url,action,note
https://www.old-example.org/,,keep,
https://www.old-example.org/about-us,/about,301,
https://www.old-example.org/services/,/services,301,
https://www.old-example.org/contact.html,/contact,301,
https://www.old-example.org/old-offer,,410,
https://www.elsewhere.example/,,keep,a host nobody named
"""


class Live(unittest.TestCase):
    def serve(self, routes):
        server = http.server.HTTPServer(("127.0.0.1", 0), site(routes))
        server.origin = f"http://127.0.0.1:{server.server_port}"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.origin

    def run_check(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_live.main([*map(str, args), "--delay", "0"])
        return code, out.getvalue()

    def write_map(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = Path(tmp.name) / "redirects.csv"
        p.write_text(text, encoding="utf-8")
        return p

    def map_file(self):
        return self.write_map(MAP)

    def test_a_good_launch_passes_index_robots_and_sitemap(self):
        origin = self.serve(GOOD)
        code, out = self.run_check("--main", origin)
        self.assertEqual(code, 0, out)
        for check in ("PASS  index", "PASS  robots", "PASS  sitemap"):
            self.assertIn(check, out)

    def test_a_noindex_left_on_fails(self):
        origin = self.serve({**GOOD, "/": (200, {"Content-Type": "text/html"}, HELD_HOME)})
        code, out = self.run_check("--main", origin)
        self.assertEqual(code, 1)
        self.assertIn("FAIL  index", out)

    def test_a_noindex_header_fails_and_a_blocking_robots_fails(self):
        routes = {**GOOD, "/": (200, {"Content-Type": "text/html", "X-Robots-Tag": "noindex"}, LIVE_HOME),
                  "/robots.txt": (200, {}, b"User-agent: *\nDisallow: /\n")}
        code, out = self.run_check("--main", self.serve(routes))
        self.assertEqual(code, 1)
        self.assertIn("X-Robots-Tag", out)
        self.assertIn("disallows / for every crawler", out)
        self.assertIn("names no Sitemap", out)

    def test_every_map_row_is_proven_or_named(self):
        origin = self.serve(GOOD)
        code, out = self.run_check("--main", origin, "--base", origin, "--map", self.map_file())
        self.assertEqual(code, 1, out)
        self.assertIn(f"PASS  map      {origin}/about-us -> {origin}/about (1 hop)", out)
        self.assertIn(f"PASS  map      {origin}/services/ -> {origin}/services (1 hop)", out)
        self.assertIn("through a temporary 302 hop", out)  # /contact.html
        self.assertIn(f"FAIL  map      {origin}/old-offer -> 200", out)  # a 410 row sent home
        self.assertIn("1 hop", out)

    def test_rows_on_unnamed_hosts_are_skipped_never_fetched(self):
        fetched = []

        def get(url, agent=None, named=True):
            fetched.append(url)
            return 404, {}, b""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            check_live.main(["--main", "https://www.example.com", "--map", str(self.map_file()), "--expect-noindex",
                             "--delay", "0"], get=get)
        self.assertEqual(fetched, ["https://www.example.com"])  # the home page only
        self.assertIn("SKIP  map      https://www.elsewhere.example/", out.getvalue())
        self.assertIn("no row of", out.getvalue())  # a run that proved nothing is not green

    def test_a_skipped_row_fails_unless_skips_are_allowed(self):
        origin = self.serve(GOOD)
        p = self.write_map(f"old_url,new_url,action,note\n{origin}/about,,keep,\nhttps://www.elsewhere.example/,,keep,\n")
        code, out = self.run_check("--main", origin, "--map", p)
        self.assertEqual(code, 1, out)
        self.assertIn("1 row(s) skipped", out)
        code, out = self.run_check("--main", origin, "--map", p, "--allow-skips")
        self.assertEqual(code, 0, out)
        self.assertIn("0 failed, 0 warnings, 1 skipped", out)

    def test_an_absolute_new_url_is_replayed_on_the_preview(self):
        origin = self.serve(GOOD)
        p = self.write_map("old_url,new_url,action,note\nhttps://www.old-example.org/about-us,"
                           "https://www.example.com/about,301,\n")
        code, out = self.run_check("--main", origin, "--base", origin, "--map", p, "--skip-sitemap")
        self.assertEqual(code, 0, out)
        self.assertIn(f"-> {origin}/about (1 hop)", out)
        self.assertIn("SKIP  sitemap", out)

    def test_noindex_spelled_none_fails(self):
        home = b'<html><head><meta name="robots" content="none"></head></html>'
        code, out = self.run_check("--main", self.serve({**GOOD, "/": (200, {"Content-Type": "text/html"}, home)}))
        self.assertEqual(code, 1)
        self.assertIn("FAIL  index", out)

    def test_robots_blocking_googlebot_behind_a_bom_fails(self):
        robots = b"\xef\xbb\xbfUser-agent: Googlebot\nDisallow: /*\n\nUser-agent: *\nAllow: /\nSitemap: {origin}/s.xml\n"
        code, out = self.run_check("--main", self.serve({**GOOD, "/robots.txt": (200, {}, robots)}), "--skip-sitemap")
        self.assertEqual(code, 1)
        self.assertIn("disallows / for Googlebot", out)

    def test_a_sitemap_listing_the_preview_host_fails(self):
        sitemap = b"<urlset><url><loc>https://preview.example.net/</loc></url></urlset>"
        routes = {**GOOD, "/sitemap.xml": (200, {"Content-Type": "application/xml"}, sitemap)}
        code, out = self.run_check("--main", self.serve(routes))
        self.assertEqual(code, 1)
        self.assertIn("lists preview.example.net", out)

    def test_a_temporary_hop_before_a_removed_page_fails(self):
        for hop in (302, 303, 307):
            with self.subTest(hop):
                routes = {**GOOD, "/gone": (hop, {"Location": "/removed"}, b""), "/removed": (410, {}, b"")}
                origin = self.serve(routes)
                p = self.write_map(f"old_url,new_url,action,note\n{origin}/gone,,410,\n")
                code, out = self.run_check("--main", origin, "--map", p, "--skip-sitemap")
                self.assertEqual(code, 1, out)
                self.assertIn(f"through a temporary {hop} hop", out)

    def test_a_redirect_to_a_private_address_is_refused(self):
        calls = []

        def get(url, agent=None, named=True):
            calls.append(url)
            return 301, {"Location": "http://169.254.169.254/latest/meta-data/"}, b""
        c = check_live.Checker({"www.example.com"}, 0, get, is_public=lambda host: False)
        hops, status, _, _, problem = c.walk("https://www.example.com/x")
        self.assertIn("non-public address refused", problem)
        self.assertEqual(calls, ["https://www.example.com/x"])

    def test_bad_and_short_rows_fail_without_a_crash(self):
        p = self.write_map("old_url,new_url,action,note\n/no-host,,keep,\nhttps://www.example.com/a,,301,\n"
                           "https://www.example.com/b\n")
        code, out = self.run_check("--main", self.serve(GOOD), "--map", p, "--expect-noindex")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("bad row"), 3)

    def test_a_bare_old_host_is_named(self):
        self.assertEqual(check_live.host_of("www.old-example.org"), "www.old-example.org")
        self.assertEqual(check_live.host_of("https://WWW.Old-Example.org/x"), "www.old-example.org")

    def test_only_public_addresses_count_as_public(self):
        self.assertFalse(live_net.public("127.0.0.1"))
        self.assertFalse(live_net.public("169.254.169.254"))
        self.assertTrue(live_net.public("8.8.8.8"))

    def test_an_unnamed_host_that_connects_to_this_machine_is_refused(self):
        origin = self.serve(GOOD)  # stands in for a public name that resolves to a private address the second time
        status, _, body = live_net.request(origin + "/", named=False)
        self.assertEqual(status, 0)
        self.assertIn(b"non-public", body)


class SharedSpec(unittest.TestCase):
    def test_both_skills_ship_the_same_redirect_map_spec(self):
        harvest = REPO / "skills" / "site-harvest" / "references" / "redirect-map.md"
        launch = SKILL / "references" / "redirect-map.md"
        self.assertEqual(harvest.read_bytes(), launch.read_bytes(), "edit both copies of redirect-map.md together")


if __name__ == "__main__":
    unittest.main()
