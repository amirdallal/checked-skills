#!/usr/bin/env python3
"""Regenerate everything that comes from the skills' metadata.

  python tools/build_catalog.py           write CATALOG.md, .claude-plugin/marketplace.json, one self-contained
                                          folder per plugin under plugins/ (byte copies of its skills), docs/skills/*.md
                                          and each suite skill's references/_shared/ copies, the skills map
                                          (.github/skills-map-*.svg, and README.md between its markers), the
                                          marketplace page (site/: the same data, searchable), and the map's
                                          PNG fallback when rsvg-convert is on PATH
  python tools/build_catalog.py --check   write nothing; exit 1 if any of those files is out of date (the PNG
                                          is not compared: CI cannot render it)

Standard library only. tools/validate.py runs the same --check as part of the contract.
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skillpack import generate, map_readme, model  # noqa: E402


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".", help="the pack's root folder (default: .)")
    ap.add_argument("--check", action="store_true", help="report stale files instead of writing them")
    a = ap.parse_args(argv)
    pack = model.load(Path(a.root))
    if a.check:
        stale = generate.stale(pack)
        for rel, why in stale:
            print(f"{rel}: {why}")
        print(f"build_catalog: {len(stale)} stale file(s)" if stale else "build_catalog: up to date",
              file=sys.stderr if stale else sys.stdout)
        if map_readme.shows_map(pack.root) and not map_readme.png_current(pack.root):
            print(f"build_catalog: warning: {map_readme.OUT}/{map_readme.PNG} was not rendered from the current "
                  "map: run this tool where rsvg-convert exists (not checked: CI cannot render it)")
        return 1 if stale else 0
    for p in pack.problems:
        print(f"build_catalog: skipping a skill that does not load: {p[0]}: {p[1]}", file=sys.stderr)
    for rel, why in map_readme.problems(pack):
        print(f"build_catalog: {rel}: {why}", file=sys.stderr)
        return 1
    changed = generate.write(pack)
    if map_readme.shows_map(pack.root) and not map_readme.png_current(pack.root):
        print(map_readme.render_png(pack.root))
    for line in changed:
        print(line)
    print(f"build_catalog: {len(changed)} file(s) changed, {len(pack.skills)} skills")
    return 0


if __name__ == "__main__":
    sys.exit(run())
