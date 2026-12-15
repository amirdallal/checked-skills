"""The contract for skill.json, and its agreement with the SKILL.md sections the model reads."""
import re

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
META_KEYS = {"name", "purpose", "category", "suite", "role", "inputs", "never", "provenance", "version", "changelog"}
PROVENANCE_KEYS = {"status", "evidence", "checked", "source", "license"}
INPUT_KINDS = {"profile", "file", "text"}


def sections(body):
    """{lower-cased '## heading': its text} for a SKILL.md body (fences already blanked)."""
    out, current = {}, None
    for line in body.split("\n"):
        m = re.match(r"^##(?!#)\s+(.+?)\s*#*\s*$", line)
        if m:
            current = m.group(1).strip().lower()
            out.setdefault(current, "")
        elif current is not None:
            out[current] += line + "\n"
    return out


def section(body, heading):
    return sections(body).get(heading, "")


def squash(text):
    return re.sub(r"[\s*_`]+", " ", text).strip().lower().rstrip(".")


def text(v, lo=1, hi=None):
    return isinstance(v, str) and len(v.strip()) >= lo and (hi is None or len(v) <= hi)


def version_tuple(v):
    return tuple(int(x) for x in v.split(".")) if isinstance(v, str) and SEMVER.match(v) else None


def check_meta(s, rel, out, needs_text="", never_text=""):
    m = s.meta
    for key in sorted(set(m) - META_KEYS):
        out.append((rel, f"unknown key {key!r} (allowed: {', '.join(sorted(META_KEYS))})"))
    if m.get("name") != s.name:
        out.append((rel, f"name must equal the folder name {s.name!r}"))
    if not text(m.get("purpose"), 10, 120) or "\n" in m["purpose"]:
        out.append((rel, "purpose must be one line of 10-120 characters"))
    if not text(m.get("category")):
        out.append((rel, "category is required"))
    check_inputs(s, rel, m.get("inputs"), out, needs_text)
    never = m.get("never")
    if not isinstance(never, list) or not never or not all(text(n) for n in never):
        out.append((rel, "never must list at least one thing the skill never does"))
    else:
        for n in never:
            if squash(n) not in squash(never_text):
                out.append((rel, f"never item {n!r} must also appear under '## What it never does' in SKILL.md, "
                                  "because the model reads that, not skill.json"))
    check_provenance(rel, m.get("provenance"), out)
    check_versions(rel, m.get("version"), m.get("changelog"), out)
    check_suite(s, rel, m.get("suite"), m.get("role"), out)


def check_suite(s, rel, suite, role, out):
    if suite is None:
        if role is not None:
            out.append((rel, "role is only for skills in a suite"))
    elif not text(suite) or role not in ("master", "member"):
        out.append((rel, "a suite skill needs suite (text) and role ('master' or 'member')"))
    elif role == "master" and s.name != suite:
        out.append((rel, f"the master of suite {suite!r} must be named {suite!r}"))
    elif role == "member" and not s.name.startswith(suite + "-"):
        out.append((rel, f"a member of suite {suite!r} must be named '{suite}-<member>'"))


NOTHING_NEEDED = "Nothing beyond the conversation."


def check_inputs(s, rel, inputs, out, needs_text):
    """Both directions: each declared input is named under '## What it needs', and a skill that declares none says
    exactly NOTHING_NEEDED there, so an emptied inputs list cannot hide what SKILL.md still asks for."""
    if not isinstance(inputs, list):
        out.append((rel, "inputs must be a list (empty when the skill needs nothing)"))
        return
    says_nothing = squash(needs_text) == squash(NOTHING_NEEDED)
    if not inputs and not says_nothing:
        out.append((rel, f"inputs is empty, but '## What it needs' in SKILL.md lists needs: declare them here, or "
                         f"make that section say only {NOTHING_NEEDED!r}"))
    elif inputs and says_nothing:
        out.append((rel, f"inputs lists {len(inputs)} input(s), but '## What it needs' in SKILL.md says "
                         f"{NOTHING_NEEDED!r}"))
    assets = (s.path / "assets").resolve()
    for i, item in enumerate(inputs):
        where = f"{rel}: inputs[{i}]"
        if not isinstance(item, dict) or not text(item.get("name")) or not isinstance(item.get("kind"), str) \
                or item["kind"] not in INPUT_KINDS or not isinstance(item.get("required"), bool) \
                or not text(item.get("description")):
            out.append((where, f"needs name, kind ({', '.join(sorted(INPUT_KINDS))}), required (true/false), description"))
            continue
        if item["name"].lower() not in needs_text.lower():
            out.append((where, f"{item['name']!r} must also be named under '## What it needs' in SKILL.md"))
        if item["kind"] == "profile":
            t = item.get("template")
            p = (s.path / t).resolve() if isinstance(t, str) else None
            if p is None or assets not in p.parents or not p.is_file():
                out.append((where, "a profile input needs a template file under assets/ that the user fills in"))


def check_provenance(rel, prov, out):
    if not isinstance(prov, dict) or prov.get("status") not in ("WROTE", "ADAPTED"):
        out.append((rel, "provenance.status must be WROTE or ADAPTED"))
        return
    for key in sorted(set(prov) - PROVENANCE_KEYS):
        out.append((rel, f"unknown provenance key {key!r}"))
    if not text(prov.get("evidence"), 10) or not DATE.match(str(prov.get("checked", ""))):
        out.append((rel, "provenance needs evidence (how authorship was shown) and checked (YYYY-MM-DD)"))
    if prov["status"] == "ADAPTED" and not (str(prov.get("source", "")).startswith("https://") and text(prov.get("license"))):
        out.append((rel, "an ADAPTED skill needs provenance.source (an https URL) and provenance.license"))


def check_versions(rel, version, changelog, out):
    if version_tuple(version) is None:
        out.append((rel, "version must be MAJOR.MINOR.PATCH"))
    if not isinstance(changelog, list) or not changelog:
        out.append((rel, "changelog must list at least one entry, newest first"))
        return
    seen = []
    for i, c in enumerate(changelog):
        if not isinstance(c, dict) or version_tuple(c.get("version")) is None or not DATE.match(str(c.get("date", ""))) \
                or not text(c.get("notes")):
            out.append((rel, f"changelog[{i}] needs version, date (YYYY-MM-DD) and notes"))
        elif c["version"] in seen:
            out.append((rel, f"changelog has version {c['version']} twice"))
        else:
            seen.append(c["version"])
    if seen and [version_tuple(v) for v in seen] != sorted((version_tuple(v) for v in seen), reverse=True):
        out.append((rel, "changelog entries must be newest first"))
    if isinstance(changelog[0], dict) and changelog[0].get("version") != version:
        out.append((rel, f"the newest changelog entry must be version {version}"))
