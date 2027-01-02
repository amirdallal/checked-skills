#!/usr/bin/env python3
"""Check that a .docx renders right-to-left text the way Word reads it.

  python scripts/check_rtl.py FILE.docx [--strict] [--allow-left]

Reads the body, headers, footers, notes and comments, with settings inherited from styles.xml (direct, character
style, paragraph style chain, document defaults) and fonts from the theme. A paragraph is right-to-left when its first
strong letter is Hebrew, Arabic or another right-to-left script (the Unicode rule): an English paragraph quoting a
Hebrew name is fine.

  error    a right-to-left paragraph has no w:bidi, so it reads left to right
  warning  a w:bidi paragraph is aligned "right" or "end": Word shows it LEFT-aligned (alignment is logical in a
           bidi paragraph; measured in Word 16). Right for a date or signature placed on the left on purpose:
           --allow-left turns these into notes
  warning  a run with right-to-left letters in a right-to-left paragraph lacks w:rtl
  warning  a w:rtl run sets bold, italic or size without the matching complex-script twin (w:bCs, w:iCs, w:szCs)
           or with a different value: Word formats every character of a w:rtl run with the twin only
  warning  a w:rtl run names a font for Latin letters only (w:ascii without w:cs): Word shows its right-to-left
           letters in another font, the one a style, the defaults or the theme gives them
  warning  a w:rtl run has no complex-script language (w:lang w:bidi), one of another script, or one without a
           region: Word can reorder a date. What a missing language does depends on the PC that opens the file
  warning  a table whose own cells hold right-to-left paragraphs lacks w:bidiVisual (first column on the left)

Not checked: section direction, table-style formatting, whether a named font is installed or has the letters, which
language Arabic script is written in (Persian tagged as Arabic passes), and how any program other than Word reads
these settings. fix_rtl.py, beside this script, repairs most of what it finds, in a new file.

Exit 0: no errors (warnings allowed unless --strict). 1: errors, or warnings with --strict. 2: not a readable
.docx (Strict Open XML included). It reads only. Standard library only.
"""
import argparse
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the installed skill
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rtl_model import UNREADABLE, W, has_rtl, load, para_text, walk  # noqa: E402
from rtl_rules import check  # noqa: E402


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("docx")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    ap.add_argument("--allow-left", action="store_true",
                    help='report bidi paragraphs aligned "right"/"end" as notes: they are meant to sit on the left')
    a = ap.parse_args(argv)
    getattr(sys.stdout, "reconfigure", lambda **_: None)(encoding="utf-8", errors="backslashreplace")
    try:
        with zipfile.ZipFile(a.docx) as z:
            styles, parts = load(z)
    except UNREADABLE as e:
        print(f"check_rtl: cannot read {a.docx}: {e}", file=sys.stderr)
        return 2
    counts = {"error": 0, "warning": 0, "note": 0}
    for f in check(styles, parts):
        level = "note" if a.allow_left and f.kind == "alignment" else f.level
        counts[level] += 1
        print(f'{f.part}: {f.where}: {level}: {f.message}: "{f.text}"')
    if not any(has_rtl(para_text(p)) for _, root in parts for p in walk(root) if p.tag == W + "p"):
        print("check_rtl: no right-to-left text found; nothing to check")
    notes = f", {counts['note']} note(s)" if counts["note"] else ""
    print(f"check_rtl: {counts['error']} error(s), {counts['warning']} warning(s){notes} in {len(parts)} part(s)")
    return 1 if counts["error"] or (a.strict and counts["warning"]) else 0


if __name__ == "__main__":
    sys.exit(run())
