#!/usr/bin/env python3
"""lead-scout tracker: check sites.json, score every site the same way, and write the ranked lead list.

  python3 leads.py <scout folder>

Reads <folder>/data/sites.json (a list of site rows; see references/tracker.md), computes `lead` and `score` from
each row's miss tags and signals, and writes <folder>/LEADS.md and <folder>/leads.csv, leads first, highest score
first. Never edits sites.json. Exit 0 clean, 1 with a list of problems, 2 on a usage error. Standard library only.
"""
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

CORE = {"no-website": 4, "broken": 4, "main-job": 3, "no-contact": 3, "no-phone-layout": 3}
EXTRA = {"slow", "stale", "hidden-on-phone", "pdf-menu", "dated", "access", "overlay-gap"}
TYPES = {"food", "beauty", "studio", "shop", "home", "other"}
SITES = {"ok", "broken", "none"}
STATUSES = {"new", "contacted", "replied", "call-booked", "not-interested", "skip"}
CLOSED = {"not-interested", "skip"}
SKIPS = {"chain", "agency", "client"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PHONE = re.compile(r"^\+[\d ()-]+$")


def unique(items):
    return list(dict.fromkeys(items))


def score(row):
    misses = unique(row.get("misses") or [])
    core = [m for m in misses if m in CORE]
    why = []
    if not core:
        return False, 0, ["no core miss: not a lead"]
    pts = 0
    if "no-website" in core or "broken" in core:  # either one, never both
        pts += CORE["no-website"]
        why.append(f"no website or broken site +{CORE['no-website']}")
    for m in ("main-job", "no-contact", "no-phone-layout"):
        if m in core:
            pts += CORE[m]
            why.append(f"{m} +{CORE[m]}")
    extra = [m for m in misses if m in EXTRA][:3]
    if extra:
        pts += len(extra)
        why.append(f"{', '.join(extra)} +{len(extra)}")
    can_pay = row.get("canPay", 0)
    if can_pay:
        pts += can_pay
        why.append(f"can likely pay +{can_pay}")
    offers = unique(row.get("offers") or [])[:2]
    if offers:
        pts += len(offers)
        why.append(f"fits {', '.join(offers)} +{len(offers)}")
    if row.get("quickWin"):
        pts += 1
        why.append("easy quick win +1")
    return True, pts, why


def check(rows):
    problems, seen = [], set()
    if not isinstance(rows, list):
        return ["sites.json must be a list of site rows"]
    for n, r in enumerate(rows, 1):
        if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not r["id"]:
            problems.append(f"row {n}: must be an object with an id")
            continue
        rid = r["id"]
        if rid in seen:
            problems.append(f"duplicate id {rid}")
        seen.add(rid)
        for key in ("name", "town", "finding"):
            if not isinstance(r.get(key), str) or not r[key].strip():
                problems.append(f"{rid}: {key} is required")
        if not is_one_of(r.get("type"), TYPES):
            problems.append(f"{rid}: type must be one of {', '.join(sorted(TYPES))}")
        if not is_one_of(r.get("site"), SITES):
            problems.append(f"{rid}: site must be ok, broken or none")
        if r.get("site") != "none" and not (isinstance(r.get("url"), str) and r["url"].startswith("http")):
            problems.append(f"{rid}: url is required unless site is none")
        if not valid_date(r.get("checked")):
            problems.append(f"{rid}: checked must be a real date, YYYY-MM-DD")
        skip = r.get("skipReason")
        if skip is not None and not is_one_of(skip, SKIPS):
            problems.append(f"{rid}: skipReason must be one of {', '.join(sorted(SKIPS))}")
        misses = r.get("misses", [])
        if not isinstance(misses, list) or any(not is_one_of(m, set(CORE) | EXTRA) for m in misses):
            problems.append(f"{rid}: misses must be tags from {', '.join(sorted(set(CORE) | EXTRA))}")
            continue
        if r.get("site") == "none" and "no-website" not in misses:
            problems.append(f"{rid}: site none needs the no-website tag")
        if "no-website" in misses and r.get("site") != "none":
            problems.append(f"{rid}: the no-website tag needs site none")
        if r.get("site") == "broken" and "broken" not in misses:
            problems.append(f"{rid}: site broken needs the broken tag")
        if any(m in CORE for m in misses) and skip is None:
            ev = r.get("evidence")
            if not isinstance(ev, list) or not ev or not all(isinstance(e, str) and e.strip() for e in ev):
                problems.append(f"{rid}: a lead needs evidence: the pages and links checked")
        if type(r.get("canPay", 0)) is not int or r.get("canPay", 0) not in (0, 1, 2):
            problems.append(f"{rid}: canPay must be 0, 1 or 2")
        offers = r.get("offers", [])
        if not isinstance(offers, list) or not all(isinstance(o, str) and o.strip() for o in offers):
            problems.append(f"{rid}: offers must be a list of offer names")
        if not is_one_of(r.get("status", "new"), STATUSES):
            problems.append(f"{rid}: status must be one of {', '.join(sorted(STATUSES))}")
        contact = r.get("contact")
        if contact is not None and (not isinstance(contact, dict) or set(contact) != {"kind", "value"}
                                    or not is_one_of(contact.get("kind"), {"email", "form", "phone"})
                                    or not isinstance(contact.get("value"), str) or not contact["value"].strip()):
            problems.append(f"{rid}: contact must be exactly {{kind: email, form or phone, value}}, the business's "
                            f"own published route, no names")
    return problems


def is_one_of(value, allowed):
    return isinstance(value, str) and value in allowed


def valid_date(value):
    if not isinstance(value, str) or not DATE.match(value):
        return False
    try:
        dt.date.fromisoformat(value)
        return True
    except ValueError:
        return False


def cell(x):
    return str(x).replace("|", "/").replace("\r", " ").replace("\n", " ")


def csv_safe(x):
    s = str(x)
    if PHONE.match(s):
        return s
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        return 2
    folder = Path(argv[0])
    path = folder / "data" / "sites.json"
    if not path.is_file():
        print(f"leads: no {path}", file=sys.stderr)
        return 2
    try:
        rows = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        print(f"leads: {path} is not JSON ({e})", file=sys.stderr)
        return 1
    problems = check(rows)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    scored = []
    for r in rows:
        if r.get("skipReason") is not None:
            continue
        lead, pts, why = score(r)
        scored.append((r, lead, pts, why))
    # leads first, then open before closed (not-interested, skip), then by score
    scored.sort(key=lambda x: (not x[1], x[0].get("status", "new") in CLOSED, -x[2], x[0]["town"], x[0]["name"]))
    leads = [s for s in scored if s[1]]
    lines = ["# Leads", "", f"{len(scored)} sites checked, {len(leads)} leads, "
             f"{len(rows) - len(scored)} skipped. Generated by `leads.py`; do not edit by hand: status and notes live in `data/sites.json`.", "",
             "| score | name | town | type | finding | misses | quick win | status |",
             "|---|---|---|---|---|---|---|---|"]
    for r, lead, pts, why in leads:
        lines.append("| " + " | ".join(cell(x) for x in (
            pts, r["name"], r["town"], r["type"], r["finding"], ", ".join(unique(r.get("misses", []))),
            r.get("quickWin") or "-", r.get("status", "new"))) + " |")
    (folder / "LEADS.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    with open(folder / "leads.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["lead", "score", "id", "name", "town", "area", "type", "url", "site", "finding", "misses",
                    "quickWin", "offers", "scoreWhy", "contactKind", "contact", "status", "notes", "checked"])
        for r, lead, pts, why in scored:
            c = r.get("contact") or {}
            w.writerow([csv_safe(x) for x in (
                "yes" if lead else "no", pts, r["id"], r["name"], r["town"], r.get("area", ""), r["type"],
                r.get("url") or "", r["site"], r["finding"], ";".join(unique(r.get("misses", []))), r.get("quickWin", ""),
                ";".join(unique(r.get("offers", []))), "; ".join(why), c.get("kind", ""), c.get("value", ""),
                r.get("status", "new"), r.get("notes", ""), r["checked"])])
    print(json.dumps({"checked": len(scored), "leads": len(leads), "skipped": len(rows) - len(scored),
                      "wrote": ["LEADS.md", "leads.csv"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
