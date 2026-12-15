"""skills/worktree-windows-rescue/scripts/find_links.py: it finds folder links that point outside, unlinks only the
link, never walks into a link, and never touches a target. Symbolic links are tested where the OS lets us create
them (CI on Linux; Windows only with Developer Mode); junctions on Windows only."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path

from helpers import REPO

SCRIPT = REPO / "skills" / "worktree-windows-rescue" / "scripts" / "find_links.py"


def find_links(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


def can_symlink(tmp):
    probe = os.path.join(tmp, "probe")
    try:
        os.symlink(tmp, probe, target_is_directory=True)
        os.unlink(probe)
        return True
    except (OSError, NotImplementedError):
        return False


class Tree(unittest.TestCase):
    """main-checkout/node_modules/pkg/index.js is the target that must survive; worktree/ is what gets rescued."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.target = self.base / "main-checkout" / "node_modules"
        (self.target / "pkg").mkdir(parents=True)
        (self.target / "pkg" / "index.js").write_text("keep\n", encoding="utf-8")
        self.wt = self.base / "worktree"
        (self.wt / "src" / "deep").mkdir(parents=True)
        (self.wt / "src" / "a.txt").write_text("a\n", encoding="utf-8")

    def tearDown(self):
        for p in (self.wt / "node_modules", self.target / "pkg" / "loop"):
            if os.path.lexists(p):
                try:
                    os.rmdir(p)
                except OSError:
                    os.unlink(p)
        self._tmp.cleanup()

    def assertTargetSurvived(self):
        self.assertTrue((self.target / "pkg" / "index.js").is_file(), "the target must never be touched")


class NoLinks(Tree):
    def test_a_plain_folder_reports_nothing_and_exits_0(self):
        code, out = find_links(self.wt)
        self.assertEqual(code, 0, out)
        self.assertIn("0 folder link(s) pointing outside, 0 pointing inside", out)

    def test_a_missing_folder_exits_2(self):
        code, out = find_links(self.wt / "nope")
        self.assertEqual(code, 2, out)


class SymbolicLinks(Tree):
    def setUp(self):
        super().setUp()
        if not can_symlink(self._tmp.name):
            self.skipTest("this OS or account cannot create symbolic links")
        os.symlink(self.target, self.wt / "node_modules", target_is_directory=True)
        os.symlink(os.path.join("..", "src", "deep"), self.wt / "src" / "shortcut", target_is_directory=True)
        os.symlink(self.target / "pkg" / "index.js", self.wt / "src" / "file-link")

    def test_reports_the_outside_link_counts_the_relative_inside_one_and_ignores_file_links(self):
        code, out = find_links(self.wt)
        self.assertEqual(code, 1, out)
        self.assertIn("OUTSIDE", out)
        self.assertIn("node_modules", out)
        self.assertNotIn("file-link", out)
        self.assertNotIn("pkg", out, "the walk must not enter the link")
        self.assertIn("1 folder link(s) pointing outside, 1 pointing inside", out)
        self.assertTrue(os.path.islink(self.wt / "node_modules"), "report mode must not change anything")

    def test_unlink_removes_only_the_outside_link_and_the_target_survives(self):
        code, out = find_links(self.wt, "--unlink")
        self.assertEqual(code, 0, out)
        self.assertIn("target intact, 1 entries", out)
        self.assertFalse(os.path.lexists(self.wt / "node_modules"))
        self.assertTargetSurvived()
        self.assertTrue(os.path.islink(self.wt / "src" / "shortcut"), "inside links are left alone")
        self.assertTrue(os.path.islink(self.wt / "src" / "file-link"), "file links are left alone")

    def test_a_dangling_link_is_never_reported_as_damage(self):
        # Windows marks a dangling directory link as a directory ("target was already missing"); Linux cannot tell
        # a dangling link's kind and leaves it alone. Either way nothing was harmed and the run succeeds.
        os.symlink(self.base / "gone", self.wt / "src" / "dangling", target_is_directory=True)
        code, out = find_links(self.wt, "--unlink")
        self.assertEqual(code, 0, out)
        self.assertNotIn("TARGET CHANGED", out)
        self.assertTargetSurvived()

    def test_a_link_given_as_the_folder_is_refused(self):
        code, out = find_links(self.wt / "node_modules")
        self.assertEqual(code, 2, out)
        self.assertIn("is itself a link", out)


@unittest.skipUnless(os.name == "nt", "junctions exist on Windows only")
class Junctions(Tree):
    def junction(self, path, target):
        subprocess.run(["cmd", "/c", "mklink", "/J", str(path), str(target)], check=True, capture_output=True)

    def test_a_junction_is_found_and_unlinked_without_emptying_its_target(self):
        self.junction(self.wt / "node_modules", self.target)
        code, out = find_links(self.wt)
        self.assertEqual(code, 1, out)
        self.assertIn("OUTSIDE", out)
        code, out = find_links(self.wt, "--unlink")
        self.assertEqual(code, 0, out)
        self.assertIn("target intact", out)
        self.assertFalse(os.path.lexists(self.wt / "node_modules"))
        self.assertTargetSurvived()

    def test_the_walk_never_enters_a_junction(self):
        self.junction(self.wt / "node_modules", self.target)
        self.junction(self.target / "pkg" / "loop", self.target)  # a loop behind the link: must never be reached
        code, out = find_links(self.wt)
        self.assertIn("1 folder link(s) pointing outside, 0 pointing inside", out)
        self.assertNotIn("loop", out)

    def test_an_inside_junction_is_counted_not_listed(self):
        self.junction(self.wt / "src" / "shortcut", self.wt / "src" / "deep")
        code, out = find_links(self.wt)
        self.assertEqual(code, 0, out)
        self.assertIn("0 folder link(s) pointing outside, 1 pointing inside", out)
        os.rmdir(self.wt / "src" / "shortcut")

    def test_a_junction_given_as_the_folder_is_refused(self):
        self.junction(self.wt / "node_modules", self.target)
        code, out = find_links(self.wt / "node_modules")
        self.assertEqual(code, 2, out)

    def test_a_long_path_prefix_on_the_folder_still_classifies_inside_links(self):
        self.junction(self.wt / "src" / "shortcut", self.wt / "src" / "deep")
        code, out = find_links("\\\\?\\" + str(self.wt.resolve()))
        self.assertIn("0 folder link(s) pointing outside, 1 pointing inside", out)
        os.rmdir(self.wt / "src" / "shortcut")


if __name__ == "__main__":
    unittest.main()
