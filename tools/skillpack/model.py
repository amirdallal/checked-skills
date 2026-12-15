"""Load the pack: pack.json, every skills/<name>/ folder, its SKILL.md and skill.json, and its evals file.

Loading never raises on a bad skill. Problems are collected as (path, message) pairs so one run reports all of them.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

from . import frontmatter

SKILLS = "skills"
SHARED = "shared"
EVALS = "evals"
HELDOUT = "evals/heldout"  # prompts written by someone who never saw the descriptions; optional per skill
# Held-out sets, oldest first. Each was written blind and committed before it was measured; a newer set replaces a
# spent one as the headline and the older stays reported. Every held-out folder follows the same rules.
HELD_SETS = {"heldout": HELDOUT, "heldout-v2": "evals/heldout-v2", "heldout-v3": "evals/heldout-v3"}
EVAL_SETS = ("authored",) + tuple(HELD_SETS)  # authored: evals/<name>.json, which descriptions were tuned against
PACK = "pack.json"
SHARED_DIR = "_shared"  # inside a suite skill's references/, generated from shared/<suite>/


@dataclass
class Skill:
    name: str  # the folder name
    path: Path
    fields: dict = field(default_factory=dict)  # SKILL.md frontmatter
    body: str = ""
    body_line: int = 1
    meta: dict = field(default_factory=dict)  # skill.json
    evals: dict = None  # evals/<name>.json, None when missing or unreadable (already reported)
    held: dict = field(default_factory=dict)  # held-out set name -> its evals/<folder>/<name>.json, when present
    loaded: bool = False  # SKILL.md and skill.json both parsed

    @property
    def suite(self):
        return self.meta.get("suite")

    @property
    def is_member(self):
        return bool(self.suite)


@dataclass
class Pack:
    root: Path
    config: dict
    skills: list
    problems: list  # (relative path, message)

    def rel(self, p):
        return Path(p).resolve().relative_to(self.root.resolve()).as_posix()

    def by_name(self):
        return {s.name: s for s in self.skills}


def read_json(path, problems, rel):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        problems.append((rel, "file is missing"))
        return None
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        problems.append((rel, f"not valid JSON: {e}"))
        return None
    if not isinstance(data, dict):
        problems.append((rel, "must be a JSON object"))
        return None
    return data


def load_skill(folder, problems, rel):
    s = Skill(name=folder.name, path=folder)
    md = folder / "SKILL.md"
    if not md.is_file():
        problems.append((f"{rel}/SKILL.md", "file is missing"))
        return s
    try:
        s.fields, s.body, s.body_line = frontmatter.parse(md.read_text(encoding="utf-8"))
    except frontmatter.FrontmatterError as e:
        problems.append((f"{rel}/SKILL.md:{e.line}", str(e).split(": ", 1)[1]))
        return s
    except UnicodeDecodeError:
        problems.append((f"{rel}/SKILL.md", "not UTF-8 text"))
        return s
    meta = read_json(folder / "skill.json", problems, f"{rel}/skill.json")
    if meta is None:
        return s
    s.meta, s.loaded = meta, True
    return s


def load(root):
    root = Path(root)
    problems = []
    config = read_json(root / PACK, problems, PACK) or {}
    skills = []
    base = root / SKILLS
    if base.is_dir():
        for folder in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")):
            rel = f"{SKILLS}/{folder.name}"
            s = load_skill(folder, problems, rel)
            ev = root / EVALS / f"{folder.name}.json"
            s.evals = read_json(ev, problems, f"{EVALS}/{folder.name}.json")
            for name, rel_dir in HELD_SETS.items():
                held = root / rel_dir / f"{folder.name}.json"
                if held.exists():
                    s.held[name] = read_json(held, problems, f"{rel_dir}/{folder.name}.json")
            skills.append(s)
    return Pack(root=root, config=config, skills=skills, problems=problems)
