"""The saved runs, the cost budget and the RESULTS.md report behind tools/run_evals.py. Standard library only."""
import json, re, sys

from . import eval_report, model, spend, triggers, workspace

RUNS = "evals/runs.jsonl"
FAILED = "evals/failed-runs.jsonl"  # what failed runs cost: never verdicts, but paid for (spend.Budget)
RESULTS = "evals/RESULTS.md"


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
