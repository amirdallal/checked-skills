"""lead-scout: fingerprint.py reaches only public addresses, proven against a server on this machine."""
import http.server, importlib, sys, threading, unittest
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the skill folder: the validator would refuse it
from helpers import REPO  # noqa: E402

SCRIPTS = REPO / "skills" / "lead-scout" / "scripts"
if not (SCRIPTS / "fingerprint.py").exists():
    raise unittest.SkipTest("lead-scout is not in this pack")
sys.path.insert(0, str(SCRIPTS))
fp = importlib.import_module("fingerprint")
net = importlib.import_module("scout_net")


class PublicOnly(unittest.TestCase):
    def setUp(self):
        self.seen = []
        seen = self.seen

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                if self.path == "/redir":
                    self.send_response(302)
                    self.send_header("Location", "/secret")
                    self.end_headers()
                    return
                body = b"<html>SECRET-BODY wordpress</html>"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.origin = f"http://127.0.0.1:{server.server_port}"
        for name in ("public_http", "peer_ok"):
            self.addCleanup(setattr, net, name, getattr(net, name))

    def test_this_machine_is_refused_before_any_request(self):
        status, final, body, _, err = fp.get(self.origin + "/secret", 5)
        self.assertIsNone(status)
        self.assertEqual(body, "")
        self.assertIn("not a public", err)
        self.assertEqual(self.seen, [])
        self.assertEqual(fp.json_get(self.origin + "/secret", 5), (None, None))

    def test_a_redirect_to_a_private_address_is_refused(self):
        # Let the first hop through (it stands in for a public site), then its 302 to this machine must be refused.
        first = self.origin + "/redir"
        net.public_http = lambda url, resolve=None: url == first
        net.peer_ok = lambda address: True
        status, _, body, _, err = fp.get(first, 5)
        self.assertIsNone(status)
        self.assertNotIn("SECRET", body)
        self.assertIn("redirect to a non-public address refused", err)
        self.assertEqual(self.seen, ["/redir"])

    def test_the_connected_address_is_checked_too(self):
        # DNS rebinding: a name that looked public at the check but connects to this machine is refused on connect.
        net.public_http = lambda url, resolve=None: True
        status, _, body, _, err = fp.get(self.origin + "/secret", 5)
        self.assertIsNone(status)
        self.assertIn("non-public address", err)
        self.assertEqual(self.seen, [])

    def test_only_public_addresses_count(self):
        for address in ("127.0.0.1", "10.255.255.1", "169.254.169.254", "192.168.1.1", "::1", "fe80::1%eth0",
                        "::ffff:127.0.0.1", "64:ff9b::7f00:1", "fec0::1", "224.0.0.1", "ff02::1"):
            self.assertFalse(net.peer_ok(address), address)
        self.assertTrue(net.peer_ok("8.8.8.8"))
        self.assertTrue(net.peer_ok("64:ff9b::808:808"))  # NAT64 of 8.8.8.8
        self.assertFalse(net.public_http("file:///etc/passwd"))


if __name__ == "__main__":
    unittest.main()
