#!/usr/bin/env python3
"""skill-scout extractor: stream Claude Code transcripts and write ONE compact row per session.

  python extract.py [--days 30] [--root DIR] [--out FILE] [--track NAMES]

--root   the transcripts folder. Default: $CLAUDE_CONFIG_DIR/projects if that variable is set, else
         ~/.claude/projects (on Windows, %USERPROFILE%\\.claude\\projects).
--out    default: ~/.cache/skill-scout/sessions-<date>-<days>d.jsonl (folder created private to the user).
--track  comma-separated file names whose edits count as bookkeeping (default below).

Reads each transcript line by line, never loads a whole file, never prints transcript text (only counts and the
output path). Prompt excerpts and titles are redacted (keys, tokens, passwords, credentials in URLs, emails, phone
numbers, IP addresses) and then cut to 400 characters. Standard library only.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

PROMPT_MAX = 400
IDLE_CAP_S = 5 * 60  # a gap longer than this counts as idle, not work
DEFAULT_TRACK = "CHANGELOG.md,TODO.md,NOTES.md,STATUS.md,CLAUDE.md,AGENTS.md"

SECRETS = [
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)",
    r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}", r"\bsk-[A-Za-z0-9_-]{16,}", r"\bgh[pousr]_[A-Za-z0-9]{20,}",
    r"\bgithub_pat_[A-Za-z0-9_]{20,}", r"\bAKIA[0-9A-Z]{16}\b", r"\bxox[abposr]-[A-Za-z0-9-]{10,}",
    r"https://hooks\.slack\.com/\S+", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}",
    r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}", r"\b[0-9a-fA-F]{32,}\b",
    # long runs mixing letters and digits (keys, AWS secrets); paths and slugs have separators, so they survive
    r"(?<![\w/])(?=[A-Za-z0-9+/_-]*\d)(?=[A-Za-z0-9+/_-]*[A-Za-z])[A-Za-z0-9+/_-]{40,}={0,2}",
]
SECRETS = [re.compile(p, re.S) for p in SECRETS]
URL_CREDS = re.compile(r"(\b[a-z][a-z0-9+.-]*://)[^\s/:@]+:[^\s/@]+@", re.I)
ASSIGNED = re.compile(r"((?:password|passwd|pwd|passphrase|secret|token|api[_-]?key|auth)[\"']?\s*[=:]\s*)"
                      r"(\"[^\"]*\"|'[^']*'|[^\n,;}]+)", re.I)
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE = re.compile(r"(?<![\w.-])\+?\d[\d ().-]{7,}\d(?![\w.-])")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def redact(s):
    s = URL_CREDS.sub(r"\1[REDACTED]@", s)
    s = ASSIGNED.sub(lambda m: m.group(1) + "[REDACTED]", s)
    for rx in SECRETS:
        s = rx.sub("[REDACTED]", s)
    s = EMAIL.sub("[email]", s)
    s = IPV4.sub("[ip]", s)
    return PHONE.sub("[phone]", s)


NOISE = [re.compile(r"<system-reminder>.*?</system-reminder>", re.S),
         re.compile(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", re.S)]


def strip_noise(s):
    for rx in NOISE:
        s = rx.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(c.get("text") or "" for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""


CLI2 = {"git", "gh", "npm", "pnpm", "yarn", "npx", "docker", "kubectl", "terraform", "cargo", "go", "make", "uv",
        "pip", "poetry", "aws", "gcloud", "az", "vercel", "supabase", "fly", "heroku"}
DEEP = {"gh", "supabase", "kubectl", "aws", "gcloud", "az"}
COMMON_LIBS = {"os", "sys", "re", "json", "fs", "path", "pathlib", "datetime", "child_process", "subprocess",
               "readline", "glob", "shutil", "collections", "itertools", "typing"}
INLINE = re.compile(r"\b(python3?|py|node)\b[^\n|;&]*?(?:\s-\s*<<|\s<<|\s-e\b|\s-c\b|\s--eval\b)")
IMPORTS = re.compile(r"(?:^|[;'\"])\s*(?:import|from)\s+([A-Za-z_]\w*)|require\(\s*['\"]([\w:@/-]+)['\"]|"
                     r"\bfrom\s+['\"]([\w:@/-]+)['\"]", re.M)
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", re.S)
SCRIPT_EXT = re.compile(r"\.(?:py|mjs|js|sh|ps1|ts|rb)$")
RUNNERS = re.compile(r"^(?:python3?|py|node|bash|sh|tsx|pwsh|powershell|ruby|deno|bun)$")


def command_heads(cmd):
    """Turn a shell command into templates: 'gh pr merge', 'script:release.sh', 'inline:python:openpyxl'."""
    heads = []
    m = INLINE.search(cmd)
    if m:
        libs = []
        for g in IMPORTS.finditer(cmd):
            lib = re.split(r"[./]", (g.group(1) or g.group(2) or g.group(3)).replace("node:", ""))[0]
            if lib not in COMMON_LIBS and lib not in libs:
                libs.append(lib)
        runner = "python" if m.group(1).startswith("py") else "node"
        heads.append(f"inline:{runner}" + (":" + "+".join(libs[:2]) if libs else ""))
    body_free = HEREDOC.sub("<<HEREDOC", cmd)  # commit messages and script bodies are not commands
    for seg in re.split(r"&&|\|\||;|\||\n", body_free):
        seg = re.sub(r"^(?:\s*(?:cd\s+\S+|export\s+\S+|[A-Z_]+=\S+)\s*)+", "", seg.strip())
        words = seg.split()
        if not words:
            continue
        exe = re.sub(r"\.exe$", "", re.sub(r"^.*[\\/]", "", words[0]))
        script = next((w for w in words[1:] if SCRIPT_EXT.search(w) and not w.startswith("-")), None)
        if RUNNERS.match(exe) and script:
            heads.append("script:" + re.sub(r"^.*[\\/]", "", script))
        elif exe in CLI2:
            rest, k = [], 1
            while k < len(words):
                if re.match(r"^-[Cc]$", words[k]):
                    k += 2
                    continue
                if not re.match(r"^[a-z][a-z-]*$", words[k]):
                    break
                rest.append(words[k])
                k += 1
            depth = 2 if exe in DEEP or (rest and rest[0] in ("worktree", "remote", "stash", "run", "exec")) else 1
            heads.append(" ".join([exe] + rest[:depth]))
    return heads


def project_of(cwd):
    if not cwd:
        return "?"
    parts = [p for p in cwd.replace("\\", "/").split("/") if p]
    if ".claude" in parts and "worktrees" in parts:  # agent worktree: name the repo that holds it
        parts = parts[:parts.index(".claude")]
    home = [p for p in str(Path.home()).replace("\\", "/").split("/") if p]
    if parts == home:
        return "~"
    return "/".join(parts[-2:]) if len(parts) >= 2 else (parts[-1] if parts else "?")


def parse_ts(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (ValueError, AttributeError):
        return None


def bump(d, k, n=1):
    d[k] = d.get(k, 0) + n


def skills_used(path):
    """Skill tool calls made inside a session's subagents (they run skills too)."""
    found = []
    for sub in sorted((path.parent / path.stem / "subagents").glob("*.jsonl")):
        with open(sub, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"Skill"' not in line:
                    continue
                try:
                    o = json.loads(line)
                    for x in o["message"]["content"]:
                        if x.get("type") == "tool_use" and x.get("name") == "Skill" and x["input"].get("skill"):
                            found.append(x["input"]["skill"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
    return found


def on_assistant(row, content, track):
    for x in content if isinstance(content, list) else []:
        if not isinstance(x, dict) or x.get("type") != "tool_use":
            continue
        row["toolCalls"] += 1
        name = re.sub(r"^mcp__[0-9a-f-]{36}__", "mcp__uuid__", str(x.get("name") or "?"))
        bump(row["tools"], name)
        inp = x.get("input") if isinstance(x.get("input"), dict) else {}
        if name == "Skill" and inp.get("skill"):
            row["skills"].append(str(inp["skill"]))
        fp = inp.get("file_path")
        if isinstance(fp, str) and name in ("Edit", "Write"):
            base = fp.replace("\\", "/").rsplit("/", 1)[-1]
            if base in track:
                bump(row["bookkeeping"], base)
        cmd = inp.get("command") if isinstance(inp.get("command"), str) else ""
        for head in command_heads(cmd):
            bump(row["cmds"], head)


def on_user(row, o):
    content = (o.get("message") or {}).get("content")
    if isinstance(content, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in content):
        row["toolErrors"] += sum(1 for x in content if isinstance(x, dict) and x.get("is_error"))
        return
    if o.get("isMeta") or o.get("isCompactSummary"):
        return
    raw = text_of(content)
    if "[Request interrupted" in raw:
        row["interrupts"] += 1
        return
    cmd = re.search(r"<command-name>/?([^<\s]+)</command-name>", raw)
    if cmd:
        row["slash"].append(cmd.group(1))
    if raw.startswith("<local-command") or raw.startswith("Caveat:"):
        return
    text = strip_noise(raw)
    if not text:
        return
    row["userTurns"] += 1
    if row["firstPrompt"] is None:
        row["spawned"] = bool(re.match(r"^(?:Background \(from the session that started|<task-notification>|"
                                       r"You are a (?:sub)?agent)", text))
        row["firstPrompt"] = redact(text)[:PROMPT_MAX]


def scan(path, since, track):
    if path.stat().st_mtime < since:
        return None
    row = {"id": path.stem, "start": None, "end": None, "activeMin": 0.0, "project": None, "title": None,
           "spawned": False, "firstPrompt": None, "userTurns": 0, "slash": [], "skills": [], "toolCalls": 0,
           "tools": {}, "cmds": {}, "bookkeeping": {}, "toolErrors": 0, "interrupts": 0, "compacts": 0, "prs": 0}
    last, auto_title = None, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip() or line.startswith('{"type":"file-history') or \
                    line.startswith('{"type":"queue-operation'):
                continue
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if not isinstance(o, dict):
                continue
            kind = o.get("type")
            if o.get("isSidechain"):  # a subagent's turn: only its skill use counts
                if kind == "assistant":
                    content = (o.get("message") or {}).get("content")
                    for x in content if isinstance(content, list) else []:
                        if isinstance(x, dict) and x.get("name") == "Skill" and isinstance(x.get("input"), dict):
                            row["skills"].append(str(x["input"].get("skill")))
                continue
            t = parse_ts(o.get("timestamp"))
            if t is not None:
                row["start"] = row["start"] or o["timestamp"]
                row["end"] = o["timestamp"]
                if last is not None:
                    row["activeMin"] += max(0, min(t - last, IDLE_CAP_S)) / 60
                last = t
            if not row["project"] and isinstance(o.get("cwd"), str):
                row["project"] = project_of(o["cwd"])
            if kind == "custom-title":
                row["title"] = o.get("customTitle") or row["title"]
            elif kind in ("summary", "ai-title"):
                auto_title = o.get("summary") or o.get("aiTitle") or o.get("title") or auto_title
            elif kind == "pr-link":
                row["prs"] += 1
            elif kind == "system" and o.get("subtype") == "compact_boundary":
                row["compacts"] += 1
            elif kind == "user":
                on_user(row, o)
            elif kind == "assistant":
                on_assistant(row, (o.get("message") or {}).get("content"), track)
    if not row["end"] or (parse_ts(row["end"]) or 0) < since:
        return None
    if row["firstPrompt"] is None and row["title"] is None:
        return None  # empty or aborted session
    try:
        side = json.loads((path.parent / row["id"] / "custom-title.json").read_text(encoding="utf-8"))
        row["title"] = side.get("customTitle") or row["title"]
    except (OSError, ValueError, AttributeError):
        pass
    row["title"] = row["title"] or (str(auto_title) if auto_title else None)
    if row["title"]:
        row["title"] = redact(str(row["title"]))[:120]
    row["skills"] += skills_used(path)
    row["activeMin"] = round(row["activeMin"])
    row["cmds"] = dict(sorted(row["cmds"].items(), key=lambda kv: -kv[1])[:20])
    row["tools"] = dict(sorted(row["tools"].items(), key=lambda kv: -kv[1])[:8])
    return row


def default_root():
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(base) / "projects" if base else Path.home() / ".claude" / "projects"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--root", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--track", default=DEFAULT_TRACK)
    a = ap.parse_args(argv)
    root = a.root or default_root()
    if not root.is_dir():
        print(f"extract: no transcripts folder at {root}; pass --root", file=sys.stderr)
        return 2
    today = dt.date.today().isoformat()
    out = a.out or Path.home() / ".cache" / "skill-scout" / f"sessions-{today}-{a.days}d.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    since = dt.datetime.now().timestamp() - a.days * 86400
    track = {t.strip() for t in a.track.split(",") if t.strip()}
    files = sorted(p for d in root.iterdir() if d.is_dir() for p in d.glob("*.jsonl"))
    started, kept, errors = dt.datetime.now(), 0, 0
    with open(out, "w", encoding="utf-8", newline="\n") as w:
        for p in files:
            try:
                row = scan(p, since, track)
            except Exception as e:  # one odd transcript must not end the run
                errors += 1
                if errors == 1:
                    print(f"extract: skipped {p.name}: {type(e).__name__}", file=sys.stderr)
                continue
            if row:
                w.write(json.dumps(row, ensure_ascii=False) + "\n")
                kept += 1
    print(json.dumps({"out": str(out), "days": a.days, "files": len(files), "sessions": kept,
                      "skippedFiles": errors, "seconds": round((dt.datetime.now() - started).total_seconds())}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
