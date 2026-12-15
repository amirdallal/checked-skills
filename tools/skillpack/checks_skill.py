"""The contract one skill folder must meet on its own. These checks need nothing outside the folder, so they also run
on a single installed copy (`validate.py --skill <folder>`), which is how "works without its siblings" is proven.
"""
import ast, re, sys

from .checks_meta import check_meta, section, sections
from .model import SHARED_DIR

ALLOWED_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RESERVED = ("claude", "anthropic")
TOP_LEVEL = {"SKILL.md", "skill.json", "LICENSE", "LICENSE.txt", "NOTICE", "references", "scripts", "assets", "examples"}
MAX_LINES, MAX_BYTES, MAX_FOLDER = 500, 20_000, 2_000_000
DESC_MIN, DESC_MAX = 60, 1024
FIRST_PERSON = re.compile(r"\b(?:I(?![/\w'])|I'm|I'll|I've|me|my|we|our|us)\b(?!/)")
QUOTED = re.compile(r"`[^`]*`|\"[^\"]*\"|“[^”]*”|‘[^’]*’|(?<!\w)'[^']*'(?!\w)")
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_LINK = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?([^\s>]+)>?", re.M)
HTML_LINK = re.compile(r"\b(?:src|href)\s*=\s*[\"']([^\"']+)[\"']", re.I)
CODE_SPAN = re.compile(r"`([^`\n]+)`")
CODE_PATH = re.compile(r"(?<![\w./-])((?:references|scripts|assets|examples)/[\w./-]*[\w])")
ABSOLUTE = re.compile(r"(?<![\w/:.])(?:[A-Za-z]:[\\/][\w$]|/Users/[\w.-]+|/home/[\w.-]+)")
TEXT_SUFFIX = {".md", ".txt", ".json", ".py", ".yaml", ".yml", ".csv", ".html", ".svg"}
REQUIRED_HEADINGS = ("What it needs", "What it never does")
TODO = "TODO(skill)"
CACHE_DIR, CACHE_SUFFIXES = "__pycache__", (".pyc", ".pyo")


def check_name(name, where, out):
    if not NAME.match(name) or len(name) > 64:
        out.append((where, f"name {name!r} must be 1-64 lowercase letters, digits and single hyphens"))
    hit = [r for r in RESERVED if r in name]
    if hit:
        out.append((where, f"name {name!r} contains a reserved word ({', '.join(hit)})"))


def check_frontmatter(s, rel, out):
    f = s.fields
    for key in sorted(set(f) - ALLOWED_FIELDS):
        out.append((rel, f"frontmatter key {key!r} is not in the Agent Skills spec (allowed: {', '.join(sorted(ALLOWED_FIELDS))})"))
    name, desc = f.get("name"), f.get("description")
    if not isinstance(name, str):
        out.append((rel, "frontmatter needs a name"))
    else:
        check_name(name, rel, out)
        if name != s.name:
            out.append((rel, f"name {name!r} must equal the folder name {s.name!r}"))
    if not isinstance(desc, str):
        out.append((rel, "frontmatter needs a description"))
    else:
        check_description(desc, rel, out)
    if not isinstance(f.get("license"), str):
        out.append((rel, "frontmatter needs a license"))
    comp = f.get("compatibility")
    if comp is not None and (not isinstance(comp, str) or len(comp) > 500):
        out.append((rel, "compatibility must be text of at most 500 characters"))
    if "metadata" in f and not isinstance(f["metadata"], dict):
        out.append((rel, "metadata must be a map of text values"))


def check_description(desc, rel, out):
    if not DESC_MIN <= len(desc) <= DESC_MAX:
        out.append((rel, f"description is {len(desc)} characters; it must be {DESC_MIN}-{DESC_MAX}"))
    if "use when" not in desc.lower():
        out.append((rel, "description must say when to use it, with the words 'Use when'"))
    if "<" in desc or ">" in desc:
        out.append((rel, "description must not contain '<' or '>'"))
    m = FIRST_PERSON.search(QUOTED.sub(" ", desc))  # a quoted request in the user's words is allowed
    if m:
        out.append((rel, f"description must be in the third person (found {m.group(0)!r})"))


def unfenced(text):
    """The text with fenced code blocks blanked out, keeping line numbers, so examples inside them are not checked."""
    out, inside = [], False
    for line in text.split("\n"):
        if FENCE.match(line):
            inside = not inside
            out.append("")
        else:
            out.append("" if inside else line)
    return "\n".join(out)


def check_body(s, rel, out, text):
    lines = text.count("\n") + 1
    if lines > MAX_LINES or len(text.encode("utf-8")) > MAX_BYTES:
        out.append((rel, f"SKILL.md is {lines} lines / {len(text.encode('utf-8'))} bytes; the budget is "
                         f"{MAX_LINES} lines and {MAX_BYTES} bytes (move detail into references/)"))
    found = sections(unfenced(s.body))
    for h in REQUIRED_HEADINGS:
        if h.lower() not in found:
            out.append((rel, f"SKILL.md needs a '## {h}' section"))
        elif not found[h.lower()].strip():
            out.append((rel, f"the '## {h}' section is empty"))


def links(text):
    """(target, offset, relative to the skill root?) for every link and path-like code span in Markdown text."""
    text = unfenced(text)
    for rx in (INLINE_LINK, REF_LINK, HTML_LINK):
        for m in rx.finditer(text):
            yield m.group(1), m.start(), False
    for span in CODE_SPAN.finditer(text):
        for m in CODE_PATH.finditer(span.group(1)):
            yield m.group(1), span.start(), True


def referenced(s, rel_dir, out):
    """Check that every link in every Markdown file of the skill resolves inside the folder. Return the targets of
    SKILL.md, which is what the model reads first."""
    root, from_skill_md = s.path.resolve(), set()
    for md in sorted(s.path.rglob("*.md")):
        text = md.read_text(encoding="utf-8", errors="replace")
        rel = f"{rel_dir}/{md.relative_to(s.path).as_posix()}"
        for target, pos, from_root in links(text):
            target = target.split("#", 1)[0]
            if not target or re.match(r"^[a-z][a-z0-9+.-]+:", target, re.I):  # a URL (mailto:, https:, ...)
                continue
            where = f"{rel}:{text.count(chr(10), 0, pos) + 1}"
            if target.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", target):
                out.append((where, f"{target} is an absolute path; link inside the skill folder instead"))
                continue
            p = ((s.path if from_root else md.parent) / target).resolve()
            if root != p and root not in p.parents:
                out.append((where, f"{target} points outside the skill folder; a skill must work installed alone"))
            elif not p.exists():
                out.append((where, f"{target} is referenced but does not exist"))
            elif md.name == "SKILL.md" and md.parent == s.path:
                from_skill_md.add(p)
    return from_skill_md


def interpreter_cache(rel_parts):
    """Python's own bytecode cache, written when a script imports a sibling. Git ignores it, so an install from git
    never gets it (a copy of a working tree can: copy without it, as workspace.build does); the pack check
    (checks_pack.check_committed_caches) refuses it only if it is committed."""
    return CACHE_DIR in rel_parts or (bool(rel_parts) and rel_parts[-1].endswith(CACHE_SUFFIXES))


def check_files(s, rel_dir, out, linked):
    total = 0
    for p in sorted(s.path.iterdir()):
        if p.name not in TOP_LEVEL and not interpreter_cache((p.name,)):
            out.append((f"{rel_dir}/{p.name}", "not part of a skill folder (allowed: " + ", ".join(sorted(TOP_LEVEL)) + ")"))
    for p in sorted(s.path.rglob("*")):
        if interpreter_cache(p.relative_to(s.path).parts):
            continue
        rel = f"{rel_dir}/{p.relative_to(s.path).as_posix()}"
        if p.is_symlink():
            out.append((rel, "is a symbolic link; copy the file instead (links break on Windows and in uploads)"))
            continue
        if not p.is_file():
            continue
        total += p.stat().st_size
        parts = p.relative_to(s.path).parts
        shared = parts[:2] == ("references", SHARED_DIR)
        if parts[0] in ("references", "scripts") and not shared and p.resolve() not in linked:
            out.append((rel, "is never referenced from SKILL.md, so the model will never read it"))
        if parts[0] == "scripts" and p.suffix != ".py":
            out.append((rel, "scripts are Python files (standard library only), so they run the same everywhere"))
        if p.suffix.lower() in TEXT_SUFFIX:
            check_text(p, rel, out)
    if total > MAX_FOLDER:
        out.append((rel_dir, f"folder is {total} bytes; the budget is {MAX_FOLDER}"))


def check_text(p, rel, out):
    try:
        text = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        out.append((rel, "not UTF-8 text"))
        return
    if TODO in text:
        out.append((f"{rel}:{text.count(chr(10), 0, text.index(TODO)) + 1}", f"still has a {TODO!r} from the template"))
    for m in ABSOLUTE.finditer(text):
        out.append((f"{rel}:{text.count(chr(10), 0, m.start()) + 1}", f"absolute local path {m.group(0)!r}"))
    if p.suffix == ".py":
        check_script(p, rel, text, out)


def check_script(p, rel, text, out):
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        out.append((f"{rel}:{e.lineno}", f"Python does not parse: {e.msg}"))
        return
    local = {x.stem for x in p.parent.glob("*.py")}
    for node in ast.walk(tree):
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods = [node.module]
        for mod in mods:
            top = mod.split(".")[0]
            if top not in sys.stdlib_module_names and top not in local:
                out.append((f"{rel}:{node.lineno}", f"imports {top!r}: scripts use the Python standard library only"))


def check_skill(s, rel_dir):
    """All folder-local checks for one loaded skill. Return [(path, message)]."""
    out, md = [], f"{rel_dir}/SKILL.md"
    text = (s.path / "SKILL.md").read_text(encoding="utf-8")
    check_frontmatter(s, md, out)
    check_body(s, md, out, text)
    linked = referenced(s, rel_dir, out)
    check_files(s, rel_dir, out, linked)
    check_meta(s, f"{rel_dir}/skill.json", out, section(unfenced(s.body), "what it needs"),
               section(unfenced(s.body), "what it never does"))
    return out
