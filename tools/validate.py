#!/usr/bin/env python3
"""Check that every skill meets the pack's contract and that the generated files are current.

  python tools/validate.py                      the whole pack (what CI runs)
  python tools/validate.py --base origin/main   also require a version bump on every changed skill
  python tools/validate.py --skill PATH         one skill folder on its own, e.g. an installed copy

Prints one line per problem, 'path: message', and exits 1 if there is any. Lines that start 'warning:' (a held-out
prompt worded close to an earlier one, or saved trigger results hidden because a description changed) are for a person
to read and never fail the run; in a set whose protocol refuses near copies (held-out v3) that finding is a problem.
Standard library only.
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skillpack import checks_evals, checks_pack, checks_skill, map_data, model  # noqa: E402


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the pack's root folder (default: .)")
    ap.add_argument("--base", help="a git ref; every skill changed since it must have a new version")
    ap.add_argument("--skill", help="check this one skill folder alone, outside any pack")
    a = ap.parse_args(argv)
    if a.skill:
        folder = Path(a.skill).expanduser()  # PowerShell and cmd pass '~' on as typed
        problems = []
        s = model.load_skill(folder, problems, folder.name)
        if s.loaded:
            problems += checks_skill.check_skill(s, folder.name)
        label = f"skill {folder.name}"
    else:
        pack = model.load(Path(a.root))
        problems = checks_pack.check_pack(pack, base=a.base)
        label = f"{len(pack.skills)} skills"
        for path, msg in checks_evals.similar_prompts(pack):  # for a person to read; never fails the run
            if not path.startswith(checks_evals.STRICT_FOLDERS):  # there check_pack already made it a problem
                print(f"warning: {path}: {msg}")
        if map_data.measurement(pack)[1] == map_data.CHANGED:  # allowed (a measurement costs money), never silent
            print(f"warning: {map_data.RESULTS}: hidden on the skills map, the README's table of skills and the site. {map_data.CHANGED}")
    for path, msg in problems:
        print(f"{path}: {msg}")
    if problems:
        print(f"validate: {len(problems)} problem(s) in {label}", file=sys.stderr)
        return 1
    print(f"validate: ok ({label})")
    return 0


if __name__ == "__main__":
    sys.exit(run())
