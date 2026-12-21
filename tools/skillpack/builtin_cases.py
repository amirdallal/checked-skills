"""Write a prompt set as cases for `claude plugin eval`: one folder per prompt, with a prompt.md and one grader.

The cases go into a copy of the plugin, never into plugins/ itself: that folder is what users install. The prompt is the
body of prompt.md, byte for byte, so nothing in it needs YAML quoting.
"""
import json, os, re, shutil
from pathlib import Path

from . import generate, plugin_dirs
from .model import EVALS

MANIFEST = "cases.json"  # beside the plugin copy, not in it: what `rates` expects a complete result to hold
LOAD, QUIET = "load", "quiet"
SIDES = ((LOAD, "should_trigger"), (QUIET, "should_not_trigger"))
NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")  # safe in a folder name and in the grader's pattern as it stands
# Enough for a loaded skill to finish its answer in an empty folder: a run that hits the limit counts as failed.
MAX_TURNS = 20
TOOLS = "Skill, Read, Glob, Grep"  # allowed without asking; the rest only read
BLOCKED = "Agent"  # a skill loaded inside a subagent might not be counted
REPO = Path(__file__).resolve().parents[2]  # the checkout this tool runs from, when --root names another pack


def pick(pack, skill, plugin):
    """(skill names, the plugin's folder under the pack) for one skill or one whole plugin."""
    base = pack.root / plugin_dirs.OUT
    if plugin:
        folder = pack.root / plugin_dirs.folder(pack, plugin)
        if not NAME_RE.fullmatch(plugin) or not folder.is_dir():
            raise ValueError(f"no plugin '{plugin}' in {plugin_dirs.OUT}/")
        return sorted(p.name for p in (folder / "skills").iterdir() if p.is_dir()), folder
    found = sorted(base.glob(f"*/skills/{skill}")) if NAME_RE.fullmatch(skill) else []
    if len(found) != 1:
        raise ValueError(f"skill '{skill}' is in {len(found)} plugin(s) under {plugin_dirs.OUT}/, expected one")
    return [skill], found[0].parent.parent


def prompts(pack, name, prompt_set):
    s = pack.by_name().get(name)
    data = s and (s.evals if prompt_set == "authored" else s.held.get(prompt_set))
    if not data:
        raise ValueError(f"{name} has no readable '{prompt_set}' prompts in {EVALS}/")
    for _, key in SIDES:
        side = data.get(key)
        if not isinstance(side, list) or not side or not all(isinstance(p, str) and p.strip() for p in side):
            raise ValueError(f"{name}: '{key}' in the '{prompt_set}' set must be a list of prompts")
    return data


def grader(plugin, skill, side):
    """The closing quote in the pattern keeps `webaudit` from matching a call to `webaudit-seo`."""
    limits = "min: 1\n" if side == LOAD else "min: 0\nmax: 0\n"
    pattern = rf'"skill"\s*:\s*"(?:{plugin}:)?{skill}"'
    return f"---\ntype: tool_used\ntool: Skill\ninput_match: '{pattern}'\n{limits}---\n"


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def check_dest(pack, out):
    out = out.resolve()
    for root in (pack.root.resolve(), REPO):
        # samefile too: on a disk that ignores case, a path spelled another way is still inside.
        inside = any(p.exists() and os.path.samefile(p, root) for p in (out, *out.parents))
        if inside or out.is_relative_to(root) or root.is_relative_to(out):
            raise ValueError(f"--out must be outside the pack ({root})")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"--out must be a new or empty folder: {out}")
    return out


def write(pack, folder, names, prompt_set, out, limit=None):
    """Copy the plugin to `out` and add the cases. Returns (the plugin copy, the case list)."""
    if limit is not None and limit < 1:
        raise ValueError("--limit must be 1 or more")
    rel = folder.relative_to(pack.root).as_posix()
    if any(str(p).startswith(f"{rel}/") for p, _ in generate.stale(pack)):
        raise ValueError(f"{rel}/ is out of date: run python tools/build_catalog.py first")
    out = check_dest(pack, out)
    sets = {name: prompts(pack, name, prompt_set) for name in names}  # read them all before writing anything
    plugin = json.loads((folder / plugin_dirs.MANIFEST).read_text(encoding="utf-8"))["name"]
    if not NAME_RE.fullmatch(plugin):
        raise ValueError(f"plugin name {plugin!r} is not lowercase words joined by hyphens")
    dest = out / folder.name
    try:
        return dest, fill(folder, dest, plugin, names, prompt_set, sets, limit)
    except OSError as e:  # leave nothing half-written: `out` was new or empty, so all of this is ours
        shutil.rmtree(dest, ignore_errors=True)
        (out / MANIFEST).unlink(missing_ok=True)
        raise ValueError(f"cannot write the cases: {e}")


def fill(folder, dest, plugin, names, prompt_set, sets, limit):
    shutil.copytree(folder, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    cases = []
    for name in names:
        for side, key in SIDES:
            for i, prompt in enumerate(sets[name][key][:limit], 1):
                case = f"{name}--{prompt_set}--{side}-{i:02d}"  # the set: no result can pass for another set's
                put(dest / "evals" / case / "prompt.md",
                    f"---\nmax_turns: {MAX_TURNS}\nallowed_tools: [{TOOLS}]\n"
                    f"disallowed_tools: [{BLOCKED}]\ntags: [{side}]\n---\n{prompt}")
                put(dest / "evals" / case / "graders" / f"{side}.md", grader(plugin, name, side))
                cases.append({"name": case, "skill": name, "side": side})
    put(dest.parent / MANIFEST, json.dumps({"plugin": plugin, "set": prompt_set, "cases": cases}, indent=2) + "\n")
    return cases
