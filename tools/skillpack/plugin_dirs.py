"""One self-contained plugin folder per plugin, under plugins/: what a plugin directory takes as one submission.

  plugins/<pack>-<plugin>/
    .claude-plugin/plugin.json   name, version, description, author, license, links
    .claude-plugin/icon.png      a byte copy of the pack's icon (pack.json "icon"), when it names one
    README.md                    what the plugin holds and where to get it (no commands: a plugin directory refuses them)
    LICENSE                      a copy of the pack's LICENSE (when the pack has one)
    skills/<name>/...            a byte copy of every file in skills/<name>/

skills/ stays the source: these folders are generated, and build_catalog.py --check fails when a copy differs from its
skill by one byte, or when a file is left over. Copies, not symlinks: a plugin directory refuses links, and a plugin
installs only its own folder, so nothing in it may point outside.

The marketplace entry keeps the short name (`engineering`), so `claude plugin install engineering@<pack>` still works;
plugin.json carries the pack-prefixed name (`<pack>-engineering`), which is unique enough for a public directory.
The version comes from pack.json (the suite's or the category's) and validate.py --base requires it to rise whenever
a skill in the plugin changes, because an installed plugin updates only when its version does.
"""
import json, struct
from pathlib import PurePosixPath

from .model import SHARED_DIR, SKILLS

OUT = "plugins"
MANIFEST = ".claude-plugin/plugin.json"
PRIVACY = "PRIVACY.md"  # the pack's privacy note, linked from every manifest when it exists
ICON = ".claude-plugin/icon.png"  # where a plugin directory looks for the listing icon
ICON_PX = (512, 2048)  # a plugin directory takes a square PNG this many pixels a side, under ICON_BYTES
ICON_BYTES = 2 * 1024 * 1024
PNG_SIG = b"\x89PNG\r\n\x1a\n"
SKIP_DIRS = {"__pycache__"}
SKIP_SUFFIXES = {".pyc"}


def folder(pack, plugin):
    return f"{OUT}/{pack.config.get('name', '')}-{plugin}"


def info(pack, plugin):
    """The plugin's pack.json entry: its suite, else its category."""
    suites, cats = pack.config.get("suites") or {}, pack.config.get("categories") or {}
    entry = suites.get(plugin) if isinstance(suites, dict) else None
    if not isinstance(entry, dict) and isinstance(cats, dict):
        entry = cats.get(plugin)
    return entry if isinstance(entry, dict) else {}


def skill_files(pack, name, generated):
    """Every file of skills/<name>/ as {path inside the skill: bytes}. A file the build also generates (a suite's
    shared copies) is taken from the build, so one run writes the skill and its plugin copy alike."""
    base = pack.root / SKILLS / name
    out = {}
    for p in sorted(base.rglob("*")):
        rel = p.relative_to(base)
        if not p.is_file() or SKIP_DIRS & set(rel.parts) or p.suffix in SKIP_SUFFIXES:
            continue
        if rel.parts[:2] == ("references", SHARED_DIR):
            continue  # build output: taken from `generated` below, so a removed shared file leaves no copy behind
        out[rel.as_posix()] = p.read_bytes()
    prefix = f"{SKILLS}/{name}/"
    for rel, text in generated.items():
        if rel.startswith(prefix):
            out[rel[len(prefix):]] = text.encode("utf-8")
    return out


def manifest(pack, plugin):
    c, entry = pack.config, info(pack, plugin)
    repo = str(c.get("repository", ""))
    data = {"name": f"{c.get('name', '')}-{plugin}",
            "displayName": f"{c.get('name', '')}: {entry.get('title', plugin)}",
            "version": str(entry.get("version", "")),
            "description": str(entry.get("description", "")),
            "author": {"name": str(c.get("owner", ""))},
            "homepage": f"https://github.com/{repo}",
            "repository": f"https://github.com/{repo}",
            "license": str(c.get("license", ""))}
    if (pack.root / PRIVACY).is_file():  # a plugin directory asks for the policy's address
        data["privacyPolicyUrl"] = f"https://github.com/{repo}/blob/main/{PRIVACY}"
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def readme(pack, plugin, skills, has_license):
    c, entry = pack.config, info(pack, plugin)
    repo, market = str(c.get("repository", "")), str(c.get("name", ""))
    lines = [f"# {c.get('name', '')}: {entry.get('title', plugin)}", "",
             "<!-- GENERATED from pack.json and each skill's skill.json. Do not edit by hand. -->", "",
             f"{entry.get('description', '')} This plugin is part of {market}, a pack of agent skills that each pass "
             "one contract checked in CI: what the skill needs, what it never does, where it came from, and evals "
             "that test when it loads.", "",
             f"## Skills ({len(skills)})", ""]
    lines += [f"- **{s.name}**: {s.meta['purpose']}" for s in skills]
    lines += ["", "## Where to find more", "",
              f"[The {market} repository](https://github.com/{repo}) says how to get this plugin and the others. It also "
              "holds the source, the tests and the evals.",
              "",
              "Each skill loads when a request matches its description. What each one needs and what it never does are "
              f"on [its page](https://github.com/{repo}/tree/main/docs/skills).",
              "",
              f"Licence: {c.get('license', '')}" + (" (see LICENSE)." if has_license else ".")]
    return "\n".join(lines) + "\n"


def icon_file(root, rel):
    """root/rel when rel is a plain relative path inside the pack and outside plugins/ (which the build owns and would
    delete it from), else None. plugins/ is matched as Windows and macOS would: any case, trailing dots or spaces."""
    if not isinstance(rel, str) or not rel or "\\" in rel or ":" in rel:
        return None
    p = PurePosixPath(rel)
    if p.is_absolute() or not p.parts or ".." in p.parts or p.parts[0].lower().rstrip(". ") == OUT:
        return None
    return root / rel


def icon_path(pack):
    """The pack's icon file named in pack.json, or None when it names none (or names a path outside the pack)."""
    return icon_file(pack.root, pack.config.get("icon"))


def check_icon(pack):
    """[(path, problem)] for pack.json's "icon": a square PNG of 512 to 2048 px, under 2 MB, inside the pack."""
    rel = pack.config.get("icon")
    if rel is None:
        return []
    p = icon_path(pack)
    if p is None:
        return [("pack.json", f"icon must be a path inside the pack, outside {OUT}/")]
    if not p.is_file():
        return [("pack.json", f"icon {rel!r} does not exist: run python tools/draw_icon.py")]
    data = p.read_bytes()
    if len(data) < 33 or not data.startswith(PNG_SIG) or data[12:16] != b"IHDR":  # signature + a whole IHDR chunk
        return [(rel, "the icon must be a PNG")]
    width, height = struct.unpack(">II", data[16:24])
    out = []
    if width != height or not ICON_PX[0] <= width <= ICON_PX[1]:
        out.append((rel, f"the icon must be square, {ICON_PX[0]} to {ICON_PX[1]} px a side (it is {width}x{height})"))
    if len(data) >= ICON_BYTES:
        out.append((rel, f"the icon must be under 2 MB (it is {len(data)} bytes)"))
    return out


def files(pack, groups, generated):
    """{relative path: str or bytes} for every plugin folder. `groups` maps a plugin name to its skills, sorted;
    `generated` is the rest of the build's output (the shared copies inside skills/)."""
    out = {}
    lic = pack.root / "LICENSE"
    icon = icon_path(pack)
    icon = icon.read_bytes() if icon and icon.is_file() else None
    for plugin, skills in groups.items():
        base = folder(pack, plugin)
        out[f"{base}/{MANIFEST}"] = manifest(pack, plugin)
        if icon is not None:
            out[f"{base}/{ICON}"] = icon
        out[f"{base}/README.md"] = readme(pack, plugin, skills, lic.is_file())
        if lic.is_file():
            out[f"{base}/LICENSE"] = lic.read_bytes()
        for s in skills:
            for rel, data in skill_files(pack, s.name, generated).items():
                out[f"{base}/{SKILLS}/{s.name}/{rel}"] = data
    return out
