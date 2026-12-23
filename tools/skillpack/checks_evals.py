"""Checks on the trigger-eval prompt sets: evals/<skill>.json and the held-out sets in model.HELD_SETS. Each set
needs enough distinct prompts, no repeats and no prompt on both sides; a held-out prompt may not reuse an authored or
older held-out one; every registered set the protocol names must exist. similar_prompts() returns warnings only.
"""
import difflib, hashlib, json, re

from . import recorded_edits, workspace
from .model import EVALS, HELD_SETS

# The public record of what each protocol registered (check_registration).
REGISTRATION = "evals/REGISTRATION.md"
REGISTERED_LINE = re.compile(r"^([0-9a-f]{64})  (evals/\S+)$", re.M)
LOOSE_LINE = re.compile(r"^\s*[0-9A-Fa-f]{40,}\s+\*?\s*evals/")

MIN_PROMPTS = 3
# Held-out sets whose protocol fixes the number of prompts per side (five and five: v2 in evals/PROTOCOL.md, v3 in
# evals/PROTOCOL-v2.md).
HELD_SIZES = {"heldout-v2": 5, "heldout-v3": 5}
# Held-out sets whose protocol refuses near copies too (evals/PROTOCOL-v2.md for v3): there a similar_prompts() hit
# is a problem, not a warning.
NO_NEAR_COPIES = ("heldout-v3",)
STRICT_FOLDERS = tuple(f"{HELD_SETS[n]}/" for n in NO_NEAR_COPIES)
# The protocol file that registered a held-out set. While the set exists that file must too: deleting it would make an
# older protocol the one in force (workspace.current_protocol) and drop its cap and locks without a red line.
REGISTERED_BY = {"heldout-v3": "evals/PROTOCOL-v2.md"}
# A held-out should-trigger prompt this close (difflib ratio) to an earlier one of the same skill is reported, not
# failed (similar_prompts). 0.75 flags a reworded copy ("test our checkout end to end on staging" against "is our
# checkout solid? test it end to end on staging", 0.79) and leaves two requests that merely share a topic alone.
SIMILAR = 0.75


def norm(prompt):
    """One prompt as the duplicate checks compare it: whitespace runs collapsed, case folded."""
    return " ".join(prompt.split()).casefold()


def _check_prompts(data, rel, out, exact=None):
    """Each side needs MIN_PROMPTS different prompts (exactly `exact` for a set whose protocol fixes the size), with no
    prompt repeated, since a repeat would count twice, and no prompt on both sides."""
    if "TODO(skill)" in json.dumps(data):
        out.append((rel, "still has a 'TODO(skill)' from the template"))
    for key in sorted(set(data) - {"should_trigger", "should_not_trigger"}):
        out.append((rel, f"unknown key {key!r}"))
    sides = {}
    for key in ("should_trigger", "should_not_trigger"):
        v = data.get(key)
        if v is not None and not isinstance(v, list):
            out.append((rel, f"{key} must be a list of prompts"))
        for i, p in enumerate(v if isinstance(v, list) else [], 1):
            if not (isinstance(p, str) and p.strip()):  # the runner would skip it, so a set could shrink unseen
                out.append((rel, f"{key} entry {i} is not a prompt (a non-empty string)"))
        listed = [norm(p) for p in v if isinstance(p, str) and p.strip()] if isinstance(v, list) else []
        sides[key] = distinct = set(listed)
        if exact is not None and (len(listed) != exact or len(distinct) != exact):
            out.append((rel, f"{key} needs exactly {exact} different prompts (the protocol fixes the size)"))
        elif len(distinct) < MIN_PROMPTS:
            out.append((rel, f"{key} needs at least {MIN_PROMPTS} different prompts"))
        for p in sorted({p for p in listed if listed.count(p) > 1}):
            out.append((rel, f"{key} lists {p!r} more than once"))
    for p in sorted(sides["should_trigger"] & sides["should_not_trigger"]):
        out.append((rel, f"{p!r} is both a should-trigger and a should-not-trigger prompt"))


def _norm(prompts):
    return {norm(p) for v in prompts.values() if isinstance(v, list) for p in v if isinstance(p, str)}


def check_evals(pack, out):
    names = {s.name for s in pack.skills}
    authored = set()
    for s in pack.skills:
        if s.evals is not None:  # None: missing or unreadable, and the loader already reported it
            _check_prompts(s.evals, f"{EVALS}/{s.name}.json", out)
            authored |= _norm(s.evals)
    earlier = {}  # prompt -> the folder of an earlier set that already used it
    for name, folder in HELD_SETS.items():
        held_dir = (pack.root / folder).is_dir()
        mine = set()
        for s in pack.skills:
            rel = f"{folder}/{s.name}.json"
            data = s.held.get(name)
            if data is None and held_dir and not (pack.root / rel).exists():
                # Once a pack keeps held-out prompts, every skill needs them: dropping a failing skill's file would
                # raise the pack's held-out number.
                out.append((rel, f"file is missing: every skill needs held-out prompts once {folder}/ exists"))
            if data is not None:  # a held-out prompt that is also an authored or an older held-out one is not held out
                _check_prompts(data, rel, out, HELD_SIZES.get(name))
                for p in sorted(_norm(data) & authored):
                    out.append((rel, f"{p!r} is also an authored prompt in {EVALS}/"))
                for p in sorted(_norm(data) & set(earlier)):
                    out.append((rel, f"{p!r} is also a held-out prompt in {earlier[p]}/"))
                mine |= _norm(data)
        earlier.update({p: folder for p in mine if p not in earlier})
    for name in NO_NEAR_COPIES:
        folder = f"{HELD_SETS[name]}/"
        out.extend((path, f"{msg}: a near copy, which {REGISTERED_BY[name]} refuses in this set")
                   for path, msg in similar_prompts(pack) if path.startswith(folder))
    for name, proto in REGISTERED_BY.items():
        if (pack.root / HELD_SETS[name]).is_dir() and not (pack.root / proto).is_file():
            out.append((proto, f"file is missing: {HELD_SETS[name]}/ was registered by it"))
    check_registered_sets(pack, out)
    check_registration(pack, out)
    recorded_edits.check(pack, out)
    for folder in (EVALS, *HELD_SETS.values()):
        ev = pack.root / folder
        if ev.is_dir():
            for f in sorted(ev.glob("*.json")):
                if f.stem not in names and f"{folder}/{f.name}" != recorded_edits.EDITS:
                    out.append((f"{folder}/{f.name}", "no skill has this name"))


def check_registered_sets(pack, out):
    """Every folder in evals/ but the workspace must be a set model.HELD_SETS registers, or the checks above never read
    it; held-out sets or saved runs need evals/PROTOCOL.md; and a set the protocol names must exist, or deleting it
    would leave the pack valid without its headline set."""
    registered = set(HELD_SETS.values())
    ev = pack.root / EVALS
    for d in sorted(ev.iterdir()) if ev.is_dir() else []:
        rel = f"{EVALS}/{d.name}"
        if d.is_dir() and rel not in registered and rel != workspace.WORKSPACE:
            out.append((f"{rel}/", "is not a registered held-out set (HELD_SETS in tools/skillpack/model.py), "
                                   "so no check reads it"))
    proto = workspace.current_protocol(pack.root)  # the protocol in force; older ones are history
    protocol = pack.root / proto
    measured = [rel for rel in (*sorted(registered), f"{EVALS}/runs.jsonl", f"{EVALS}/RESULTS.md")
                if (pack.root / rel).exists()]
    if measured and not protocol.is_file():
        out.append((proto, f"file is missing: {measured[0]} needs the pre-registered protocol"))
    text = protocol.read_text(encoding="utf-8") if protocol.is_file() else ""
    for folder in sorted(set(re.findall(r"`(evals/heldout[\w-]*)/`", text))):
        if folder not in registered:
            out.append((proto, f"names {folder}/, which is not a registered held-out set"))
        elif not (pack.root / folder).is_dir():
            out.append((f"{folder}/", f"is missing, but {proto} names it"))


def check_registration(pack, out):
    """evals/REGISTRATION.md lists, in `sha256sum -c` lines, the SHA-256 of each protocol and prompt file as it was
    committed at registration. Once it exists, every listed file must still hash to it, byte for byte, and every
    evals/PROTOCOL*.md must be listed, so a protocol cannot be edited or added without the record showing it."""
    record = pack.root / REGISTRATION
    if not record.is_file():
        return
    text = record.read_text(encoding="utf-8")
    listed = REGISTERED_LINE.findall(text)
    if not listed:
        out.append((REGISTRATION, "registers no file (lines '<sha256>  evals/<path>')"))
    for line in text.splitlines():  # a near miss would be skipped without a word, and its file left unchecked
        if LOOSE_LINE.match(line) and not REGISTERED_LINE.match(line):
            out.append((REGISTRATION, f"cannot read {line[:24]!r}...: write '<64 lowercase hex>  evals/<path>'"))
    for want, rel in listed:
        path = pack.root / rel
        if not path.is_file():
            out.append((rel, f"is missing, but {REGISTRATION} registers it"))
            continue
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != want:
            out.append((rel, f"SHA-256 is {got[:16]}..., but {REGISTRATION} registered {want[:16]}...: the file "
                             "changed after it was registered"))
    names = {rel for _, rel in listed}
    ev = pack.root / EVALS
    for p in sorted(ev.glob("PROTOCOL*.md")) if ev.is_dir() else []:
        if f"{EVALS}/{p.name}" not in names:
            out.append((f"{EVALS}/{p.name}", f"is a protocol, but {REGISTRATION} does not register it"))
    # Every prompt file of a registered held-out folder, and of each set a protocol registered (REGISTERED_BY), is
    # listed: dropping one line would otherwise leave that file free to change.
    folders = {HELD_SETS[n] for n in REGISTERED_BY} | {rel.rsplit("/", 1)[0] for rel in names
                                                       if rel.startswith(f"{EVALS}/heldout")}
    for folder in sorted(folders):
        for f in sorted((pack.root / folder).glob("*.json")) if (pack.root / folder).is_dir() else []:
            if f"{folder}/{f.name}" not in names:
                out.append((f"{folder}/{f.name}", f"is a held-out prompt file, but {REGISTRATION} does not register it"))


def similar_prompts(pack, threshold=SIMILAR):
    """Warnings, not problems: a held-out should-trigger prompt whose wording is close to one of the same skill's
    authored or older held-out should-trigger prompts (difflib ratio above `threshold` after norm()). The exact check
    above refuses copies; a near copy can be a fair second request on the same topic, so a person reads these."""
    warnings, seen = [], {s.name: [] for s in pack.skills}
    for s in pack.skills:
        if s.evals:
            seen[s.name] += [(norm(p), EVALS) for p in s.evals.get("should_trigger") or [] if isinstance(p, str)]
    for name, folder in HELD_SETS.items():
        for s in pack.skills:
            data = s.held.get(name) or {}
            mine = [norm(p) for p in data.get("should_trigger") or [] if isinstance(p, str)]
            for p in mine:
                for q, where in seen[s.name]:
                    m = difflib.SequenceMatcher(None, p, q)
                    if m.real_quick_ratio() > threshold and m.quick_ratio() > threshold and m.ratio() > threshold:
                        warnings.append((f"{folder}/{s.name}.json", f"{p!r} is {m.ratio():.2f} similar to {q!r} "
                                                                    f"in {where}/"))
            seen[s.name] += [(p, folder) for p in mine]
    return warnings
