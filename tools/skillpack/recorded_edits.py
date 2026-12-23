"""Description edits made after the last trigger measurement, recorded in evals/description-edits.json.

Any description edit hides the published results (map_data.measurement), because the numbers hold only for the
descriptions the model saw. A recorded edit is the one exception, and for display only: the results stay visible, with
a sentence saying what changed and that nothing was measured again. It covers one exact pair of texts. Both sides are
checked: the skill must have the recorded current text, and putting every recorded measured text back must reproduce
the descriptions hash in evals/RESULTS.md, so one more edit, to any skill, hides every result again.
tools/run_evals.py never scores with it: every saved run stays stale for the new description.

The file: {"edits": [{"skill", "measured", "current", "date", "why"}]}. Delete it when the pack is measured again.
"""
import dataclasses, json, re

from .run_store import RESULTS, results_hash
from .triggers import catalog_hash

EDITS = "evals/description-edits.json"
KEYS = {"skill", "measured", "current", "date", "why"}


def phrases(measured, current):
    """The words that differ, with one word before and two after: ('the old red door', 'the red door')."""
    a, b = measured.split(), current.split()
    i = j = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]:
        j += 1
    return tuple(" ".join(w[max(i - 1, 0):len(w) - j + 2]) for w in (a, b))


def read(root):
    """(edits, problems): every edit in the file, or no edit at all when any part of the file is wrong."""
    path = root / EDITS
    if not path.is_file():
        return [], []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return [], [f"not valid JSON: {e}"]
    edits = data.get("edits") if isinstance(data, dict) and set(data) == {"edits"} else None
    if not isinstance(edits, list) or not edits:
        return [], ['must be {"edits": [...]} with at least one edit; delete the file when there is none']
    problems, seen = [], set()
    for n, e in enumerate(edits, 1):
        if not isinstance(e, dict) or set(e) != KEYS or not all(isinstance(v, str) and v.strip() for v in e.values()):
            problems.append(f"edit {n} needs exactly these keys, each with text: {', '.join(sorted(KEYS))}")
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["date"]):
            problems.append(f"edit {n}: date must be YYYY-MM-DD")
        if e["measured"].split() == e["current"].split():
            problems.append(f"edit {n}: the measured and the current description have the same words")
        if e["skill"] in seen:
            problems.append(f"edit {n}: {e['skill']!r} is recorded twice")
        seen.add(e["skill"])
    return ([] if problems else edits), problems


def mismatches(pack, edits):
    """Why these edits do not explain the difference between the skills and evals/RESULTS.md; empty when they do."""
    by, out = pack.by_name(), []
    for e in edits:
        if e["skill"] not in by:
            out.append(f"no skill is named {e['skill']!r}")
        elif by[e["skill"]].fields.get("description") != e["current"]:
            out.append(f"the description of {e['skill']!r} is not the recorded current text")
    if out:
        return out
    measured = {e["skill"]: e["measured"] for e in edits}
    before = [dataclasses.replace(s, fields={**s.fields, "description": measured[s.name]}) if s.name in measured else s
              for s in pack.skills]
    if catalog_hash(before) != results_hash(pack.root):
        out.append(f"with the measured text put back, the descriptions are not the ones {RESULTS} was measured with")
    return out


def covering(pack):
    """The recorded edits when they are the whole difference from the measured descriptions, else []."""
    edits, _ = read(pack.root)
    return edits if edits and not mismatches(pack, edits) else []


def sentence(edits):
    """What a reader of the results is told. Built from the texts themselves, so it cannot drift from them."""
    if not edits:
        return ""
    parts = []
    for e in edits:
        was, now = phrases(e["measured"], e["current"])
        parts.append(f'the {e["skill"]} description said "{was}" (it now says "{now}")')
    return f"The rates were measured when {' and '.join(parts)}. They were not measured again after that edit."


def check(pack, out):
    """A record that is malformed, or that no longer explains the difference, fails validation."""
    edits, problems = read(pack.root)
    if edits:
        problems = [f"{why}: this record is stale; undo the other edit, or delete the record (the results are then "
                    "hidden until the pack is measured again)" for why in mismatches(pack, edits)]
    out.extend((EDITS, p) for p in problems)
