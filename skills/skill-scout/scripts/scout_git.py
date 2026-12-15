"""skill-scout: commit-subject prefixes of the repositories the user names, used by digest.py. Standard library only."""
import re
import subprocess
from collections import Counter
from pathlib import Path


def author_of(repo):
    try:
        return subprocess.run(["git", "-C", repo, "config", "user.email"], capture_output=True, text=True,
                              check=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def commit_prefixes(repos, days, author):
    lines = []
    for repo in repos:
        who = author or author_of(repo)
        cmd = ["git", "-C", repo, "log", "--all", f"--since={days} days ago", "--no-merges", "--format=%s"]
        if who:
            cmd.append(f"--author={who}")
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                 check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            lines.append(f"- {Path(repo).name}: git log failed")
            continue
        subjects = [s for s in out.splitlines() if s]
        pre = Counter()
        for s in subjects:
            m = re.match(r"^[a-z]+(\([^)]*\))?!?:", s)
            key = m.group(0) if m else " ".join(s.split()[:2])
            pre[re.sub(r"\d+", "#", key.lower())] += 1
        top = ", ".join(f"{k} {n}" for k, n in pre.most_common(12))
        lines.append(f"- **{Path(repo).resolve().name}** {len(subjects)} commits"
                     f"{' by ' + who if who else ' (all authors)'}: {top}")
    return lines
