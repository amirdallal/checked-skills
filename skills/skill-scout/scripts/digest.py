#!/usr/bin/env python3
"""skill-scout digest: turn the extractor's rows into a short markdown digest the agent reads instead of the rows.

  python digest.py SESSIONS.jsonl [--out FILE] [--skills DIR]... [--notes DIR]... [--repo DIR]... [--author TEXT]
                   [--days 30] [--threshold 0.3] [--excerpts]
  python digest.py SESSIONS.jsonl --sample ACTION_OR_WORD

Sections: A shapes (project x kind), B repeated actions inside sessions, C clusters of the user's own prompts,
D skills used and not seen, E commit-subject prefixes. Each B and C row names the installed skill whose description
overlaps it most, if any. By default no prompt text is printed: titles and cluster words only; --excerpts adds 120
redacted characters per sample. --sample prints the titles and dates of up to 10 sessions with that action or word,
and 3 near misses, to check a candidate before trusting it. Standard library only.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASIC = {"git status", "git log", "git diff", "git show", "git add", "git commit", "git push", "git fetch",
         "git branch", "git rev-parse", "git checkout", "git switch", "git ls-files", "git grep", "git pull",
         "git merge", "git", "npm", "pnpm", "npx", "yarn"}
STOP = set(("the a an and or of to in on for with from by is are be it this that as at your you our we i me my will "
            "can should must not no do does done all any each one two its into than then them they their there here "
            "when what which who how why if else only also just so but per via use using run new session sessions "
            "claude code task file files work working make sure need want please now get see still keep start "
            "started model below above line first last next whole let lets have has had been would could like look "
            "looks some more most other same these those skill skills when user users").split())
MIN_CLUSTER_POOL = 10


def median(xs):
    s = sorted(xs)
    return s[len(s) // 2] if s else 0


def err_of(r):
    """0 to about 3.5: tool-error rate, interruptions, compactions and heavy steering."""
    return (min(1, r["toolErrors"] / max(r["toolCalls"], 10)) * 2 + (r["interrupts"] > 0)
            + min(r["compacts"], 2) * 0.25 + (r["userTurns"] > 4) * 0.5)


def norm(s):
    s = (s or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"\b[a-z]?-?\d+[a-z]?\b", " ", s)
    s = re.sub(r"[^a-z\s/_-]", " ", s)
    return re.sub(r"[/_-]+", " ", s)


def words_of(s):
    return {w for w in norm(s).split() if len(w) > 2 and w not in STOP}


def load_notes(dirs):
    notes = []
    for d in dirs:
        for f in sorted(Path(d).glob("*.md")) if Path(d).is_dir() else []:
            head = f.read_text(encoding="utf-8", errors="replace")[:600]
            notes.append((f.name, f" {norm(f.stem + ' ' + head)} "))
    return notes


def notes_for(notes, words, need=2):
    return [name for name, text in notes if sum(1 for w in words if f" {w} " in text) >= need]


def skill_dirs(given):
    if given:
        return [Path(d) for d in given]
    base = Path(os.environ["CLAUDE_CONFIG_DIR"]) if os.environ.get("CLAUDE_CONFIG_DIR") else Path.home() / ".claude"
    return [base / "skills", Path(".claude") / "skills", base / "plugins"]


def installed_skills(dirs):
    """name -> description words, from every SKILL.md found (plugins are searched recursively)."""
    found = {}
    for d in dirs:
        pattern = "**/SKILL.md" if d.name == "plugins" else "*/SKILL.md"
        for p in d.glob(pattern) if d.is_dir() else []:
            text = p.read_text(encoding="utf-8", errors="replace")[:3000]
            m = re.search(r"^description:\s*(.+)$", text, re.M)
            found.setdefault(p.parent.name, words_of(m.group(1) if m else ""))
    return found


def best_skill(words, skills):
    words = set(words)
    best, score = None, 0.0
    for name, desc in skills.items():
        union = words | desc
        j = len(words & desc) / len(union) if union else 0
        if j > score:
            best, score = name, j
    return f"{best} ({score:.2f})" if best and score >= 0.08 else "-"


def shapes(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[f"{r['project'] or '?'} · {r['kind']}"].append(r)
    out = []
    for key, ms in groups.items():
        if len(ms) < 3:
            continue
        titles = [norm(r["title"]).strip() for r in ms if r.get("title")]
        out.append({"k": key, "n": len(ms), "med": median([r["activeMin"] for r in ms]),
                    "tot": sum(r["activeMin"] for r in ms), "err": round(sum(r["err"] for r in ms) / len(ms), 2),
                    "reruns": len(titles) - len(set(titles)), "prs": sum(1 for r in ms if r["prs"]),
                    "last": [f"{r['start'][5:10]} {r.get('title') or '(untitled)'}" for r in ms[-3:]]})
    for s in out:
        s["score"] = round(s["n"] * s["med"] * (1 + s["err"]))
    return sorted(out, key=lambda s: -s["score"])


def actions(rows, notes, skills):
    act = defaultdict(lambda: {"calls": 0, "sessions": []})
    for r in rows:
        for c, n in r["cmds"].items():
            act[c]["calls"] += n
            act[c]["sessions"].append(r)
    out = []
    for c, a in act.items():
        ss = a["sessions"]
        if c in BASIC or len(ss) < 4:
            continue
        words = [w for w in norm(c).split() if len(w) > 3 and w not in ("inline", "script", "node", "python")]
        out.append({"c": c, "s": len(ss), "calls": a["calls"], "per": round(a["calls"] / len(ss), 1),
                    "err": round(sum(r["err"] for r in ss) / len(ss), 2),
                    "kinds": ", ".join(f"{k} {n}" for k, n in Counter(r["kind"] for r in ss).most_common()),
                    "notes": len(notes_for(notes, words, 1)), "skill": best_skill(words, skills)})
    return sorted(out, key=lambda a: -a["s"] * a["per"])[:45]


def clusters(rows, notes, threshold, skills, excerpts):
    pool = sorted([r for r in rows if r["kind"] == "typed"], key=lambda r: r["start"])
    if len(pool) < MIN_CLUSTER_POOL:
        return [], len(pool)
    docs = [list(words_of(r.get("title")) | words_of((r.get("firstPrompt") or "")[:300])) +
            [f"skill:{s}" for s in r["skills"]] + [f"slash:{s}" for s in r["slash"]] for r in pool]
    df = Counter(t for d in docs for t in set(d))
    n = len(pool)
    vecs = []
    for d in docs:
        tf = Counter(d)
        v = sorted(((t, (1 + math.log(c)) * math.log(n / df[t])) for t, c in tf.items()
                    if 2 <= df[t] <= max(2, n * 0.2)), key=lambda x: -x[1])[:12]
        n2 = math.sqrt(sum(w * w for _, w in v)) or 1
        vecs.append({t: w / n2 for t, w in v})
    groups = []
    for i, v in enumerate(vecs):
        best, best_s = -1, 0.0
        for g, cl in enumerate(groups):
            s = sum(w * cl["centroid"].get(t, 0) for t, w in v.items())
            if s > best_s:
                best, best_s = g, s
        if best > -1 and best_s >= threshold:
            cl = groups[best]
            cl["members"].append(i)
            for t, w in v.items():
                cl["sum"][t] = cl["sum"].get(t, 0) + w
            top = sorted(cl["sum"].items(), key=lambda x: -x[1])[:20]
            n2 = math.sqrt(sum(w * w for _, w in top)) or 1
            cl["centroid"] = {t: w / n2 for t, w in top}
        else:
            groups.append({"members": [i], "sum": dict(v), "centroid": v})
    out = []
    for cl in groups:
        if len(cl["members"]) < 2:
            continue
        ms = [pool[i] for i in cl["members"]]
        words = [t for t, _ in sorted(cl["sum"].items(), key=lambda x: -x[1])][:10]
        plain = [w for w in words if ":" not in w]
        matched = notes_for(notes, plain[:5])
        err = sum(r["err"] for r in ms) / len(ms)
        med = median([r["activeMin"] for r in ms])
        out.append({"n": len(ms), "days": len({r["start"][:10] for r in ms}), "med": med,
                    "tot": sum(r["activeMin"] for r in ms), "err": round(err, 2), "notes": matched, "words": words,
                    "projects": sorted({r["project"] or "?" for r in ms})[:4], "skill": best_skill(plain, skills),
                    "score": round(len(ms) * med * (1 + err + min(len(matched), 5) * 0.2)),
                    "samples": [f"{r['start'][:10]} {r.get('title') or '(untitled)'}" +
                                (f" | {(r.get('firstPrompt') or '')[:120]}" if excerpts else "") for r in ms[-4:]]})
    return sorted(out, key=lambda c: -c["score"]), len(pool)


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


def sample(rows, key):
    key_l = key.lower()
    hit = [r for r in rows if key in r["cmds"] or key_l in norm(r.get("title")) or
           key_l in norm(r.get("firstPrompt"))]
    first = key.split()[0]
    near = [r for r in rows if r not in hit and any(c.split()[0] == first for c in r["cmds"])]
    lines = [f"# sample: {key!r}: {len(hit)} sessions"]
    lines += [f"- {r['start'][:10]} {r.get('title') or '(untitled)'} ({r['activeMin']} min)" for r in hit[-10:]]
    lines += ["", "near misses (same first word, not this action):"]
    lines += [f"- {r['start'][:10]} {r.get('title') or '(untitled)'}" for r in near[-3:]] or ["- (none)"]
    return "\n".join(lines)


def cell(s):
    return str(s).replace("|", "/")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("sessions", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--skills", action="append", default=[])
    ap.add_argument("--notes", action="append", default=[])
    ap.add_argument("--repo", action="append", default=[])
    ap.add_argument("--author")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--threshold", type=float, default=0.3)
    ap.add_argument("--excerpts", action="store_true")
    ap.add_argument("--sample")
    a = ap.parse_args(argv)
    rows = [json.loads(line) for line in a.sessions.read_text(encoding="utf-8").splitlines() if line.strip()]
    for r in rows:
        r["kind"] = "spawned" if r.get("spawned") else "typed"
        r["err"] = err_of(r)
    if a.sample:
        print(sample(rows, a.sample))
        return 0
    notes = load_notes(a.notes)
    skills = installed_skills(skill_dirs(a.skills))
    used = Counter(s.split(":")[-1] for r in rows for s in set(r["skills"] + r["slash"]))

    L = [f"# skill-scout digest: {len(rows)} sessions" + (
        f" active {min(r['start'] for r in rows)[:10]}..{max(r['end'] for r in rows)[:10]}" if rows else "")]
    L.append(f"kinds: {', '.join(f'{k} {n}' for k, n in Counter(r['kind'] for r in rows).items()) or '(none)'} | "
             f"total active hours {round(sum(r['activeMin'] for r in rows) / 60)}")
    L.append("err per session = 2 x tool-error rate + interrupted + 0.25 x compactions (max 2) + 0.5 if more than "
             "4 user turns. score = n x median active min x (1 + err [+ 0.2 per matching note, max 5]). "
             "'skill' = the installed skill whose description overlaps most (word overlap 0-1), a hint only.")
    L += ["", "## A. Shapes (project · kind), n >= 3",
          "| shape | n | med min | total min | err | reruns | with PR | score | latest |",
          "|---|---|---|---|---|---|---|---|---|"]
    for s in shapes(rows)[:30]:
        L.append(f"| {s['k']} | {s['n']} | {s['med']} | {s['tot']} | {s['err']} | {s['reruns']} | {s['prs']} | "
                 f"{s['score']} | {cell('; '.join(s['last']))} |")
    L += ["", "## B. Repeated actions inside sessions (inline:* = a script written by hand in the session)",
          f"omitted as basic: {', '.join(sorted(BASIC))}",
          "| action | sessions | calls | per session | err | kinds | notes | skill |", "|---|---|---|---|---|---|---|---|"]
    for x in actions(rows, notes, skills):
        L.append(f"| {x['c']} | {x['s']} | {x['calls']} | {x['per']} | {x['err']} | {x['kinds']} | {x['notes']} | "
                 f"{x['skill']} |")
    bk = defaultdict(lambda: {"calls": 0, "sessions": 0, "days": set()})
    for r in rows:
        for f, n in r["bookkeeping"].items():
            bk[f]["calls"] += n
            bk[f]["sessions"] += 1
            bk[f]["days"].add(r["start"][:10])
    L += ["", "Tracking files edited: " + ("; ".join(
        f"{f}: {b['sessions']} sessions on {len(b['days'])} days ({b['calls']} edits)"
        for f, b in sorted(bk.items(), key=lambda kv: -kv[1]["sessions"])) or "(none)")]
    cls, pool = clusters(rows, notes, a.threshold, skills, a.excerpts)
    L += ["", f"## C. Clusters of the user's own prompts ({pool} typed sessions, threshold {a.threshold}), n >= 2"]
    if pool < MIN_CLUSTER_POOL:
        L.append(f"too few typed sessions to cluster (need {MIN_CLUSTER_POOL}); widen --days")
    for i, c in enumerate(cls[:30], 1):
        L.append(f"### C{i} score {c['score']} | n={c['n']} on {c['days']} days | median {c['med']} min | "
                 f"total {c['tot']} | err {c['err']} | {', '.join(c['projects'])} | skill {c['skill']}")
        L.append(f"words: {', '.join(c['words'])}" + (f" | notes: {', '.join(c['notes'][:4])}" if c["notes"] else ""))
        L += [f"- {s}" for s in c["samples"]]
    L += ["", "## D. Skills (subagent use counted)",
          "used (sessions): " + (", ".join(f"{s}={n}" for s, n in used.most_common()) or "(none)"),
          f"installed and not seen in these {len(rows)} sessions: " +
          (", ".join(s for s in sorted(skills) if s not in used) or "(none)")]
    if a.repo:
        L += ["", f"## E. Commit-subject prefixes, last {a.days} days"] + commit_prefixes(a.repo, a.days, a.author)
    out = a.out or a.sessions.with_name(a.sessions.stem + "-digest.md")
    out.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"digest": str(out), "sessions": len(rows), "clusters": len(cls), "lines": len(L)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
