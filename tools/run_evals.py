#!/usr/bin/env python3
"""Run the trigger evals on a model: does each skill load for its should-trigger prompts, and only for those?

  python tools/run_evals.py --dry-run               how many runs are owed, and whether RESULTS.md is current
  python tools/run_evals.py                         every skill, model haiku, 3 runs per prompt
  python tools/run_evals.py --skill teardown        one skill's prompts (repeat --skill for more)
  python tools/run_evals.py --set heldout-v3        only the held-out prompts in evals/heldout-v3/ (the headline)
  python tools/run_evals.py --report                rewrite evals/RESULTS.md from the saved runs, no model calls

Each run starts in a copy of the fictional project in evals/workspace/ (the protocol in force: the highest
evals/PROTOCOL-v<n>.md, else evals/PROTOCOL.md). Needs the Claude Code CLI
(`claude`) signed in; every run is a model call you pay for. Never part of CI. Runs are saved in evals/runs.jsonl,
keyed by prompt, model, CLI version, run number, the judging rules, the workspace and the hash of every skill's
description: a run is never repeated, and any of those changing makes the old runs stale. No run starts that could
take the measurement's spend past the cost cap (--cost-cap, by default the figure in the protocol in force; failed runs
count, and their cost is kept in evals/failed-runs.jsonl, see tools/skillpack/spend.py). Exit 0 when every skill
(and, on a whole-pack run, the pack) passes the bars in tools/skillpack/triggers.py, 1 when one does not, 2 when runs
failed or are missing. Standard library only.
"""
import argparse, concurrent.futures as cf, datetime, hashlib, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skillpack import eval_report, headless, model, spend, triggers, workspace  # noqa: E402

RUNS = "evals/runs.jsonl"
FAILED = "evals/failed-runs.jsonl"  # what failed runs cost: never verdicts, but paid for (spend.Budget)
RESULTS = "evals/RESULTS.md"


def claude_cmd(spec):
    if spec.endswith(".py"):
        return [sys.executable, spec]  # a stand-in CLI, used by the tests
    found = shutil.which(spec)
    if not found:
        raise SystemExit(f"run_evals: '{spec}' not found; install Claude Code or pass --claude")
    return [found]


def cli_version(cmd):
    r = subprocess.run(cmd + ["--version"], capture_output=True, encoding="utf-8", errors="replace")
    return (r.stdout.strip().split() or ["unknown"])[0]


def sandbox(pack):
    """A copy of evals/workspace/ made a git repository, with every pack skill in .claude/skills/; one fixed path per
    checkout, for prompt caching."""
    tag = hashlib.sha256(str(pack.root.resolve()).encode("utf-8")).hexdigest()[:8]
    try:
        base = workspace.claim_sandbox(Path(tempfile.gettempdir()) / f"checked-skills-evals-{tag}")
        root = base / "acme-shop"
        workspace.build(pack.root, root, pack.skills)
    except ValueError as e:
        raise SystemExit(f"run_evals: {e}")
    headless.prepare(root)
    return root


def load_runs(root, name=RUNS):
    path = root / name
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def results_hash(root):
    path = root / RESULTS
    m = re.search(r"descriptions hash `([0-9a-f]+)`", path.read_text(encoding="utf-8")) if path.exists() else None
    return m.group(1) if m else None


def meta_of(used, cli, samples):
    tokens = {}
    for r in used:
        for k, v in r["tokens"].items():
            tokens[k] = tokens.get(k, 0) + v
    return {"model": ", ".join(sorted({r.get("model_id") or r["model"] for r in used})), "cli": cli,
            "samples": samples, "runs": len(used), "tokens": tokens,
            "dates": (min(r["date"] for r in used), max(r["date"] for r in used)),
            "looked": sum(1 for r in used if r["verdict"].get("after")),
            "undecided": sum(1 for r in used if r["verdict"]["outcome"] == "undecided"),
            "answered": sum(1 for r in used if r["verdict"]["outcome"] == "none"),
            "workspace": next(iter({r.get("workspace") for r in used}), None)}


def write_report(root, pack, records, model_alias, cli, catalog, samples, sets, ws):
    """Score every set for this model. RESULTS.md is rewritten only when each of `sets` is complete; it then holds
    every set, of every model, whose runs under the current descriptions are complete.
    Returns ({set: (rows, pack)} for `sets`, runs missing across `sets`, whether RESULTS.md was written)."""
    def keyf(m, c):
        return lambda p, n: triggers.run_key(p, m, c, catalog, n, ws)

    mine = {w: triggers.score(pack.skills, records, keyf(model_alias, cli), samples, w) for w in model.EVAL_SETS}
    missing = sum(mine[w][2] for w in sets)
    out = {w: mine[w][:2] for w in sets}
    if missing or not any(mine[w][3] for w in sets):
        return out, missing, False
    # The newest held-out set is the headline: a report without it would lead with a spent or tuned-against number.
    headline = next((w for w in reversed(model.EVAL_SETS) if mine[w][0]), None)
    if headline and (mine[headline][2] or not mine[headline][3]):
        print(f"run_evals: {headline} prompts are not measured for {model_alias}; {RESULTS} not rewritten "
              f"(run --set {headline})", file=sys.stderr)
        return out, missing, False
    blocks, used = [], set()
    # Other models under the same descriptions and this CLI version; runs on an older CLI are never reported.
    combos = sorted({(r["model"], r["cli"]) for r in records if r["catalog"] == catalog and r["cli"] == cli
                     and r.get("workspace") == ws}
                    | {(model_alias, cli)})
    for m, c in combos:
        for w in model.EVAL_SETS:
            rows, summary, miss, u = mine[w] if (m, c) == (model_alias, cli) else \
                triggers.score(pack.skills, records, keyf(m, c), samples, w)
            if miss or not u:
                continue
            blocks.append({"set": w, "rows": rows, "pack": summary, "meta": meta_of(u, c, samples)})
            used |= {r["run"] for r in u}
    primary = meta_of(next(mine[w][3] for w in sets if mine[w][3]), cli, samples)["model"]
    (root / RESULTS).write_text(eval_report.render(blocks, catalog, primary, workspace.current_protocol(root)), encoding="utf-8", newline="\n")
    # Runs under older descriptions, judging rules or workspace can never count again; keep the ones reported and any
    # other run under these (another model's, or a set not yet complete).
    rules = triggers.rules_hash()
    kept = [r for r in records if r["run"] in used
            or (r["catalog"] == catalog and r.get("rules") == rules and r["cli"] == cli and r.get("workspace") == ws)]
    (root / RUNS).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8",
                             newline="\n")
    return out, missing, True


def make_budget(root, a, records, catalog, cli, ws):
    """The cap and what this measurement (same model, CLI, descriptions, rules, workspace) already spent; None when
    there is no cap or no price for the model."""
    cap = a.cost_cap if a.cost_cap is not None else spend.protocol_cap(root)
    prices = spend.price(a.model)
    if cap is None or prices is None:
        return None
    same = {"model": a.model, "cli": cli, "catalog": catalog, "rules": triggers.rules_hash(), "workspace": ws}
    saved = [r for r in records if all(r.get(k) == v for k, v in same.items())]
    failed = [r["dollars"] for r in load_runs(root, FAILED) if all(r.get(k) == v for k, v in same.items())]
    return spend.Budget(cap, prices, saved, failed)


def run_all(root, pack, owed, cmd, a, cli, catalog, records, ws, budget):
    """Start the owed runs, at most --jobs at a time, and save each verdict as it arrives. No run starts that could
    take the spend past the cap (spend.Budget). Returns (failed, runs not started). Ctrl-C stops everything."""
    cwd = sandbox(pack)
    names = [s.name for s in pack.skills]
    failed, done, todo, running = 0, 0, list(owed), {}
    ex = cf.ThreadPoolExecutor(a.jobs)
    try:
        with (root / RUNS).open("a", encoding="utf-8", newline="\n") as log:
            while todo or running:
                while todo and len(running) < a.jobs and budget.can_start(len(running)):
                    k, p, n = todo.pop(0)
                    running[ex.submit(headless.run, cmd, cwd, p, a.model, names, a.timeout)] = (k, p, n)
                if not running:
                    break  # the cap: nothing in flight, and the next run could pass it
                finished, _ = cf.wait(running, return_when=cf.FIRST_COMPLETED)
                for f in finished:
                    key, prompt, n = running.pop(f)
                    verdict, tokens, model_id = f.result()
                    dollars = budget.add(tokens, failed=verdict["outcome"] == "error")  # a failed run is paid for too
                    done += 1
                    same = {"model": a.model, "cli": cli, "catalog": catalog, "rules": triggers.rules_hash(),
                            "workspace": ws, "date": datetime.date.today().isoformat()}
                    if verdict["outcome"] == "error":
                        failed += 1
                        print(f"  error ({verdict['error']}): {prompt[:70]}", file=sys.stderr)
                        with (root / FAILED).open("a", encoding="utf-8", newline="\n") as fl:  # not a verdict
                            fl.write(json.dumps({**same, "run": key, "dollars": round(dollars, 6)}) + "\n")
                        continue
                    rec = {"run": key, "prompt": prompt, "sample": n, "model": a.model, "model_id": model_id,
                           "cli": cli, "catalog": catalog, "rules": same["rules"], "workspace": ws,
                           "verdict": verdict, "tokens": tokens, "date": same["date"]}
                    log.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    log.flush()
                    records.append(rec)
                    if done % 25 == 0:
                        print(f"  {done}/{len(owed)} runs, ${budget.spent:.2f} spent", flush=True)
    except KeyboardInterrupt:
        ex.shutdown(wait=False, cancel_futures=True)
        headless.stop_all()
        raise SystemExit("run_evals: stopped; finished runs are saved")
    ex.shutdown()
    if not workspace.remove_sandbox(cwd.parent):
        print(f"run_evals: left {cwd.parent} in place: the runner did not make it, so it is not deleted",
              file=sys.stderr)
    if todo:
        print(f"run_evals: stopped at the cost cap: ${budget.spent:.2f} spent (${budget.failed:.2f} on failed runs) "
              f"of ${budget.cap:.2f}; {len(todo)} run(s) not started", file=sys.stderr)
    return failed, len(todo)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the pack's root folder (default: .)")
    ap.add_argument("--skill", action="append", help="only this skill's prompts (repeatable)")
    ap.add_argument("--model", default="haiku", help="model alias or id passed to claude (default: haiku)")
    ap.add_argument("--samples", type=int, default=3, help="runs per prompt; the majority decides (default: 3)")
    ap.add_argument("--jobs", type=int, default=4, help="runs at once (default: 4)")
    ap.add_argument("--timeout", type=int, default=180, help="seconds before a run counts as failed (default: 180)")
    ap.add_argument("--claude", default="claude", help="the Claude Code CLI to run (default: claude)")
    ap.add_argument("--cost-cap", type=float, help="dollars this measurement may spend, saved and failed runs "
                    "included; no run starts while the costliest run so far, reserved for it and every run in flight, "
                    "would pass it (default: the figure in the protocol in force, evals/PROTOCOL-v<n>.md)")
    ap.add_argument("--dry-run", action="store_true", help="count the runs owed and stop")
    ap.add_argument("--report", action="store_true", help="only rewrite evals/RESULTS.md from saved runs")
    ap.add_argument("--set", choices=("all",) + model.EVAL_SETS, default="all",
                    help="which prompts: authored (evals/<skill>.json), heldout (evals/heldout/), heldout-v2 "
                         "(evals/heldout-v2/), heldout-v3 (evals/heldout-v3/) or all (default)")
    a = ap.parse_args(argv)
    root = Path(a.root)
    pack = model.load(root)
    if pack.problems:
        raise SystemExit("run_evals: the pack does not load; run python tools/validate.py first")
    if not workspace.files(root):
        raise SystemExit(f"run_evals: {workspace.WORKSPACE}/ is missing or empty; the runs need a project to start in")
    ws = workspace.fixture_hash(root)
    catalog = triggers.catalog_hash(pack.skills)
    cmd = claude_cmd(a.claude)
    cli = cli_version(cmd)

    def key(prompt, n):
        return triggers.run_key(prompt, a.model, cli, catalog, n, ws)

    records = load_runs(root)
    done = {r["run"] for r in records}
    chosen = [s for s in pack.skills if not a.skill or s.name in a.skill]
    if a.skill and len(chosen) != len(set(a.skill)):
        raise SystemExit(f"run_evals: no such skill in {sorted(set(a.skill) - {s.name for s in chosen})}")
    sets = model.EVAL_SETS if a.set == "all" else (a.set,)
    owed, seen = [], set()
    for s in chosen:
        for w in sets:
            p = triggers.prompts(s, w)
            for prompt in p.get("should_trigger", []) + p.get("should_not_trigger", []):
                for n in range(a.samples):
                    k = key(prompt, n)
                    if k not in done and k not in seen:
                        seen.add(k)
                        owed.append((k, prompt, n))
    print(f"run_evals: {len(owed)} run(s) owed for {len(chosen)} skill(s), {' and '.join(sets)} prompts, "
          f"model {a.model}, Claude Code {cli}")
    budget = make_budget(root, a, records, catalog, cli, ws)
    if a.dry_run:
        current = results_hash(root) == catalog
        print(f"run_evals: {RESULTS} {'matches' if current else 'does not match'} the current descriptions")
        if budget:
            print(f"run_evals: ${budget.spent:.2f} of the ${budget.cap:.2f} cost cap already spent on this measurement")
        return 0
    failed, not_started = 0, 0
    if owed and not a.report:
        if not budget:
            raise SystemExit("run_evals: no cost cap: state one in the protocol (\"spend passes $<n>\") or pass "
                             f"--cost-cap, and make sure tools/skillpack/spend.py has prices for {a.model!r}")
        failed, not_started = run_all(root, pack, owed, cmd, a, cli, catalog, records, ws, budget)
    scored, missing, written = write_report(root, pack, records, a.model, cli, catalog, a.samples, sets, ws)
    names = {s.name for s in chosen}
    mine, packs_pass = [], True
    for w, (rows, summary) in scored.items():
        if not rows:
            continue  # no skill has prompts in this set
        print(f"run_evals: {w} prompts")
        for r in rows:
            if r["skill"] in names:
                mine.append(r)
                print(f"  {r['skill']}: should {triggers.pct(r['recall'])}, should not {triggers.pct(r['false'])}"
                      f"{'' if r['pass'] else '  <- below the bar' if r['complete'] else '  (incomplete)'}")
        if not missing:
            print(f"run_evals: {w} pack should {triggers.pct(summary['recall'])}, should not "
                  f"{triggers.pct(summary['false'])}")
        packs_pass = packs_pass and summary["pass"]
    if not mine:
        print(f"run_evals: the chosen skills have no {' or '.join(sets)} prompts; nothing measured, {RESULTS} "
              "not rewritten", file=sys.stderr)
        return 2
    if missing:
        print(f"run_evals: {missing} run(s) missing across the pack; {RESULTS} not rewritten")
    elif written:
        print(f"run_evals: wrote {RESULTS}")
    if not_started:
        return 2
    if failed or not all(r["complete"] for r in mine):
        print(f"run_evals: {failed} run(s) failed, {sum(not r['complete'] for r in mine)} skill(s) incomplete; "
              "run again to finish", file=sys.stderr)
        return 2
    return 0 if all(r["pass"] for r in mine) and (a.skill or packs_pass) else 1


if __name__ == "__main__":
    sys.exit(main())
