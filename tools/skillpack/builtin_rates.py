"""Read the two trigger rates from a `claude plugin eval` result for cases written by builtin_cases.py.

The command scores each case but has no pooled rate and no view by tag, so the rates are counted here, run by run, from
the one grader each case has. Anything that is not a clean verdict for every expected case is refused: a missing case
or a failed run would otherwise read as "stayed quiet" or "did not load".
"""
import json
from pathlib import Path

from .builtin_cases import LOAD, MANIFEST, QUIET

SCHEMA = 1


def read(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"cannot read {path}: {e}")
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    return data


def verdicts(case, side):
    """One True (the skill loaded) or False per run of this case. Raises unless every run gave a verdict."""
    name, arms = case["name"], case["arms"]
    if arms.get("without"):
        raise ValueError(f"{name} has a no-plugin arm: run with --ablation none")
    if not arms.get("with"):
        raise ValueError(f"{name} has no runs")
    out = []
    for n, run in enumerate(arms["with"], 1):
        where = f"{name} run {n}"
        if run.get("error"):
            raise ValueError(f"{where} failed: {run['error']}")
        if run.get("aborted"):
            raise ValueError(f"{where} was aborted")
        graders = run["graders"]
        if [g["name"] for g in graders] != [side] or graders[0]["scored"] is not True:
            raise ValueError(f"{where} was not scored by exactly the one '{side}' grader")
        passed = graders[0]["passed"]
        if not isinstance(passed, bool) or run["score"] != int(passed):
            raise ValueError(f"{where}: score {run['score']!r} does not match its grader")
        out.append(passed if side == LOAD else not passed)
    return out


def count(manifest, result):
    """{skill: {side: [verdicts]}} for a complete result, in the manifest's order."""
    if result.get("schemaVersion") != SCHEMA:
        raise ValueError(f"result schemaVersion is {result.get('schemaVersion')!r}, this tool reads {SCHEMA}")
    if result.get("partial"):
        raise ValueError(f"the run is partial ({result.get('partialReason', 'no reason given')})")
    expected = {c["name"]: c for c in manifest["cases"]}
    names = [c["name"] for c in result["cases"]]
    if not expected or sorted(names) != sorted(expected):
        missing = sorted(set(expected) - set(names))
        extra = sorted(set(names) - set(expected))
        raise ValueError(f"the result does not hold exactly the cases in {MANIFEST}: "
                         f"missing {missing}, unexpected {extra}, {len(names)} in all")
    got = {c["name"]: verdicts(c, expected[c["name"]]["side"]) for c in result["cases"]}
    if len({len(v) for v in got.values()}) != 1:
        raise ValueError("the cases do not all have the same number of runs")
    table = {}
    for name, c in expected.items():
        table.setdefault(c["skill"], {LOAD: [], QUIET: []})[c["side"]] += got[name]
    return table


def rate(hits):
    return f"{sum(hits)}/{len(hits)} ({sum(hits) / len(hits):.1%})"


def report(folder, result_path):
    """The lines to print. Raises ValueError, and so prints no rate, when the result is not complete and clean."""
    manifest, result = read(folder / MANIFEST), read(result_path)
    try:
        table = count(manifest, result)
        rows = list(table.items())
        if len(rows) > 1:
            rows.append(("all", {s: [v for t in table.values() for v in t[s]] for s in (LOAD, QUIET)}))
        runs = len(result["cases"][0]["arms"]["with"])
        head = (f"{manifest['plugin']}, {manifest['set']} prompts, {runs} run(s) each, "
                f"model {result['suite'].get('modelOverride') or 'default'}, Claude Code {result['claudeVersion']}")
        lines = [f"{name}: loaded when it should {rate(t[LOAD])}, loaded when it should not {rate(t[QUIET])}"
                 for name, t in rows]
        return [head, *lines, f"cost ${result['costUsd']:.2f} (list-price estimate)"]
    except (KeyError, TypeError, AttributeError, IndexError, ZeroDivisionError) as e:
        raise ValueError(f"the result or {MANIFEST} is not in the expected form ({type(e).__name__}: {e})")
