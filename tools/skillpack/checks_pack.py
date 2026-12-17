"""Checks across the whole pack: pack.json, categories and suites, evals, overlapping descriptions, generated files,
and (against a git base) that every changed skill moved its version forward.
"""
import json, re, subprocess

from . import generate, plugin_dirs
from .checks_evals import check_evals
from .checks_meta import version_tuple
from .checks_skill import check_name, check_skill, interpreter_cache
from . import workspace
from .model import SHARED, SKILLS
from .triggers import MAX_CALLS

PACK_KEYS = ("name", "repository", "owner", "description", "license", "categories", "suites")
OPTIONAL_PACK_KEYS = ("internal_skills", "icon")  # internal_skills: test fixtures only; icon: plugin_dirs.check_icon
OVERLAP = 0.8
STOP = set("a an and the of to for in on with or by from it its is are be as at this that use when uses skill".split())


def check_config(pack, out):
    """Return True when pack.json has the shape the other checks and the generator rely on."""
    c = pack.config
    for k in PACK_KEYS:
        if k not in c:
            out.append(("pack.json", f"needs {k!r}"))
    for k in sorted(set(c) - set(PACK_KEYS) - set(OPTIONAL_PACK_KEYS)):
        out.append(("pack.json", f"unknown key {k!r}"))
    for k in ("name", "repository", "owner", "description", "license"):
        if k in c and not isinstance(c[k], str):
            out.append(("pack.json", f"{k} must be text"))
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(c.get("name", ""))) or c.get("name") in ("agent-skills", "anthropic-agent-skills"):
        out.append(("pack.json", "name must be lowercase letters, digits and hyphens, and not a reserved marketplace name"))
    cats, suites = c.get("categories"), c.get("suites")
    if not isinstance(cats, dict) or not cats or not isinstance(suites, dict):
        out.append(("pack.json", "categories must be a non-empty object and suites an object"))
        return False
    ok = True
    for cid, info in cats.items():
        check_name(cid, f"pack.json: {cid}", out)
        if not isinstance(info, dict) or not isinstance(info.get("title"), str) or not isinstance(info.get("description"), str) \
                or version_tuple(info.get("version")) is None:
            out.append(("pack.json", f"category {cid!r} needs a title, a description and a version (MAJOR.MINOR.PATCH): "
                                     "the version of its plugin"))
            ok = False
    for sid, info in suites.items():
        check_name(sid, f"pack.json: {sid}", out)
        if not isinstance(info, dict) or not isinstance(info.get("title"), str) or not isinstance(info.get("description"), str) \
                or version_tuple(info.get("version")) is None:
            out.append(("pack.json", f"suite {sid!r} needs a title, a description and a version (MAJOR.MINOR.PATCH)"))
            ok = False
    for sid in sorted(set(cats) & set(suites)):
        out.append(("pack.json", f"{sid!r} is both a category and a suite; plugin names must be unique"))
    shared = pack.root / SHARED
    if shared.is_dir():
        for d in sorted(p for p in shared.iterdir() if p.is_dir()):
            if d.name not in suites:
                out.append((f"{SHARED}/{d.name}", "shared files belong to a suite named in pack.json"))
            for f in sorted(d.rglob("*")):
                rel = f.relative_to(pack.root).as_posix()
                if f.is_file() and f.suffix not in generate.SHARED_TEXT:
                    out.append((rel, "shared files are .md or .txt"))
                elif f.is_file():
                    try:
                        f.read_text(encoding="utf-8")
                    except UnicodeDecodeError:
                        out.append((rel, "not UTF-8 text"))
                        ok = False
    return ok


def check_membership(pack, out):
    cats, suites = pack.config.get("categories", {}), pack.config.get("suites", {})
    by_suite = {}
    for s in pack.skills:
        if not s.loaded:
            continue
        rel = f"{SKILLS}/{s.name}/skill.json"
        meta = s.fields.get("metadata")
        if isinstance(meta, dict) and "internal" in meta and not pack.config.get("internal_skills"):
            out.append((f"{SKILLS}/{s.name}/SKILL.md", "metadata.internal hides the skill from installers; "
                                                         "only test fixtures may set it"))
        cat = s.meta.get("category")
        if not isinstance(cat, str) or cat not in cats:
            out.append((rel, f"category {cat!r} is not one of: {', '.join(sorted(cats))}"))
        sid = s.meta.get("suite")
        if isinstance(sid, str):
            if sid not in suites:
                out.append((rel, f"suite {sid!r} is not named in pack.json"))
            by_suite.setdefault(sid, []).append(s)
        elif s.name in suites:
            out.append((rel, f"{s.name!r} is a suite name, so this skill must be that suite's master"))
    for sid, members in sorted(by_suite.items()):
        if not any(m.meta.get("role") == "master" and m.name == sid for m in members):
            out.append((f"{SKILLS}/", f"suite {sid!r} has members but no master skill named {sid!r}"))
        check_overlap(members, out)


def words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2}


def check_overlap(skills, out):
    """Two descriptions in one suite that share most of their words will trigger for each other's requests."""
    def desc(s):
        d = s.fields.get("description")
        return d if isinstance(d, str) else ""
    for i, a in enumerate(skills):
        for b in skills[i + 1:]:
            wa, wb = words(desc(a)), words(desc(b))
            if wa and wb and len(wa & wb) / len(wa | wb) > OVERLAP:
                out.append((f"{SKILLS}/{b.name}/SKILL.md", f"description overlaps {a.name!r} by more than "
                            f"{int(OVERLAP * 100)}%: say what makes each one the right choice"))


def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args], capture_output=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, r.stdout


def check_committed_caches(pack, out):
    """What ships is the git tree. A committed interpreter cache would go out in every install, so it is refused here;
    an untracked one in the working tree is ignored (checks_skill.interpreter_cache). Outside git, nothing to check."""
    code, listed = git(pack.root, "ls-files", "-z", "--", SKILLS)
    if code:
        return
    for rel in sorted(p for p in listed.split("\0") if p):
        if interpreter_cache(tuple(rel.split("/"))):
            out.append((rel, "is a Python bytecode cache committed to git; remove it (git rm --cached)"))


def check_bumps(pack, base, out):
    """Every skill that exists on `base` and whose folder changed since must carry a higher version."""
    # --no-renames: a file moved from one skill to another changes both (with renames on, only the destination shows)
    code, diff = git(pack.root, "diff", "-z", "--name-only", "--no-renames", "--relative", base, "--", SKILLS)
    if code:
        out.append(("git", f"cannot diff against {base!r}"))
        return
    _, untracked = git(pack.root, "ls-files", "-z", "--others", "--exclude-standard", "--", SKILLS)
    paths = (diff + "\0" + untracked).split("\0")
    changed = {p.split("/")[1] for p in paths if p.count("/") >= 2 and p.startswith(SKILLS + "/")}
    for name in sorted(changed):
        s = pack.by_name().get(name)
        code, old = git(pack.root, "show", f"{base}:./{SKILLS}/{name}/skill.json")
        if code or not s or not s.loaded:
            continue  # a new or removed skill
        try:
            old_version = json.loads(old).get("version")
        except (json.JSONDecodeError, AttributeError):
            continue
        new, was = version_tuple(s.meta.get("version")), version_tuple(old_version)
        if new is not None and was is not None and new <= was:
            out.append((f"{SKILLS}/{name}/skill.json", f"the skill changed since {base}: its version must go above "
                                                         f"{old_version}, with a changelog entry"))
    check_plugin_bumps(pack, base, changed, out)


def plugin_entries(config):
    """{plugin name: its pack.json entry}: categories, then suites, so a suite's entry wins a (refused) clash."""
    out = {}
    for key in ("categories", "suites"):
        entries = config.get(key) if isinstance(config, dict) else None
        for name, info in (entries.items() if isinstance(entries, dict) else ()):
            if isinstance(info, dict):
                out[name] = info
    return out


def shipped_text_changed(pack, base, now, was):
    """Plugins whose generated plugin.json or README change without a skill changing: a new title or description in
    pack.json, or (for every plugin) a new LICENSE or pack name, owner or repository."""
    def strip(entry):
        return {k: v for k, v in (entry or {}).items() if k != "version"}
    out = {p for p in now if p in was and strip(now[p]) != strip(was[p])}
    code, diff = git(pack.root, "diff", "--name-only", base, "--", "LICENSE")
    _, old_pack = git(pack.root, "show", f"{base}:./pack.json")
    try:
        old_cfg = json.loads(old_pack)
    except json.JSONDecodeError:
        old_cfg = {}
    if (not code and diff.strip()) or any(pack.config.get(k) != old_cfg.get(k)
                                          for k in ("name", "owner", "repository", "license")):
        out |= set(now)
    return out


def check_plugin_bumps(pack, base, changed, out):
    """A plugin whose skills changed, or that gained or lost a skill, must carry a higher version than on `base`:
    an installed plugin updates only when its version rises. A plugin with no version on `base` is new: no check."""
    code, old_pack = git(pack.root, "show", f"{base}:./pack.json")
    try:
        was_entries = plugin_entries(json.loads(old_pack)) if not code else {}
    except json.JSONDecodeError:
        was_entries = {}
    now_entries = plugin_entries(pack.config)
    plugin_of = {}
    for s in pack.skills:
        if s.loaded:
            plugin_of[s.name] = s.meta.get("suite") or s.meta.get("category")
    touched = set()
    for name in changed:
        code, old = git(pack.root, "show", f"{base}:./{SKILLS}/{name}/skill.json")
        if not code:
            try:
                old_meta = json.loads(old)
                touched.add(old_meta.get("suite") or old_meta.get("category"))  # a skill that left its plugin
            except (json.JSONDecodeError, AttributeError):
                pass
        if name in plugin_of:
            touched.add(plugin_of[name])
    touched |= shipped_text_changed(pack, base, now_entries, was_entries)
    for plugin in sorted(p for p in touched if isinstance(p, str)):
        old_version = (was_entries.get(plugin) or {}).get("version")
        new, was = version_tuple((now_entries.get(plugin) or {}).get("version")), version_tuple(old_version)
        if new is not None and was is not None and new <= was:
            out.append(("pack.json", f"plugin {plugin!r} changed since {base}: its version must go above "
                                     f"{old_version}"))


def check_pack(pack, base=None):
    out = list(pack.problems)
    config_ok = check_config(pack, out)
    out += plugin_dirs.check_icon(pack)
    for s in pack.skills:
        if s.loaded:
            out += check_skill(s, f"{SKILLS}/{s.name}")
    if config_ok:
        check_membership(pack, out)
    check_evals(pack, out)
    workspace.check(pack.root, MAX_CALLS, out)
    if base:
        check_bumps(pack, base, out)
    check_committed_caches(pack, out)
    if out:
        out.append(("generated files", "not checked until the problems above are fixed"))
    else:
        for rel, why in generate.stale(pack):
            out.append((rel, f"generated file {why}: run {generate.BUILD_CMD} and commit the result"))
    return out
