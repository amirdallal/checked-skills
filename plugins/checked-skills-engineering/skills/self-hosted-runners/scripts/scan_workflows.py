#!/usr/bin/env python3
"""List what in a repo's GitHub Actions workflows assumes a GitHub-hosted runner.

  python3 scripts/scan_workflows.py [REPO_DIR]

Reads .github/workflows/*.yml|yaml and .github/actions/**/action.yml|yaml under REPO_DIR (default: the current
folder), line by line, and prints one finding per line: file:line: KIND: what to do. KIND is one of
  security       stop: this must change before any job runs on a self-hosted runner
  review         look at it by hand: the scan cannot tell what it does
  host           the hosted image provided this; install it on the host once, then change the step
  share          several runners on one host will collide here
  stays-hosted   a Windows or macOS label: a Linux runner cannot take it; it stays on GitHub and is still billed
  runs-on        an Ubuntu label to change to self-hosted (information: counted so the edit can be checked)

Exit 0 when only runs-on lines were found, 1 when anything else was, 2 when there is no workflow folder.
It reads only; it never edits a file. Standard library only, no YAML parser: it reads lines, so a finding is a
prompt to look, not a proof. Scripts that run: steps call (package.json, scripts/) are not read: grep them too.
"""
import re
import sys
from pathlib import Path

UBUNTU = re.compile(r"\bubuntu-(latest|slim|\d[\w.]*)(-[\w-]+)?\b")
OTHER_HOSTED = re.compile(r"\b(windows|macos)-(latest|\d[\w.]*)(-[\w-]+)?\b")
RULES = [
    ("security", re.compile(r"\bpull_request_target\b"),
     "pull_request_target runs with the base repo's secrets and can check out a fork's code: never on a "
     "self-hosted runner"),
    ("review", re.compile(r"^\s*-?\s*workflow_run\b"),
     "workflow_run: make sure it never checks out code from a fork's pull request on this runner"),
    ("review", re.compile(r"^\s*runs-on\s*:\s*['\"]?\$\{\{"),
     "runs-on is an expression: check by hand what it resolves to"),
    ("review", re.compile(r"^\s*(-\s*)?uses\s*:\s*['\"]?[^'\"\s]*\.github/workflows/"),
     "reusable workflow: its own runs-on decides where these jobs run; scan that repository too"),
    ("host", re.compile(r"(^|[\s;&|(`])sudo(\s|\\?$)"),
     "sudo cannot answer a password prompt in a runner service: install the package on the host, drop the step"),
    ("host", re.compile(r"\bapt(-get)?\b.*\b(install|update|upgrade)\b|\bdpkg\s+-i\b|\bsnap\s+install\b"
                        r"|\badd-apt-repository\b"),
     "a system package on every run: install it on the host once, then remove this step"),
    ("host", re.compile(r"--with-deps\b"),
     "--with-deps calls apt through sudo: run 'playwright install-deps' on the host once, then drop --with-deps"),
    ("host", re.compile(r"^\s*(services|container)\s*:"),
     "service and job containers need Docker on the runner, and leave root-owned files in _work"),
    ("share", re.compile(r"^\s*cache\s*:\s*['\"]?(?!false\b)\w"),
     "setup-* cache saves to GitHub's cache in a post step and can fail it on a persistent host: remove it"),
    ("share", re.compile(r"\b(localhost|127\.0\.0\.1):\d{2,5}\b|^\s*PORT\s*:\s*['\"]?\d{2,5}|--port[=\s]+\d{2,5}\b"
                         r"|(^|\s)-p\s+\d{2,5}:\d{2,5}\b|^\s*-\s*['\"]?\d{2,5}:\d{2,5}['\"]?\s*$"),
     "a fixed port: two jobs on one host will collide; derive the port from the runner name"),
]
PNPM_SETUP = re.compile(r"uses:\s*['\"]?pnpm/action-setup@")
DEST = re.compile(r"^\s*dest\s*:")
NAME_KEY = re.compile(r"^\s*-?\s*name\s*:")
STEP = re.compile(r"^(\s*)-\s")


def strip_comment(line):
    """Drop a YAML comment: a # at the start or after a space, outside quotes."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
    return line


def step_bounds(lines, i):
    """The first and last index of the list item (step) that contains line i."""
    start = i
    while start > 0 and not STEP.match(lines[start]):
        start -= 1
    m = STEP.match(lines[start])
    indent = len(m.group(1)) if m else 0
    end = i + 1
    while end < len(lines):
        nxt = lines[end]
        if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= indent:
            break
        end += 1
    return start, end


def scan_file(path):
    findings = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for no, raw in enumerate(lines, 1):
        code = strip_comment(raw)
        if not code.strip():
            continue
        named = NAME_KEY.match(code)
        for m in UBUNTU.finditer(code):
            findings.append((no, "runs-on", f"Ubuntu label {m.group(0)}: change to self-hosted"))
        for m in OTHER_HOSTED.finditer(code):
            findings.append((no, "stays-hosted", f"{m.group(0)}: a Linux runner cannot take this; it stays on "
                                                 f"GitHub and is still billed"))
        for kind, rx, advice in RULES:
            if named and kind in ("host", "share"):
                continue
            if rx.search(code):
                findings.append((no, kind, advice))
        if PNPM_SETUP.search(code):
            start, end = step_bounds(lines, no - 1)
            if not any(DEST.search(strip_comment(b)) for b in lines[start:end]):
                findings.append((no, "share", "pnpm/action-setup without dest: runners sharing one home folder delete "
                                              "each other's pnpm; set dest: ${{ runner.temp }}/setup-pnpm"))
    return findings


def files_to_scan(root):
    gh = root / ".github"
    found = [p for p in sorted((gh / "workflows").iterdir()) if p.suffix in (".yml", ".yaml")]
    if (gh / "actions").is_dir():
        found += sorted(p for p in (gh / "actions").rglob("action.y*ml") if p.suffix in (".yml", ".yaml"))
    return found


def run(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]) if argv else Path(".")
    if not (root / ".github" / "workflows").is_dir():
        print(f"scan_workflows: no {(root / '.github' / 'workflows').as_posix()} folder", file=sys.stderr)
        return 2
    files = files_to_scan(root)
    counts = {}
    for path in files:
        for no, kind, advice in scan_file(path):
            counts[kind] = counts.get(kind, 0) + 1
            print(f"{path.relative_to(root).as_posix()}:{no}: {kind}: {advice}")
    other = sum(n for k, n in counts.items() if k != "runs-on")
    print(f"scan_workflows: {len(files)} file(s), {counts.get('runs-on', 0)} Ubuntu label(s) to change, "
          f"{counts.get('stays-hosted', 0)} staying hosted, {other} other finding(s)")
    return 1 if other else 0


if __name__ == "__main__":
    sys.exit(run())
