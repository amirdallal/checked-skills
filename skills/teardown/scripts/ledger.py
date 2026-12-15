#!/usr/bin/env python3
"""Merge every teardown run file into one ranked idea ledger.

  python3 ledger.py <ledger folder>      (on Windows: python ledger.py <ledger folder>)

Reads <folder>/runs/*.json, checks them, links repeats of the same pattern across companies, fills in priority and
tier from the rubric, and writes <folder>/LEDGER.md and <folder>/ledger.csv. Never edits a run file. Exit 0 when
clean, 1 with a list of problems, 2 on a usage error. Standard library only.
"""
import csv
import json
import re
import sys
from pathlib import Path

EFFORT_WEIGHT = {"S": 3, "M": 2, "L": 1}
STATUSES = {"proposed", "accepted", "declined", "deferred", "planned", "shipped", "rejected"}
LENSES = {"onboarding", "modules", "home", "workflow", "ux", "ai", "dev-platform", "pricing", "gtm", "ads",
          "reviews", "landscape", "trust", "integration", "other"}
KINDS = {"claimed", "observed", "user-supplied"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIER_ORDER = {"top": 0, "next": 1, "later": 2, "declined": 3, "rejected": 4}


def whole(x, lo, hi):
    return isinstance(x, int) and not isinstance(x, bool) and lo <= x <= hi


def tier_of(fit):
    if fit["status"] in ("rejected", "declined"):
        return fit["status"]
    if fit["priority"] >= 20:
        return "top"
    if fit["priority"] >= 10:
        return "next"
    return "later"


def check_fit(where, fit, problems):
    if not isinstance(fit, dict):
        problems.append(f"{where}: must be an object or null")
        return False
    ok = True
    if not whole(fit.get("value"), 1, 5):
        problems.append(f"{where}: value must be a whole number 1-5")
        ok = False
    if fit.get("effort") not in EFFORT_WEIGHT:
        problems.append(f"{where}: effort must be S, M or L")
        ok = False
    fit.setdefault("confidence", 1)
    if not whole(fit["confidence"], 1, 3):
        problems.append(f"{where}: confidence must be 1, 2 or 3")
        ok = False
    fit.setdefault("status", "proposed")
    if fit["status"] not in STATUSES:
        problems.append(f"{where}: status must be one of {', '.join(sorted(STATUSES))}")
    fit.setdefault("flags", [])
    if not isinstance(fit["flags"], list) or not all(isinstance(f, str) for f in fit["flags"]):
        problems.append(f"{where}: flags must be a list of strings")
        fit["flags"] = []
    fit.setdefault("ref", None)
    fit.setdefault("note", "")
    return ok


def check_evidence(rid, row, problems):
    ev = row.get("evidence")
    if not isinstance(ev, list) or not ev:
        problems.append(f"{rid}: evidence must list at least one source")
        return
    for i, e in enumerate(ev, 1):
        if not isinstance(e, dict) or not (isinstance(e.get("url"), str) or isinstance(e.get("file"), str)):
            problems.append(f"{rid}: evidence {i} needs a url or a file")
            continue
        if not isinstance(e.get("read"), str) or not DATE.match(e["read"]):
            problems.append(f"{rid}: evidence {i} needs read: YYYY-MM-DD")
        if e.get("kind") not in KINDS:
            problems.append(f"{rid}: evidence {i} kind must be one of {', '.join(sorted(KINDS))}")


def load(folder):
    ideas, problems, products, seen = [], [], [], {}
    runs = sorted((folder / "runs").glob("*.json"))
    if not runs:
        problems.append(f"no run files in {folder / 'runs'}")
    for path in runs:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            run, rows = data["run"], data["rows"]
            if not isinstance(run, dict) or not isinstance(rows, list):
                raise TypeError("run must be an object and rows a list")
        except (ValueError, KeyError, TypeError) as e:
            problems.append(f"{path.name}: not a run file ({e})")
            continue
        run_products = run.get("products") if isinstance(run.get("products"), list) else []
        if not run_products:
            problems.append(f"{path.name}: run.products must list at least one product key")
        for p in run_products:
            if p not in products:
                products.append(p)
        for n, row in enumerate(rows, 1):
            if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
                problems.append(f"{path.name}: row {n} must be an object with an id")
                continue
            rid = row["id"]
            if rid in seen:
                problems.append(f"duplicate id {rid} in {path.name} and {seen[rid]}")
                continue
            seen[rid] = path.name
            if row.get("lens") not in LENSES:
                problems.append(f"{rid}: lens must be one of {', '.join(sorted(LENSES))}")
            check_evidence(rid, row, problems)
            fits = row.get("fit")
            if not isinstance(fits, dict):
                problems.append(f"{rid}: fit must be an object with one key per product in run.products")
                continue
            for key in fits:
                if key not in run_products:
                    problems.append(f"{rid}: fit key {key!r} is not in run.products; add it there too")
            for key in run_products:
                if key not in fits:
                    problems.append(f"{rid}: fit has no {key!r}; use null if the idea does not apply")
            row["_valid"] = {k for k, f in fits.items() if f is not None and check_fit(f"{rid}.{k}", f, problems)}
            row["company"] = run.get("company", "?")
            row["researched"] = run.get("date", "?")
            row["memo"] = run.get("memo")
            ideas.append(row)
    return ideas, products, problems


def link(ideas, problems):
    """Apply supersedes, derive repeats from patternKey, then compute priority and tier."""
    by_id = {i["id"]: i for i in ideas}
    for i in ideas:
        old = i.get("supersedes")
        if old is not None:
            if old not in by_id:
                problems.append(f"{i['id']}: supersedes unknown id {old!r}")
            else:
                by_id[old]["_superseded_by"] = i["id"]
    live = [i for i in ideas if "_superseded_by" not in i]
    groups = {}
    for i in live:
        key = i.get("patternKey")
        if key is not None and not (isinstance(key, str) and key):
            problems.append(f"{i['id']}: patternKey must be a non-empty string")
        elif key:
            groups.setdefault(key, []).append(i)
    for i in live:
        peers = groups.get(i.get("patternKey") or "", [])
        i["seenAlsoAt"] = sorted({o["company"] for o in peers if o["company"] != i["company"]})
        for key in i["_valid"]:
            fit = i["fit"][key]
            if i["seenAlsoAt"]:
                fit["confidence"] = 3
            fit["priority"] = fit["value"] * EFFORT_WEIGHT[fit["effort"]] * fit["confidence"]
            fit["tier"] = tier_of(fit)
    return live


def ranked(ideas, product):
    rows = [(i, i["fit"][product]) for i in ideas if product in i["_valid"]]
    return sorted(rows, key=lambda r: (TIER_ORDER[r[1]["tier"]], -r[1]["priority"], -r[1]["value"], r[0]["id"]))


def cell(text):
    return str(text).replace("|", "/").replace("\n", " ")


def csv_safe(x):
    s = str(x)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def write(folder, ideas, products):
    lines = ["# Idea ledger", "", "Generated by `ledger.py` from `runs/`. Do not edit by hand.", ""]
    for product in products:
        lines += [f"## {product}", "",
                  "| tier | priority | id | idea | company | value | effort | conf. | status | seen also at | flags |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for idea, fit in ranked(ideas, product):
            lines.append("| " + " | ".join(cell(x) for x in (
                fit["tier"], fit["priority"], idea["id"], idea.get("idea", ""), idea["company"], fit["value"],
                fit["effort"], fit["confidence"], fit["status"], ", ".join(idea["seenAlsoAt"]) or "-",
                ", ".join(fit["flags"]) or "-")) + " |")
        lines.append("")
    (folder / "LEDGER.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    with open(folder / "ledger.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["product", "tier", "priority", "id", "idea", "pattern", "company", "lens", "researched",
                    "value", "effort", "confidence", "status", "ref", "flags", "seenAlsoAt", "memo"])
        for product in products:
            for idea, fit in ranked(ideas, product):
                w.writerow([csv_safe(x) for x in (
                    product, fit["tier"], fit["priority"], idea["id"], idea.get("idea", ""), idea.get("pattern", ""),
                    idea["company"], idea.get("lens", ""), idea["researched"], fit["value"], fit["effort"],
                    fit["confidence"], fit["status"], fit["ref"] or "", ";".join(fit["flags"]),
                    ";".join(idea["seenAlsoAt"]), idea.get("memo") or "")])


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        return 2
    folder = Path(argv[0])
    if not folder.is_dir():
        print(f"ledger: {folder} is not a folder", file=sys.stderr)
        return 2
    ideas, products, problems = load(folder)
    live = link(ideas, problems) if not problems else []
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    write(folder, live, products)
    by_company = {}
    for i in live:
        by_company[i["company"]] = by_company.get(i["company"], 0) + 1
    print(json.dumps({"ideas": len(live), "superseded": len(ideas) - len(live), "products": products,
                      "byCompany": by_company, "wrote": ["LEDGER.md", "ledger.csv"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
