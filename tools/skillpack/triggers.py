"""Trigger evals: judge one headless Claude Code run and score the runs. eval_report.py writes evals/RESULTS.md.

Pure functions only; tools/run_evals.py starts the runs. A run is judged on the model's first tool call that does
something: the skill fired if that call is the Skill tool naming it. Calls that only plan, find tools or look at
files (INERT, and shell commands shell_judge.py reads as looking) are let through, because inside a project a model often reads the files a request mentions before it
picks a skill. The call after them decides, at most MAX_CALLS calls in all (evals/PROTOCOL.md says why that number).
"""
import hashlib, json, math
from collections import Counter

from . import shell_judge
from .shell_judge import only_looks  # noqa: F401  (kept importable from here)

INERT = {"ToolSearch", "TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "Glob", "Grep", "Read", "LS"}
# Bump when the judging logic changes in a way the tables do not show (here or in shell_judge.py); old runs then go
# stale. 4: shell commands judged per program and quote-aware.
JUDGE_VERSION = 4
# Pre-registered in evals/PROTOCOL.md, which validate.py checks against this value: change both or neither.
MAX_CALLS = 8
RECALL_MIN = 0.75  # per skill: share of its should_trigger prompts that load it
PACK_RECALL_MIN = 0.85  # whole pack, pooled over every should_trigger prompt
PACK_FALSE_MAX = 0.05  # whole pack, pooled over every should_not_trigger prompt


def catalog_hash(skills):
    """What the model chooses from: every pack skill's name and description. A sibling's change changes the race."""
    rows = sorted((s.name, s.fields.get("description", "")) for s in skills)
    return hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()[:16]


def _rules():
    """Every input of a verdict: the inert tools, the call limit, all of shell_judge's tables and patterns (which
    tools are shells included), and the version for logic no table shows."""
    return [sorted(INERT), MAX_CALLS, shell_judge.rules(), JUDGE_VERSION]


def rules_hash():
    """The judging rules; saved with each run so runs judged by older rules can be pruned."""
    return hashlib.sha256(json.dumps(_rules()).encode("utf-8")).hexdigest()[:12]


def run_key(prompt, model, cli, catalog, sample, workspace=None):
    """A change to the judging rules or to the workspace the runs start in also makes old runs stale."""
    parts = [prompt, model, cli, catalog, sample, _rules()] + ([workspace] if workspace else [])
    return hashlib.sha256(json.dumps(parts).encode("utf-8")).hexdigest()[:20]


class Judge:
    """Feed it the stream-json events of one run; feed() returns the verdict once it is known, else None.

    Verdicts: {"outcome": "skill", "skill": name} | {"outcome": "tool", "tool": name} | {"outcome": "none"}
    | {"outcome": "undecided", "tool": name} | {"outcome": "error", "error": text}. "none" means the model answered
    without calling any tool; "undecided" that it was still only looking after MAX_CALLS calls. Both count as misses.
    """

    def __init__(self, expected_skills):
        self.expected = set(expected_skills)
        self.calls = 0
        self.before = []
        self.usage = {}  # message id -> usage, counted once per model call
        self.cli = None

    def feed(self, e):
        kind = e.get("type")
        if kind == "system" and e.get("subtype") == "init":
            self.cli = e.get("claude_code_version")
            missing = self.expected - set(e.get("skills") or [])
            if missing:
                return {"outcome": "error", "error": f"pack skills not listed to the model: {sorted(missing)}"}
            mcp = [t for t in e.get("tools") or [] if t.startswith("mcp__")] + list(e.get("mcp_servers") or [])
            if mcp:  # the runner's own connectors would make the numbers depend on who runs it
                return {"outcome": "error", "error": f"MCP tools or servers reached the run: {mcp[:3]}"}
        elif kind == "assistant":
            msg = e.get("message") or {}
            if msg.get("id") and msg.get("usage"):
                self.usage[msg["id"]] = msg["usage"]
            for block in msg.get("content") or []:
                if block.get("type") != "tool_use":
                    continue
                self.calls += 1
                name = block.get("name", "")
                if name == "Skill":  # pack skills load unprefixed; a 'plugin:name' is some other skill
                    skill = str((block.get("input") or {}).get("skill", ""))
                    return self._done({"outcome": "skill", "skill": skill.lstrip("/")})
                if name.startswith("mcp__"):
                    return {"outcome": "error", "error": f"an MCP tool reached the run: {name}"}
                looks = name in INERT or (name in shell_judge.SHELLS
                                          and shell_judge.only_looks((block.get("input") or {}).get("command")))
                if looks:
                    if self.calls < MAX_CALLS:
                        self.before.append(name)
                        continue
                    return self._done({"outcome": "undecided", "tool": name})
                return self._done({"outcome": "tool", "tool": name})
        elif kind == "result":
            if e.get("is_error") or e.get("subtype") != "success":
                return {"outcome": "error", "error": f"run ended with {e.get('subtype')}"}
            return self._done({"outcome": "none"})
        return None

    def _done(self, verdict):
        if self.before:
            verdict["after"] = self.before  # the calls let through first, e.g. ["Glob"]
        return verdict

    def tokens(self):
        total = Counter()
        for u in self.usage.values():
            for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"):
                total[k] += int(u.get(k) or 0)
        return dict(total)


def label(rec):
    """How a run reads in the report: the skill it loaded, 'tool X', 'still looking (X)' or 'no tool'."""
    o = rec["verdict"]
    if o["outcome"] == "skill":
        return o["skill"]
    if o["outcome"] == "tool":
        return f"tool {o['tool']}"
    if o["outcome"] == "undecided":
        return f"still looking ({o['tool']})"
    return "no tool"


MIXED = "mixed"


def instead(other):
    """What the runs that did not load the skill did: the outcome most of them share, or 'mixed' when the top
    outcomes tie (one Bash, one undecided), since then no single outcome explains the miss."""
    if not other:
        return None
    if len(other) > 1 and other[0][1] == other[1][1]:
        return MIXED
    return other[0][0]


def prompts(skill, which="authored"):
    """One eval set of a skill: 'authored' is evals/<name>.json; a held-out set ('heldout', 'heldout-v2') is
    evals/<its folder>/<name>.json."""
    if which == "authored":
        return getattr(skill, "evals", None) or {}
    return (getattr(skill, "held", None) or {}).get(which) or {}


def score(skills, records, key, samples, which="authored"):
    """Score the runs whose saved key equals key(prompt, n) for n < samples: same model, CLI, descriptions and rules.

    A should-trigger prompt counts when the skill loaded in a majority of its runs; a should-not-trigger prompt counts
    against the skill if it loaded in any run. Only skills that have prompts in the set `which` get a row.
    Returns (rows, pack, missing_runs, used_records).
    """
    skills = [s for s in skills if prompts(s, which)]
    saved = {r["run"]: r for r in records}
    by_prompt, used = {}, {}
    for s in skills:
        for prompt in prompts(s, which).get("should_trigger", []) + prompts(s, which).get("should_not_trigger", []):
            for n in range(samples):
                r = saved.get(key(prompt, n))
                if r:
                    by_prompt.setdefault(prompt, {})[n] = r
                    used[r["run"]] = r
    need = math.floor(samples / 2) + 1
    names = {s.name for s in skills}
    rows, missing = [], 0
    for s in sorted(skills, key=lambda s: s.name):
        row = {"skill": s.name, "trigger": [], "not": []}
        for side, key in (("trigger", "should_trigger"), ("not", "should_not_trigger")):
            for prompt in prompts(s, which).get(key, []):
                runs = by_prompt.get(prompt, {})
                if len(runs) < samples:
                    missing += samples - len(runs)
                    row[side].append({"prompt": prompt, "complete": False})
                    continue
                labels = Counter(label(r) for r in runs.values())
                fired = labels.get(s.name, 0)
                other = [(n, c) for n, c in labels.most_common() if n != s.name]
                row[side].append({"prompt": prompt, "complete": True, "fired": fired, "of": samples,
                                  "yes": fired >= (need if side == "trigger" else 1), "flaky": 0 < fired < samples,
                                  "instead": instead(other), "others": other,
                                  "sibling": next((n for n, _ in other if n in names), None)})
        t = [p for p in row["trigger"] if p["complete"]]
        n = [p for p in row["not"] if p["complete"]]
        row["recall"] = (sum(p["yes"] for p in t), len(t))
        row["false"] = (sum(p["yes"] for p in n), len(n))
        row["complete"] = len(t) == len(row["trigger"]) and len(n) == len(row["not"])
        row["pass"] = row["complete"] and t and row["recall"][0] / len(t) >= RECALL_MIN and row["false"][0] == 0
        rows.append(row)
    hit = sum(r["recall"][0] for r in rows)
    tot = sum(r["recall"][1] for r in rows)
    fal = sum(r["false"][0] for r in rows)
    ntot = sum(r["false"][1] for r in rows)
    pack = {"recall": (hit, tot), "false": (fal, ntot),
            "pass": missing == 0 and tot > 0 and hit / tot >= PACK_RECALL_MIN and fal / max(ntot, 1) <= PACK_FALSE_MAX
            and all(r["pass"] for r in rows)}
    return rows, pack, missing, list(used.values())


def pct(pair):
    a, b = pair
    return f"{a}/{b} ({round(100 * a / b)}%)" if b else "-"
