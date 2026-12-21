#!/usr/bin/env python3
"""Turn a prompt set into cases for Claude Code's built-in `claude plugin eval`, and read the two trigger rates back.

  python tools/builtin_eval.py write --skill teardown --set heldout --out <new folder>
  python tools/builtin_eval.py write --plugin webaudit --set authored --out <new folder>
  python tools/builtin_eval.py rates <that folder> <aggregate-result.json>

`write` copies the generated plugin folder (plugins/<pack>-<plugin>/) to <new folder>/ and puts one case per prompt in
the copy's evals/. A should-trigger prompt becomes <skill>--<set>--load-NN, which passes when the Skill tool was
called with that skill; a should-not-trigger prompt becomes <skill>--<set>--quiet-NN, which passes when it was not.
<new folder>/cases.json lists every case, so `rates` can tell a complete result from a partial one. It calls no model
and never writes inside the pack.

`rates` prints how often each skill loaded when it should and when it should not. It gives no number when a case is
missing, a run failed or was stopped, or the result came from a two-arm run (use --ablation none).

This is not the harness behind evals/RESULTS.md (tools/run_evals.py is), so the rates are not comparable: see
evals/README.md. Exit codes: 0 done, 2 refused. Standard library only.
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skillpack import builtin_cases, builtin_rates, model  # noqa: E402


def write(a):
    pack = model.load(Path(a.root))
    names, folder = builtin_cases.pick(pack, a.skill, a.plugin)
    dest, cases = builtin_cases.write(pack, folder, names, a.set, Path(a.out), a.limit)
    print(f"builtin_eval: {len(cases)} case(s) for {len(names)} skill(s) in {dest}")


def rates(a):
    for line in builtin_rates.report(Path(a.folder), Path(a.result)):
        print(line)


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    w = sub.add_parser("write", help="copy a plugin outside the repository and add one case per prompt")
    which = w.add_mutually_exclusive_group(required=True)
    which.add_argument("--skill", help="one skill's prompts")
    which.add_argument("--plugin", help="every skill of one plugin (its short name, such as webaudit)")
    w.add_argument("--set", default="authored", choices=model.EVAL_SETS, help="the prompt set (default: authored)")
    w.add_argument("--out", required=True, help="a new or empty folder outside the pack")
    w.add_argument("--limit", type=int, help="only the first N prompts on each side of each skill")
    w.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="the pack's root folder")
    w.set_defaults(fn=write)
    r = sub.add_parser("rates", help="read the two rates from a finished run")
    r.add_argument("folder", help="the folder `write` made")
    r.add_argument("result", help="the run's aggregate-result.json")
    r.set_defaults(fn=rates)
    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except ValueError as e:
        print(f"builtin_eval: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(run())
