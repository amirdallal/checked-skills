"""Shared helpers: copy the fictional fixture pack into a temp folder, run the tools on it as a user would."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
TOOLS = REPO / "tools"
FIXTURE = TESTS / "fixtures" / "pack"


def tool(name, *args, cwd=None):
    """Run tools/<name>.py and return (exit code, stdout + stderr)."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(TOOLS / f"{name}.py"), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", env=env, cwd=cwd)
    return r.returncode, r.stdout + r.stderr


class PackCase(unittest.TestCase):
    """Each test gets its own copy of the fixture pack at self.root."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "pack"
        shutil.copytree(FIXTURE, self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def path(self, rel):
        return self.root / rel

    def read(self, rel):
        return self.path(rel).read_text(encoding="utf-8")

    def write(self, rel, text):
        p = self.path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")

    def replace(self, rel, old, new):
        text = self.read(rel)
        self.assertIn(old, text, f"{old!r} not in {rel}: the fixture changed, update the test")
        self.write(rel, text.replace(old, new, 1))

    def edit_json(self, rel, fn):
        data = json.loads(self.read(rel))
        fn(data)
        self.write(rel, json.dumps(data, indent=2) + "\n")

    def validate(self, *args):
        return tool("validate", "--root", self.root, *args)

    def build(self, *args):
        return tool("build_catalog", "--root", self.root, *args)

    def assertValid(self):
        code, out = self.validate()
        self.assertEqual(code, 0, out)

    def assertRed(self, *needles):
        """validate must fail, and its output must contain every needle."""
        code, out = self.validate()
        self.assertEqual(code, 1, out)
        for n in needles:
            self.assertIn(n, out)
        return out
