"""skills/self-hosted-runners/scripts/scan_workflows.py: what it flags, what it leaves alone, and its exit codes."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path

from helpers import REPO

SCRIPT = REPO / "skills" / "self-hosted-runners" / "scripts" / "scan_workflows.py"

HOSTED = """\
name: ci
on:
  pull_request:
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-node@v4
        with:
          cache: pnpm
      - run: sudo apt-get install -y jq
      - run: pnpm exec playwright install --with-deps chromium
      - run: npx wait-on http://localhost:3000
  build:
    runs-on: [ubuntu-22.04]
"""

CLEAN = """\
name: ci
on:
  pull_request:
jobs:
  test:
    # was ubuntu-latest; sudo apt-get moved to the host
    runs-on: [self-hosted, linux, x64]
    steps:
      - name: no sudo here, no apt-get install either
        uses: pnpm/action-setup@v4
        with:
          dest: ${{ runner.temp }}/setup-pnpm
      - with:
          dest: ${{ runner.temp }}/setup-pnpm
        uses: pnpm/action-setup@v4
      - uses: actions/setup-node@v4
        with:
          cache: false
      - run: echo "issue #12 fixed" && pnpm exec playwright install chromium
"""


def scan(files):
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items():
            p = Path(tmp) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8", newline="\n")
        (Path(tmp) / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
        r = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True, encoding="utf-8",
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return r.returncode, r.stdout + r.stderr


def wf(text, name="ci.yml"):
    return {f".github/workflows/{name}": text}


class ScanWorkflows(unittest.TestCase):
    def test_flags_each_hosted_assumption_on_its_line(self):
        code, out = scan(wf(HOSTED))
        self.assertEqual(code, 1, out)
        for expected in ("ci.yml:6: runs-on:", "ci.yml:8: share: pnpm/action-setup without dest",
                         "ci.yml:13: share: setup-* cache", "ci.yml:14: host: sudo",
                         "ci.yml:14: host: a system package", "ci.yml:15: host: --with-deps",
                         "ci.yml:16: share: a fixed port", "ci.yml:18: runs-on:"):
            self.assertIn(expected, out)
        self.assertIn("2 Ubuntu label(s) to change", out)

    def test_a_converted_workflow_is_clean_names_and_quoted_hashes_are_not_steps(self):
        code, out = scan(wf(CLEAN, "ci.yaml"))
        self.assertEqual(code, 0, out)
        self.assertIn("0 other finding(s)", out)

    def test_only_ubuntu_labels_alone_exit_0(self):
        code, out = scan(wf("jobs:\n  a:\n    runs-on: ubuntu-latest\n"))
        self.assertEqual(code, 0, out)
        self.assertIn("1 Ubuntu label(s) to change", out)

    def test_pull_request_target_is_a_security_finding_in_every_form(self):
        forms = ["on:\n  pull_request_target:\n", "on: [push, pull_request_target]\n",
                 "on:\n  - pull_request_target\n", "'on': [pull_request_target]\n",
                 "on: [push,\n  pull_request_target]\n"]
        files = {}
        for i, text in enumerate(forms):
            files.update(wf(text, f"t{i}.yml"))
        code, out = scan(files)
        self.assertEqual(code, 1, out)
        self.assertEqual(out.count(": security: pull_request_target"), len(forms), out)

    def test_labels_in_matrices_lists_and_groups_are_counted_and_other_oses_stay_hosted(self):
        text = ("jobs:\n  a:\n    strategy:\n      matrix:\n        os: [ubuntu-latest, windows-latest]\n"
                "    runs-on: ${{ matrix.os }}\n  b:\n    runs-on:\n      - ubuntu-24.04\n"
                "  c:\n    runs-on:\n      group: big\n      labels: ubuntu-latest-4-cores\n"
                "  d:\n    runs-on: macos-14\n  e:\n    uses: ./.github/workflows/deploy.yml\n")
        code, out = scan(wf(text))
        self.assertEqual(code, 1, out)
        self.assertIn("3 Ubuntu label(s) to change, 2 staying hosted", out)
        self.assertIn("ci.yml:6: review: runs-on is an expression", out)
        self.assertIn("ci.yml:17: review: reusable workflow", out)

    def test_looser_package_and_port_forms(self):
        text = ("jobs:\n  a:\n    steps:\n      - run: apt-get -y install jq\n      - run: sudo dpkg -i x.deb\n"
                "      - run: |\n          sudo \\\n            true\n"
                "      - run: next start --port 3000\n      - run: docker run -p 8080:80 nginx\n"
                "    services:\n      pg:\n        ports:\n          - 5432:5432\n")
        code, out = scan(wf(text))
        self.assertEqual(code, 1, out)
        for expected in ("ci.yml:4: host: a system package", "ci.yml:5: host: a system package",
                         "ci.yml:7: host: sudo", "ci.yml:9: share: a fixed port", "ci.yml:10: share: a fixed port",
                         "ci.yml:11: host: service", "ci.yml:14: share: a fixed port"):
            self.assertIn(expected, out)

    def test_composite_actions_are_scanned(self):
        files = wf("jobs: {}\n")
        files[".github/actions/setup/action.yml"] = "runs:\n  steps:\n    - run: sudo apt-get update\n"
        code, out = scan(files)
        self.assertEqual(code, 1, out)
        self.assertIn(".github/actions/setup/action.yml:3: host: sudo", out)

    def test_no_workflow_folder_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
