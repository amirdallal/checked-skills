#!/usr/bin/env python3
"""Start a new skill from templates/skill/: the folder, its skill.json, its evals file, and the regenerated catalog.

  python tools/new_skill.py NAME --category CATEGORY --purpose "One line of what it does"
  python tools/new_skill.py webaudit-seo --category audit --purpose "..." --suite webaudit --role member

The new files hold 'TODO(skill)' markers; tools/validate.py fails until every one is replaced. Standard library only.
"""
import argparse, datetime, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skillpack import generate, model  # noqa: E402
from skillpack.checks_skill import NAME, RESERVED  # noqa: E402

TEMPLATES = Path("templates") / "skill"


def problems(a, config, root):
    cats, suites = config.get("categories", {}), config.get("suites", {})
    out = []
    if not NAME.match(a.name) or len(a.name) > 64 or any(r in a.name for r in RESERVED):
        out.append(f"name {a.name!r} must be 1-64 lowercase letters, digits and single hyphens, without "
                   f"{' or '.join(RESERVED)}")
    if a.category not in cats:
        out.append(f"category must be one of: {', '.join(sorted(cats))}")
    if not 10 <= len(a.purpose) <= 120 or "\n" in a.purpose:
        out.append("purpose must be one line of 10-120 characters")
    if bool(a.suite) != bool(a.role):
        out.append("--suite and --role go together")
    elif a.suite and a.suite not in suites:
        out.append(f"add suite {a.suite!r} to pack.json first")
    elif a.role == "master" and a.name != a.suite:
        out.append(f"the master of suite {a.suite!r} must be named {a.suite!r}")
    elif a.role == "member" and not a.name.startswith(a.suite + "-"):
        out.append(f"a member of suite {a.suite!r} must be named '{a.suite}-<member>'")
    if (root / model.SKILLS / a.name).exists() or (root / model.EVALS / f"{a.name}.json").exists():
        out.append(f"{a.name!r} already exists")
    return out


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name")
    ap.add_argument("--category", required=True)
    ap.add_argument("--purpose", required=True)
    ap.add_argument("--suite")
    ap.add_argument("--role", choices=("master", "member"))
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    root = Path(a.root)
    pack = model.load(root)
    errors = problems(a, pack.config, root)
    if errors:
        for e in errors:
            print(f"new_skill: {e}", file=sys.stderr)
        return 2
    tmpl, today = root / TEMPLATES, datetime.date.today().isoformat()
    md = (tmpl / "SKILL.md.template").read_text(encoding="utf-8")
    md = md.replace("{{name}}", a.name).replace("{{title}}", a.name.replace("-", " ").capitalize()) \
           .replace("{{license}}", str(pack.config.get("license", "MIT")))
    meta = json.loads((tmpl / "skill.json.template").read_text(encoding="utf-8"))
    meta.update(name=a.name, purpose=a.purpose, category=a.category)
    meta["provenance"]["checked"] = today
    meta["changelog"][0]["date"] = today
    if a.suite:
        meta = {**{k: meta[k] for k in ("name", "purpose", "category")}, "suite": a.suite, "role": a.role,
                **{k: v for k, v in meta.items() if k not in ("name", "purpose", "category")}}
    folder = root / model.SKILLS / a.name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(md, encoding="utf-8", newline="\n")
    (folder / "skill.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    evals = root / model.EVALS / f"{a.name}.json"
    evals.parent.mkdir(parents=True, exist_ok=True)
    evals.write_text((tmpl / "evals.json.template").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    generate.write(model.load(root))
    print(f"new_skill: created {folder.as_posix()}/ and {evals.as_posix()}.")
    print("Next: replace every TODO(skill), then run python tools/validate.py")
    return 0


if __name__ == "__main__":
    sys.exit(run())
