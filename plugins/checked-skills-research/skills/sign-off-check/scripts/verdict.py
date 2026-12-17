"""Check that a sign-off review's grades, evidence and verdict agree, and print the report.

Usage: python verdict.py review.json [--report]
Exit 0 when the review is consistent, 1 with a list of problems, 2 on a bad file or usage.
Standard library only. The JSON shape is in references/report-template.md.
"""
import json
import sys

STATUSES = ("holds", "contradicted", "unchecked")
GRADES = ("stops", "shapes", "aside")
VERDICTS = {"ready": "Ready to sign", "fix-first": "Sign after fixes", "not-ready": "Not ready"}
STAKES = ("normal", "high")
MAX_ASIDES = 3
FLAGS = {"--report"}


def text(value):
    return isinstance(value, str) and value.strip() != ""


def items(review, key):
    value = review.get(key)
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def is_open(finding):
    return finding.get("fixed") is not True


def computed_verdict(review):
    """The verdict rules in references/grading.md, in order."""
    load = [c for c in items(review, "claims") if c.get("load_bearing") is True]
    open_grades = {f.get("grade") for f in items(review, "findings") if is_open(f)}
    unchecked = any(c.get("status") == "unchecked" for c in load)
    if "stops" in open_grades or any(c.get("status") == "contradicted" for c in load):
        return "not-ready"
    if unchecked and review.get("stakes") == "high":
        return "not-ready"
    if "shapes" in open_grades or unchecked:
        return "fix-first"
    return "ready"


def check_claims(review, out, ids):
    claims = review.get("claims")
    if not isinstance(claims, list) or not claims:
        out.append("claims must be a non-empty list: a review with no claims checked nothing")
        return
    for n, c in enumerate(claims, 1):
        if not isinstance(c, dict) or not text(c.get("id")):
            out.append(f"claim {n}: must be an object with an id")
            continue
        cid = c["id"]
        if cid in ids:
            out.append(f"{cid}: duplicate id")
        ids.add(cid)
        if not text(c.get("text")):
            out.append(f"{cid}: text is empty")
        if c.get("original") is not None and not text(c.get("original")):
            out.append(f"{cid}: original, when given, is the artifact's own wording")
        status = c.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            out.append(f"{cid}: status must be one of {', '.join(STATUSES)}")
        elif not text(c.get("evidence")):
            what = "why it could not be checked" if status == "unchecked" else "a pointer to the evidence read"
            out.append(f"{cid}: {status} needs {what}")
        if not isinstance(c.get("load_bearing"), bool):
            out.append(f"{cid}: load_bearing must be true or false")
    if not any(isinstance(c, dict) and c.get("load_bearing") is True for c in claims):
        out.append("no claim is load-bearing: name at least the claim the decision rests on")


def check_findings(review, out, ids):
    findings = review.get("findings")
    if not isinstance(findings, list):
        out.append("findings must be a list")
        return {}
    claim_ids = {c.get("id") for c in items(review, "claims")}
    named = {}  # claim id -> set of open grades naming it
    for n, f in enumerate(findings, 1):
        if not isinstance(f, dict) or not text(f.get("id")):
            out.append(f"finding {n}: must be an object with an id")
            continue
        fid = f["id"]
        if fid in ids:
            out.append(f"{fid}: duplicate id")
        ids.add(fid)
        grade = f.get("grade")
        if not isinstance(grade, str) or grade not in GRADES:
            out.append(f"{fid}: grade must be one of {', '.join(GRADES)}")
        if not text(f.get("what")):
            out.append(f"{fid}: what is empty")
        if grade in ("stops", "shapes"):
            if not text(f.get("consequence")):
                out.append(f"{fid}: a {grade} finding must say what it changes about the decision")
            if not text(f.get("evidence")):
                out.append(f"{fid}: a {grade} finding needs evidence")
        if "fixed" in f and not isinstance(f["fixed"], bool):
            out.append(f"{fid}: fixed must be true or false")
        claim = f.get("claim")
        if claim is not None:
            if not isinstance(claim, str) or claim not in claim_ids:
                out.append(f"{fid}: claim must be the id of a listed claim")
            else:
                named.setdefault(claim, set()).add(grade)
    asides = sum(1 for f in findings if isinstance(f, dict) and f.get("grade") == "aside")
    if asides > MAX_ASIDES:
        out.append(f"{asides} asides: keep at most {MAX_ASIDES} and fold the rest into one line")
    return named


def problems(review):
    if not isinstance(review, dict):
        return ["the review must be a JSON object"]
    out, ids = [], set()
    for key in ("artifact", "decision", "would_change", "holds_up", "reviewed_how"):
        if not text(review.get(key)):
            out.append(f"{key} is missing or empty")
    if not isinstance(review.get("independent"), bool):
        out.append("independent must be true or false")
    if review.get("round") not in (1, 2) or isinstance(review.get("round"), bool):
        out.append("round must be 1 or 2: there is no third round")
    if review.get("stakes", "normal") not in STAKES:
        out.append(f"stakes must be one of {', '.join(STAKES)}")
    check_claims(review, out, ids)
    named = check_findings(review, out, ids)
    for c in items(review, "claims"):
        cid, status, load = c.get("id"), c.get("status"), c.get("load_bearing") is True
        grades = named.get(cid, set())
        if status == "contradicted" and not grades:
            out.append(f"{cid}: a contradicted claim needs a finding that names it")
        if status == "contradicted" and load and "stops" not in grades:
            out.append(f"{cid}: a contradicted load-bearing claim needs a stops finding that names it")
        if status == "unchecked" and load and not grades & {"stops", "shapes"}:
            out.append(f"{cid}: an unchecked load-bearing claim needs a stops or shapes finding that names it")
    findings = review.get("findings") if isinstance(review.get("findings"), list) else []
    checked = review.get("checked")
    if checked is not None and not (isinstance(checked, list) and all(text(x) for x in checked)):
        out.append("checked must be a list of what was looked at")
    if review.get("none_found") is True and findings:
        out.append("none_found cannot be true when there are findings")
    if not findings:
        if review.get("none_found") is not True:
            out.append("no findings: set none_found to true and list what was checked")
        elif not (isinstance(checked, list) and checked):
            out.append("none_found needs a checked list of what was looked at")
    stated = review.get("verdict")
    if not isinstance(stated, str) or stated not in VERDICTS:
        out.append(f"verdict must be one of {', '.join(VERDICTS)}")
    elif not out and stated != computed_verdict(review):
        out.append(f"verdict is {stated} but the grades and claims give {computed_verdict(review)}")
    return out


def line(value):
    """One line of plain text: no line breaks, so a field cannot start a heading or a fake verdict line."""
    return " ".join(str(value).split())


def cell(value):
    return line(value).replace("\\", "\\\\").replace("|", "\\|")


def report(review):
    out = [f"# Sign-off check: {line(review['artifact'])}", "",
           f"**Decision:** {line(review['decision'])}",
           f"**Verdict:** {VERDICTS[review['verdict']]}",
           f"**What would change it:** {line(review['would_change'])}", "",
           "## Claims", "", "| # | Claim | Load-bearing | Status | Evidence |", "|---|---|---|---|---|"]
    for c in review["claims"]:
        claim = cell(c["text"]) + (f" (was: {cell(c['original'])})" if text(c.get("original")) else "")
        out.append(f"| {cell(c['id'])} | {claim} | {'yes' if c['load_bearing'] else 'no'} | {c['status']} "
                   f"| {cell(c['evidence'])} |")
    out += ["", "## Findings"]
    for grade, title in (("stops", "Stops"), ("shapes", "Shapes"), ("aside", "Asides")):
        out += ["", f"### {title}"]
        rows = [f for f in review["findings"] if f["grade"] == grade]
        if not rows:
            out.append("- none found")
        for f in rows:
            entry = f"- **{line(f['id'])}**"
            if f.get("claim"):
                entry += f" ({line(f['claim'])})"
            if f.get("fixed") is True:
                entry += " (fixed)"
            entry += f" {line(f['what']).rstrip('.')}."
            if text(f.get("consequence")):
                entry += f" *Consequence:* {line(f['consequence'])}"
            if text(f.get("evidence")):
                entry += f" *Evidence:* {line(f['evidence'])}"
            out.append(entry)
    if review.get("none_found") is True:
        out += ["", "Checked: " + "; ".join(line(x) for x in review["checked"])]
    who = "an independent reviewer" if review["independent"] else "the same session, not independently"
    out += ["", "## What holds up", line(review["holds_up"]), "", "## How this was reviewed",
            f"Round {review['round']} of at most 2, by {who}"
            + (", high stakes" if review.get("stakes") == "high" else "") + f". {line(review['reviewed_how'])}"]
    return "\n".join(out) + "\n"


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    if len(args) != 1 or set(flags) - FLAGS:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8-sig") as fh:
            review = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"verdict: cannot read {args[0]}: {exc}", file=sys.stderr)
        return 2
    found = problems(review)
    if found:
        print("\n".join(f"- {p}" for p in found))
        return 1
    if "--report" in flags:
        sys.stdout.write(report(review))
    else:
        print(json.dumps({"verdict": review["verdict"], "claims": len(review["claims"]),
                          "open": sum(1 for f in review["findings"] if is_open(f))}))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.exit(main(sys.argv[1:]))
