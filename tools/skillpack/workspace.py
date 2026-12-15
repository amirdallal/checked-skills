"""The project the trigger evals run in, and the protocol that pins it.

evals/workspace/ is a small fictional web-app repository. Each eval run starts inside a copy of it, made a git
repository with one commit, with every pack skill in .claude/skills/, so the model meets a request the way a user's
session would: inside a real project. evals/PROTOCOL.md was committed before the first measurement on this setup and
names the fixture's hash and the call limit; validate.py fails when either no longer matches, so neither can change
after the fact without a visible edit to the protocol.
"""
import hashlib, os, re, shutil, stat, subprocess, sys
from pathlib import Path

WORKSPACE = "evals/workspace"
PROTOCOL = "evals/PROTOCOL.md"  # protocol v1; a later protocol is a new file, evals/PROTOCOL-v<n>.md
LATER_RE = re.compile(r"PROTOCOL-v(\d+)\.md")
HASH_RE = re.compile(r"workspace hash `([0-9a-f]{16})`", re.I)
LIMIT_RE = re.compile(r"call limit: (\d+)", re.I)
# Fixed author and dates, so the one commit, and with it what Claude Code shows the model about the repository, is
# the same on every machine.
GIT_ENV = {"GIT_AUTHOR_NAME": "Acme Dev", "GIT_AUTHOR_EMAIL": "dev@example.com", "GIT_AUTHOR_DATE": "2026-03-03T10:00:00Z",
           "GIT_COMMITTER_NAME": "Acme Dev", "GIT_COMMITTER_EMAIL": "dev@example.com",
           "GIT_COMMITTER_DATE": "2026-03-03T10:00:00Z"}


def current_protocol(root):
    """The protocol in force, relative to the pack: the highest evals/PROTOCOL-v<n>.md, or evals/PROTOCOL.md (v1)
    when there is none. Older protocols stay in evals/ as history; every check and the cost cap read only this one."""
    base = Path(root) / "evals"
    later = [(int(m.group(1)), p.name) for p in base.glob("PROTOCOL-v*.md") if (m := LATER_RE.fullmatch(p.name))] \
        if base.is_dir() else []
    return f"evals/{max(later)[1]}" if later else PROTOCOL


def files(root):
    base = Path(root) / WORKSPACE
    # Sorted by the path as text: Path ordering ignores case on Windows only, and the hash must agree everywhere.
    return sorted((p for p in base.rglob("*") if p.is_file()), key=lambda p: p.relative_to(base).as_posix()) \
        if base.is_dir() else []


def fixture_hash(root):
    """Every file's path and text, line endings normalised, so a Windows checkout hashes like a Linux one."""
    base = Path(root) / WORKSPACE
    h = hashlib.sha256()
    for p in files(root):
        h.update(p.relative_to(base).as_posix().encode("utf-8") + b"\0")
        h.update(p.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()[:16]


def check(root, max_calls, out):
    """Once evals/workspace/ exists, evals/PROTOCOL.md must name its hash and the judge's call limit. Once the protocol
    registers a workspace hash, the workspace must exist: removing it would otherwise silence the check. The protocol
    is the one in force (current_protocol)."""
    proto = current_protocol(root)
    path = Path(root) / proto
    if not files(root):
        m = HASH_RE.search(path.read_text(encoding="utf-8")) if path.is_file() else None
        if m:
            out.append((WORKSPACE, f"is missing or empty, but {proto} registers workspace hash {m.group(1)}"))
        return
    if not path.is_file():
        out.append((proto, f"file is missing: {WORKSPACE}/ needs a pre-registered protocol"))
        return
    text = path.read_text(encoding="utf-8")
    m, n = HASH_RE.search(text), LIMIT_RE.search(text)
    actual = fixture_hash(root)
    if not m:
        out.append((proto, "does not state the workspace hash (\"workspace hash `<16 hex>`\")"))
    elif m.group(1) != actual:
        out.append((proto, f"states workspace hash {m.group(1)} but {WORKSPACE}/ hashes to {actual}: the fixture "
                    "changed after the protocol was registered"))
    if not n:
        out.append((proto, "does not state the call limit (\"Call limit: <n>\")"))
    elif int(n.group(1)) != max_calls:
        out.append((proto, f"states call limit {n.group(1)} but tools/skillpack/triggers.py has MAX_CALLS = "
                    f"{max_calls}: the limit changed after the protocol was registered"))


def remove(path):
    """Delete a folder, git's read-only object files included (Windows refuses to delete those as they are)."""
    def retry(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if Path(path).exists():
        shutil.rmtree(path, **({"onexc": retry} if sys.version_info >= (3, 12) else {"onerror": retry}))


# The runner deletes only folders it made itself: a sandbox folder carries SANDBOX_MARK and a name SANDBOX_NAME
# matches, and a built copy has a mark file beside it (_built_mark). Anything else is refused, so a wrong path can never take a user's
# temp folder or project with it.
SANDBOX_MARK = ".checked-skills-evals-sandbox"
SANDBOX_NAME = re.compile(r"checked-skills-evals-[0-9a-f]{8}")


def _built_mark(dest):
    return Path(dest).parent / f".{Path(dest).name}.built-by-checked-skills"


def claim_sandbox(folder):
    """Make folder the runner's own sandbox (create it and mark it). Refuses a folder that exists without the mark."""
    folder = Path(folder)
    if not SANDBOX_NAME.fullmatch(folder.name):
        raise ValueError(f"{folder}: a sandbox folder is named checked-skills-evals-<8 hex>")
    if folder.exists() and not (folder / SANDBOX_MARK).is_file():
        raise ValueError(f"{folder} exists but the eval runner did not make it; move it away, then run again")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / SANDBOX_MARK).write_text("made by tools/run_evals.py; deleted when the run ends\n", encoding="utf-8")
    return folder


def remove_sandbox(folder):
    """Delete a sandbox folder claim_sandbox made. Returns False, deleting nothing, for any other folder."""
    folder = Path(folder)
    if not (SANDBOX_NAME.fullmatch(folder.name) and (folder / SANDBOX_MARK).is_file()):
        return False
    remove(folder)
    return True


def build(root, dest, skills):
    """Copy the fixture to dest, make it a git repository with one fixed commit, and install the skills. An existing
    dest is replaced only when an earlier build made it."""
    if Path(dest).exists() and not _built_mark(dest).is_file():
        raise ValueError(f"{dest} exists and workspace.build did not make it; refusing to delete it")
    remove(dest)
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    _built_mark(dest).write_text("", encoding="utf-8")
    shutil.copytree(Path(root) / WORKSPACE, dest)
    env = {**os.environ, **GIT_ENV}
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "Checkout page and orders table"]):
        subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args], cwd=dest, env=env,
                       check=True, capture_output=True)
    # The pack is installed the way a user installs it, but kept out of git status, so the repository reads clean.
    (Path(dest) / ".git" / "info").mkdir(exist_ok=True)
    with (Path(dest) / ".git" / "info" / "exclude").open("a", encoding="utf-8") as f:
        f.write(".claude/\n")
    for s in skills:  # interpreter caches are left behind, as an install from git leaves them
        shutil.copytree(s.path, Path(dest) / ".claude" / "skills" / s.name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
    return dest
