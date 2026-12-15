"""Write evals/RESULTS.md from scored trigger-eval runs (see triggers.py). Generated: never edit the output by hand."""
from .triggers import INERT, MAX_CALLS, MIXED, PACK_FALSE_MAX, PACK_RECALL_MIN, RECALL_MIN, pct

SET_TITLES = {
    "heldout-v3": ("Held-out prompts v3", "`evals/heldout-v3/`, written for the protocol in `evals/PROTOCOL-v2.md` "
                   "by a new reviewer who saw each skill's purpose, inputs and never-list and the workspace's file "
                   "list, but no description, no `SKILL.md` and no authored, v1 or v2 prompt, committed before any "
                   "run on them and measured once"),
    "heldout-v2": ("Held-out prompts v2 (spent)", "`evals/heldout-v2/`, written for the protocol in "
                   "`evals/PROTOCOL.md` by a new reviewer who saw each skill's purpose, inputs and never-list and the "
                   "workspace's file list, but no description, no authored prompt and no v1 held-out prompt; "
                   "measured twice and its results read between the two, so it is spent"),
    "heldout": ("Held-out prompts v1 (spent)", "`evals/heldout/`, written by a reviewer who saw each skill's purpose, inputs "
                "and never-list but not its description or the authored prompts, and frozen before any description "
                "was tuned; descriptions were later tuned against them, so they are spent"),
    "authored": ("Authored prompts", "`evals/<skill>.json`, written by the pack's author; descriptions were tuned "
                 "against them"),
}
ORDER = ("heldout-v3", "heldout-v2", "heldout", "authored")  # the newest held-out number is the headline


def _q(text, width=110):
    text = " ".join(text.split()).replace("|", "/")
    return f'"{text if len(text) <= width else text[:width - 3] + "..."}"'


def _verdict(ok):
    return "PASS" if ok else "FAIL"


def _miss_kinds(rows):
    """Count should-trigger misses by what most of their other runs did: answered directly, still looking
    (undecided), another tool, another skill, or mixed when no kind of outcome led (one Bash, one undecided)."""
    names = {"no tool": "answered directly", "still looking": "undecided", "tool": "another tool first"}

    def kind_of(label):
        return next((v for k, v in names.items() if label.startswith(k)), "another skill")
    counts = {}
    for r in rows:
        for p in r["trigger"]:
            if p["complete"] and not p["yes"]:
                kinds = {}
                for label, n in p.get("others") or [(p["instead"] or "no tool", 1)]:
                    kinds[kind_of(label)] = kinds.get(kind_of(label), 0) + n
                top = sorted(kinds.values(), reverse=True)
                kind = "mixed" if len(top) > 1 and top[0] == top[1] else max(kinds, key=kinds.get)
                counts[kind] = counts.get(kind, 0) + 1
    order = ("answered directly", "undecided", "another tool first", "another skill", "mixed")
    return ", ".join(f"{counts[k]} {k}" for k in order if k in counts)


def _block(out, b, detailed):
    rows, pack, meta = b["rows"], b["pack"], b["meta"]
    title, source = SET_TITLES[b["set"]]
    out.extend(["", f"## {title}, `{meta['model']}`", "", f"Prompts: {source}.", "",
                f"- Claude Code {meta['cli']}, default effort. {meta['samples']} runs per prompt; a prompt counts when "
                f"at least {meta['samples'] // 2 + 1} of them agree. Runs dated {meta['dates'][0]} to "
                f"{meta['dates'][1]}.",
                f"- {meta['runs']} runs. Tokens: " + ", ".join(f"{k} {v:,}" for k, v in sorted(meta['tokens'].items()))
                + ".",
                f"- {meta['looked']} runs looked at files first. {meta['answered']} runs answered without acting "
                f"(no tool call beyond looking); {meta['undecided']} were still looking after {MAX_CALLS} calls (undecided). Both count as "
                "not loaded.", "",
                f"**Pack: loads for {pct(pack['recall'])} of the prompts it should, and for {pct(pack['false'])} of "
                f"the prompts it should not. {_verdict(pack['pass'])}.**", ""])
    kinds = _miss_kinds(rows)
    if kinds:
        out.extend([f"Should-trigger misses, by what most of their other runs did instead: {kinds}.", ""])
    out.extend([
                "| Skill | Loads when it should | Loads when it should not | Verdict |", "|---|---|---|---|"])
    for r in rows:
        verdict = "pass" if r["pass"] else ("incomplete" if not r["complete"] else "FAIL")
        out.append(f"| `{r['skill']}` | {pct(r['recall'])} | {pct(r['false'])} | {verdict} |")
    if not detailed:
        return

    def section(name, intro, items):
        out.extend(["", f"### {name}", "", intro, ""])
        out.extend(items or ["None."])

    def instead(p):
        if p["instead"] != MIXED:
            return p["instead"]
        return f"{MIXED} ({', '.join(f'{n} {c}' for n, c in p['others'])})"

    misses = [f"- `{r['skill']}` {_q(p['prompt'])}: loaded {p['fired']}/{p['of']}; instead: {instead(p)}"
              for r in rows for p in r["trigger"] if p["complete"] and not p["yes"]]
    section("Misses", "Should-trigger prompts that did not load the skill, and what the model did instead "
            "(another skill, a first tool call such as `tool Bash`, `no tool` for a plain answer, or `mixed` when "
            "the other runs tied and no single outcome led).", misses)
    false = [f"- `{r['skill']}` {_q(p['prompt'])}: loaded {p['fired']}/{p['of']}"
             for r in rows for p in r["not"] if p["complete"] and p["yes"]]
    section("False triggers", "Should-not-trigger prompts that loaded the skill anyway.", false)
    flaky = [f"- `{r['skill']}` ({side}) {_q(p['prompt'])}: loaded {p['fired']}/{p['of']}"
             for r in rows for side, key in (("should", "trigger"), ("should not", "not"))
             for p in r[key] if p["complete"] and p["flaky"]]
    section("Split runs", "Prompts whose runs disagreed. The majority decided the verdict above.", flaky)
    sib = [f"- `{r['skill']}` {_q(p['prompt'])}: {p['sibling']}"
           for r in rows for p in r["not"] if p["complete"] and p["sibling"]]
    section("Near-misses a sibling took", "Should-not-trigger prompts that loaded another skill of this pack in at "
            "least one run. Often that is the right skill; it shows where two descriptions meet.", sib)


def render(blocks, catalog, primary, protocol="evals/PROTOCOL.md"):
    """blocks: [{"set", "rows", "pack", "meta"}], meta holding model, cli, samples, dates, runs, tokens, looked and
    undecided. Blocks of the primary model get the full miss lists; other models get their table only."""
    blocks = sorted(blocks, key=lambda b: (b["meta"]["model"] != primary, b["meta"]["model"], ORDER.index(b["set"])))
    out = ["# Trigger eval results", "",
           "Generated by `python tools/run_evals.py`. Do not edit by hand; [README.md](README.md) says how to "
           "reproduce it.", "",
           f"Skill descriptions hash `{catalog}`: these numbers hold for exactly these descriptions.", "",
           f"Bars: each skill loads for at least {round(RECALL_MIN * 100)}% of its should-trigger prompts and for none "
           f"of its should-not-trigger prompts; across the pack, at least {round(PACK_RECALL_MIN * 100)}% and at most "
           f"{round(PACK_FALSE_MAX * 100)}%. A should-trigger prompt counts when most of its runs loaded the skill; a "
           "should-not-trigger prompt counts against it if any run did.", "",
           "| Prompts | Model | Loads when it should | Loads when it should not | Skills at their bar | Pack |",
           "|---|---|---|---|---|---|"]
    for b in blocks:
        rows = b["rows"]
        out.append(f"| {SET_TITLES[b['set']][0]} | `{b['meta']['model']}` | {pct(b['pack']['recall'])} | "
                   f"{pct(b['pack']['false'])} | {sum(bool(r['pass']) for r in rows)}/{len(rows)} | "
                   f"{_verdict(b['pack']['pass'])} |")
    for b in blocks:
        _block(out, b, b["meta"]["model"] == primary)
    held = any(b["set"] != "authored" for b in blocks)
    ws = next((b["meta"].get("workspace") for b in blocks if b["meta"].get("workspace")), None)
    out.extend(["", "## Method", "",
                f"Pre-registered in [{protocol.rsplit('/', 1)[-1]}]({protocol.rsplit('/', 1)[-1]}), the protocol in "
                "force, before the first run on this setup; earlier protocols stay in `evals/` as history. Each run "
                "starts in "
                "a throwaway copy of `evals/workspace/`, a small fictional web-app repository" +
                (f" (workspace hash `{ws}`)" if ws else "") + ", made a git repository with one commit, with every "
                "skill of the pack in `.claude/skills/`, and "
                "runs `claude -p --output-format stream-json --setting-sources project --strict-mcp-config` with "
                "an empty MCP config and the default tool set, so the model sees this pack plus the skills built "
                "into Claude Code, and none of the user's own skills, settings or connectors. Any call that would "
                "need approval is denied. The runner reads the stream and stops the run at the model's first tool "
                "call that does something. The skill fired if that call is the `Skill` tool naming it. Calls that "
                f"only plan or look at files ({', '.join(f'`{t}`' for t in sorted(INERT))}, and a shell command made "
                "only of listing and reading commands such as `ls` or `find`) run first, in the project, because a "
                "model often reads the files a request mentions before it picks a skill; "
                f"{MAX_CALLS} calls at most. A run still looking after that (undecided) counts as not loaded, as does "
                "a run that answers without any tool call. A run that errors "
                "is never counted; run the tool again to retry it.", "",
                "Limits: " + ("the authored prompts were written by the pack's author and descriptions were tuned "
                              "against them; the held-out prompts were not tuned against, but a model wrote them, "
                              "not real users. " if held else
                              "the prompts are written by the pack's author, and descriptions were tuned against "
                              "them, so these are not held-out numbers. ") +
                "The workspace is one small web app, built by the pack's author; requests about other kinds of "
                "project were not measured. The project's folder name says it is an eval "
                "(`checked-skills-evals-<tag>/acme-shop`), and the runner's own global git settings (its user name "
                "among them) reach the session; both were fixed before the first run and left as they were. Looks "
                "may read the installed skills' files before the `Skill` call, and the runner records the tools "
                "used, not their paths. Runs that error or time out are retried, not counted, and not reported. "
                "They say nothing about other agents, or a session with many other skills installed, and nothing "
                "about the quality of the skill's work once loaded.", ""])
    return "\n".join(out)
