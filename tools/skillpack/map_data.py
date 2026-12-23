"""What the skills map shows, read from the skills and the saved trigger results, never typed by hand.

`cards(pack, skills)` groups the skills by category (the catalog's order), keeps a suite together with its master first,
and gives each card the skill's held-out v3 result from evals/RESULTS.md, or None when there is none to show.
"""
import re

from . import recorded_edits
from .eval_report import SET_TITLES
from .run_store import RESULTS
from .triggers import RECALL_MIN, catalog_hash

HEADLINE = "heldout-v3"  # the held-out set the map reports: measured once, never tuned against
CELL = r"(?:(\d+)/(\d+) \(\d+%\)|-)"  # triggers.pct: "n/m (p%)", or "-" when a side has no prompts
ROW = re.compile(rf"^\| `([^`]+)` \| {CELL} \| {CELL} \| (pass|FAIL|incomplete) \|$")
CHANGED = "Descriptions changed since the last trigger measurement: no result shown until it is re-run."
OUTDATED = "The skill descriptions changed after these rates were measured. The rates do not hold for the current ones."


def results(pack):
    """{"model", "hash", "rows": {skill: {...}}} from the first (primary model's) held-out v3 block of RESULTS.md,
    or None when the file or the block is missing."""
    path = pack.root / RESULTS
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    h = re.search(r"descriptions hash `([0-9a-f]+)`", text)
    head = re.search(rf"^## {re.escape(SET_TITLES[HEADLINE][0])}, `([^`]+)`\n", text, re.M)
    if not h or not head:
        return None
    rows, table = {}, 0
    for line in text[head.end():].split("\n## ", 1)[0].splitlines():
        table += line.startswith("| `")
        m = ROW.match(line)
        if m:
            name, hit, of, fal, nof, verdict = m.groups()
            rows[name] = {"loaded": int(hit or 0), "of": int(of or 0), "false": int(fal or 0),
                          "not_of": int(nof or 0), "met": verdict == "pass", "verdict": verdict}
    if table != len(rows):  # a row in a shape this parser does not know: show nothing rather than part of it
        return {"model": head.group(1), "hash": h.group(1), "rows": {}, "unread": table - len(rows)}
    return {"model": head.group(1), "hash": h.group(1), "rows": rows}


def measurement(pack):
    """The results the map may show: only for exactly the current descriptions (the numbers hold for nothing else), or
    for them but for the edits recorded in evals/description-edits.json, with res["edited"] saying so.
    Returns (results or None, note) where note says why there are none."""
    res = results(pack)
    if res is None:
        return None, "No held-out v3 trigger results saved yet."
    if res.get("unread"):
        return None, f"{res['unread']} row(s) of the held-out v3 results could not be read: no result shown."
    if res["hash"] != catalog_hash(pack.skills):
        edits = recorded_edits.covering(pack)
        if not edits:
            return None, CHANGED
        res["edited"] = recorded_edits.sentence(edits)
    return res, ""


def reader_note(pack):
    """The sentence that goes with the rates typed or linked in the README files. Those stay on the page when the map
    hides its results, so then it says that they are outdated, not that they are hidden."""
    res, note = measurement(pack)
    return res.get("edited", "") if res else OUTDATED if note == CHANGED else note


def result_label(r):
    """'met its bar 5/5' or 'below its bar 2/5', plus any false loads; None when the skill has no complete result."""
    if not r or r["verdict"] == "incomplete":
        return None
    text = f"{'met' if r['met'] else 'below'} its bar" + (f" {r['loaded']}/{r['of']}" if r["of"] else "")
    if r["false"]:
        text += f", {r['false']} false load{'s' if r['false'] > 1 else ''}"
    return text


def order(skills):
    """Suite master first, then its members, then skills outside a suite, each by name (CATALOG.md's order)."""
    return sorted(skills, key=lambda s: (s.meta.get("suite") or s.name, s.meta.get("role") != "master", s.name))


def cards(pack, skills):
    """[(category title, category description, [groups])], a group being (suite title or None, [card dicts])."""
    res, _ = measurement(pack)
    rows = res["rows"] if res else {}
    cats = {k: v for k, v in (pack.config.get("categories") or {}).items() if isinstance(v, dict)}
    suites = {k: v for k, v in (pack.config.get("suites") or {}).items() if isinstance(v, dict)}
    out = []
    for cid, info in sorted(cats.items()):
        members = order([s for s in skills if s.meta["category"] == cid])
        if not members:
            continue
        groups = []
        for s in members:
            sid = s.meta.get("suite")
            card = {"name": s.name, "purpose": s.meta["purpose"].strip(), "suite": sid,
                    "master": s.meta.get("role") == "master", "result": rows.get(s.name),
                    "label": result_label(rows.get(s.name))}
            if groups and groups[-1][0] == sid:  # consecutive skills of one suite, or of none, share a grid
                groups[-1][2].append(card)
            else:
                title = str(suites.get(sid, {}).get("title", sid)) if sid else None
                groups.append((sid, title, [card]))
        out.append((str(info.get("title", cid)), str(info.get("description", "")), groups))
    return out


def suite_label(title, cards):
    """The words a suite's frame is named with, on the map and on the page alike."""
    masters = sum(c["master"] for c in cards)
    if masters == 1:
        n = len(cards) - 1
        return f"{title} suite · 1 master + {n} member{'' if n == 1 else 's'}, each also works alone"
    return f"{title} suite · {len(cards)} skills, each works alone"


def legend(pack):
    res, note = measurement(pack)
    if not res:
        return note
    return (f"Trigger result on the held-out v3 prompts, {res['model']}: met its bar when the skill loads for at "
            f"least {round(RECALL_MIN * 100)}% of the prompts that should load it, and for none that should not."
            + (f" {res['edited']}" if res.get("edited") else ""))


def alt_text(pack, skills):
    """One sentence per skill: the screen-reader and no-image form of the whole map."""
    parts = [f"Map of the {len(skills)} skills in {pack.config.get('name', 'this pack')}, by category. "
             + legend(pack)]
    for title, _, groups in cards(pack, skills):
        items = []
        for _, _, cs in groups:
            for c in cs:
                tag = f" ({c['label']})" if c["label"] else ""
                items.append(f"{c['name']}{tag}: {c['purpose'].rstrip('.')}")
        parts.append(f"{title}: " + "; ".join(items) + ".")
    return " ".join(parts)


# Text width, estimated: SVG has no text measuring, so wrapping uses a generous per-character width that also fits
# the wider fallback fonts (DejaVu Sans), and a card is sized from the estimate.
NARROW, WIDE = set("iljtf.,:;'!|()[] "), set("mwMW@")


def text_width(text, size, mono=False):
    if mono:
        return len(text) * size * 0.61
    em = sum(0.31 if ch in NARROW else 0.86 if ch in WIDE else 0.65 if ch.isupper() else 0.53 for ch in text)
    return em * size


def wrap(text, size, width):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and text_width(trial, size) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + ([cur] if cur else [])
