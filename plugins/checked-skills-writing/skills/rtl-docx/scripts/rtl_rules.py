"""The right-to-left rules: what is wrong in a .docx, and the settings that repair it.

Shared by check_rtl.py (prints the findings) and fix_rtl.py (applies their edits); not run by itself. Each rule is
described in check_rtl.py. Standard library only.
"""
from typing import NamedTuple, Optional

from rtl_model import (W, first_strong, has_rtl, language_script, mostly_rtl, nearest, nearest_attr, on, own_paragraphs,
                       own_runs, para_text, run_text, scripts_of, split_language, walk, without_marks)

TWINS = (("b", "bCs", "bold"), ("i", "iCs", "italic"), ("sz", "szCs", "size"))
ON = {"val": None}  # an on/off element is on when it has no w:val
# The region Word expects behind a language written without one. Any region of the language would do.
REGIONS = {"he": "he-IL", "iw": "he-IL", "yi": "yi-001", "ji": "yi-001", "ar": "ar-SA", "fa": "fa-IR", "ur": "ur-PK",
           "ps": "ps-AF", "prs": "prs-AF", "ug": "ug-CN"}


class Finding(NamedTuple):
    part: str
    where: str
    level: str
    kind: str  # direction, alignment, run, twin, font, language or table
    message: str
    text: str
    el: object  # the w:p, w:r or w:tbl it is about
    # {element: {attribute: value, or None to remove it}} to write in the properties of el. Empty: only the author knows.
    edits: dict
    script: Optional[str] = None  # of the language to fill in; None when a named language would not settle it
    tagged: Optional[str] = None  # the language already written, when it lacks only its region


def snippet(s, n=40):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1] + "..."


def keep_side(props):
    """The edit that keeps an alignment written on a paragraph or table on its side of the page once it is mirrored.

    "start" is left alone: it means the side where the text begins, which is what mirroring changes."""
    jc = props.find(W + "jc") if props is not None else None
    other = {"left": "right", "right": "left", "end": "left"}.get(jc.get(W + "val")) if jc is not None else None
    return {"jc": {"val": other}} if other else {}


def table_findings(tbl, add):
    cells = [para_text(p) for p in own_paragraphs(tbl)]
    texts = [t for t in cells if first_strong(t) == "R"]
    tpr = tbl.find(W + "tblPr")
    # a table that is mostly English may only quote some names: its author decides
    edits = {"bidiVisual": ON, **keep_side(tpr)} if mostly_rtl("".join(cells)) else {}
    if texts and (tpr is None or not on(tpr.find(W + "bidiVisual"))):
        add("warning", "table", "right-to-left text in a table without w:bidiVisual: the first column shows on the left; "
            "set the table right-to-left", texts[0], tbl, edits)


def paragraph_findings(p, styles, doc_scripts, add):
    text, ppr = para_text(p), p.find(W + "pPr")
    layers = styles.para_layers(ppr)
    bidi = on(nearest(layers, "bidi")[0])
    jc = nearest(layers, "jc")[0]
    side = jc.get(W + "val") if jc is not None else None
    clear = bidi or mostly_rtl(text)  # an English sentence can open with a Hebrew word: its author decides
    if not bidi and first_strong(text) == "R":
        # An inherited "right" has to be answered on the paragraph; an inherited "left" is a template's default, not
        # a choice about this paragraph, so the text moves to the right with its direction.
        keep = keep_side(ppr) or ({"jc": {"val": "left"}} if side in ("right", "end") else {})
        add("error", "direction", "right-to-left text in a paragraph without w:bidi: it reads left to right", text, p,
            {"bidi": ON, **keep} if clear else {})
    if bidi and has_rtl(text) and side in ("right", "end"):
        add("warning", "alignment", f'bidi paragraph aligned "{side}": Word shows it LEFT-aligned; remove the alignment '
            "(or use left/start) to align it right, or keep it if the left is meant", text, p, {})
    for r in own_runs(p):
        rtext = run_text(r)
        if not rtext.strip():
            continue
        run = styles.run_layers(r.find(W + "rPr"), ppr)
        if on(nearest(run, "rtl")[0]):
            twin_findings(r, rtext, run, add)
            font_findings(r, rtext, run, styles, add)
            language_findings(r, rtext, run, scripts_of(text) or doc_scripts, add)
        elif has_rtl(rtext) and (bidi or first_strong(text) == "R"):
            add("warning", "run", "a run with right-to-left letters lacks w:rtl (add it with the complex-script twins of "
                "its formatting)", rtext, r, {"rtl": ON} if clear else {})


def twin_findings(r, text, run, add):
    """Bold, italic or size that misses its twin. A twin written in the same or a nearer layer than the plain setting is
    the author's own choice: reported, with nothing to apply."""
    for plain, twin, label in TWINS:
        (el, at), (tw, tw_at) = nearest(run, plain), nearest(run, twin)
        if el is None or (plain != "sz" and not on(el)):
            continue
        value = el.get(W + "val")
        edits = {twin: {"val": value} if plain == "sz" else ON} if tw is None or tw_at > at else {}
        if tw is None or (plain != "sz" and not on(tw)):
            add("warning", "twin", f"{label} set (w:{plain}) on a w:rtl run without w:{twin}: Word does not apply it to "
                "this run", text, r, edits)
        elif plain == "sz" and tw.get(W + "val") != value:
            add("warning", "twin", f"w:szCs {tw.get(W + 'val')} differs from w:sz {value}: a w:rtl run shows at w:szCs",
                text, r, edits)


def font_findings(r, text, run, styles, add):
    """A font named for Latin letters, where the one for right-to-left letters is missing or comes from farther away.
    A farther one that is named outright (not through the theme) may be meant: reported, with nothing to apply."""
    scripts = scripts_of(text)
    if not scripts:
        return

    def font(theme_name, name):
        """(the theme name or None, the font or None, the layer)"""
        which, value, at = nearest_attr(run, "rFonts", (theme_name, name))
        return (value, styles.theme_font(value, scripts[0]), at) if which == theme_name else (None, value, at)

    (latin_theme, latin, at), (cs_theme, cs, cs_at) = font("asciiTheme", "ascii"), font("cstheme", "cs")
    if latin is None or (cs_at is not None and cs_at <= at) or latin == cs:
        return
    partner = ("major" if latin_theme.startswith("major") else "minor") + "Bidi" if latin_theme else None
    if partner and partner == cs_theme:
        return
    if cs and not cs_theme:
        edits = {}
    elif partner and styles.theme_font(partner, scripts[0]):
        edits = {"rFonts": {"cstheme": partner}}
    else:
        edits = {"rFonts": {"cs": latin}}
    add("warning", "font", f'font "{latin}" is set for Latin letters only (w:ascii without w:cs): Word shows these letters '
        + (f'in "{cs}"' if cs else "in another font"), text, r, edits)


def language_findings(r, text, run, around, add):
    """No complex-script language, one of another script, or one without a region. A run without letters is judged only
    when it has digits (a date), by the one script of the text around it."""
    scripts = scripts_of(text)
    if not scripts:
        if first_strong(without_marks(text)) or len(around) != 1 or not any(c.isdigit() for c in text):
            return
        scripts = around
    tag = nearest_attr(run, "lang", ("bidi",))[1]
    script, edits, tagged = scripts[0], {}, None
    if tag is None:
        message = ("no complex-script language (w:lang w:bidi) on a w:rtl run: Word falls back to a default of the PC that "
                   "opens it, which can reorder a date")
    elif language_script(tag) not in scripts and (script != "Other" or language_script(tag)):
        message = (f'language "{tag}" on a w:rtl run belongs to another script: Word can reorder a date (a Hebrew 12/05/2031 '
                   "showed as 2031/05/12)")
    elif language_script(tag) and not split_language(tag)[2]:
        full, tagged = REGIONS.get(tag.lower()), tag
        edits = {"lang": {"bidi": full}} if full else {}
        message = (f'language "{tag}" on a w:rtl run names no region: Word did not recognise it; '
                   + (f'write "{full}" or another region' if full else "add one"))
    else:
        return
    # one language cannot serve two scripts, and for other scripts no languages are known here
    add("warning", "language", message, text, r, edits, script if len(scripts) == 1 and script != "Other" else None, tagged)


def check(styles, parts):
    """Every finding in [(part name, root)], the tables of a part before its paragraphs."""
    findings, trees = [], [(part, list(walk(root))) for part, root in parts]
    doc_scripts = scripts_of("".join(para_text(el) for _, nodes in trees for el in nodes if el.tag == W + "p"))
    for part, nodes in trees:
        def add(level, kind, message, text, el, edits, script=None, tagged=None):
            findings.append(Finding(part, where, level, kind, message, snippet(text), el, edits, script, tagged))

        for n, tbl in enumerate((el for el in nodes if el.tag == W + "tbl"), 1):
            where = f"table {n}"
            table_findings(tbl, add)
        for n, p in enumerate((el for el in nodes if el.tag == W + "p"), 1):
            where = f"paragraph {n}"
            paragraph_findings(p, styles, doc_scripts, add)
    return findings
