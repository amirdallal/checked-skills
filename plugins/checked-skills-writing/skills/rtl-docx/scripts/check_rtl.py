#!/usr/bin/env python3
"""Check that a .docx renders right-to-left text the way Word reads it.

  python scripts/check_rtl.py FILE.docx [--strict] [--allow-left]

Reads the body, headers, footers, notes and comments, with settings inherited from styles.xml (direct, character
style, paragraph style chain, document defaults). A paragraph is right-to-left when its first strong letter is
Hebrew, Arabic or another right-to-left script (the Unicode rule): an English paragraph quoting a Hebrew name is fine.

  error    a right-to-left paragraph has no w:bidi, so it reads left to right
  warning  a w:bidi paragraph is aligned "right" or "end": Word shows it LEFT-aligned (alignment is logical in a
           bidi paragraph; measured in Word 16). Right for a date or signature placed on the left on purpose:
           --allow-left turns these into notes
  warning  a run with right-to-left letters in a right-to-left paragraph lacks w:rtl
  warning  a w:rtl run sets bold, italic or size without the matching complex-script twin (w:bCs, w:iCs, w:szCs)
           or with a different value: Word formats every character of a w:rtl run with the twin only
  warning  a table whose own cells hold right-to-left paragraphs lacks w:bidiVisual (first column on the left)

Not checked: section direction, the w:lang bidi tag, the complex-script font, table-style formatting, and how any
program other than Word reads alignment.

Exit 0: no errors (warnings allowed unless --strict). 1: errors, or warnings with --strict. 2: not a readable
.docx (Strict Open XML included). It reads only. Standard library only.
"""
import argparse
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
STRICT_NS = "http://purl.oclc.org/ooxml/wordprocessingml/main"
MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
PARTS = ("document", "header", "footer", "footnotes", "endnotes", "comments")
TWINS = (("b", "bCs", "bold"), ("i", "iCs", "italic"), ("sz", "szCs", "size"))
MAX_PART = 200 * 1024 * 1024


def strong(ch):
    """'R' for a right-to-left letter, 'L' for a left-to-right one, None for digits, punctuation and spaces."""
    d = unicodedata.bidirectional(ch)
    return "R" if d in ("R", "AL") else "L" if d == "L" else None


def has_rtl(text):
    return any(strong(c) == "R" for c in text)


def first_strong(text):
    return next((s for s in map(strong, text) if s), None)


def on(el):
    """An OOXML on/off element: present and not w:val=false/0/off."""
    return el is not None and el.get(W + "val", "true") not in ("false", "0", "off")


def walk(el, stop):
    """Descendants of el in document order, not entering mc:Fallback copies or any element whose tag is in stop."""
    for child in el:
        if child.tag == MC_FALLBACK:
            continue
        yield child
        if child.tag not in stop:
            yield from walk(child, stop)


def own_runs(p):
    """Runs of p itself (through hyperlinks, fields, content controls), not those of text boxes inside a run."""
    return [el for el in walk(p, {W + "r", W + "p", W + "tbl"}) if el.tag == W + "r"]


def run_text(r):
    return "".join(t.text or "" for t in r.findall(W + "t"))


def para_text(p):
    return "".join(run_text(r) for r in own_runs(p))


def own_paragraphs(tbl):
    """Paragraphs in tbl's own cells, not in tables nested inside them."""
    return [el for el in walk(tbl, {W + "p", W + "tbl"}) if el.tag == W + "p"]


def style_id(props, tag):
    el = props.find(W + tag) if props is not None else None
    return el.get(W + "val") if el is not None else None


class Styles:
    """Settings inherited from styles.xml: paragraph styles (with basedOn), character styles, document defaults."""

    def __init__(self, root):
        self.styles, self.default_para, self.doc_ppr, self.doc_rpr = {}, None, None, None
        if root is None:
            return
        self.doc_ppr = root.find(f"{W}docDefaults/{W}pPrDefault/{W}pPr")
        self.doc_rpr = root.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
        for st in root.findall(f"{W}style"):
            based = st.find(W + "basedOn")
            self.styles[st.get(W + "styleId")] = (st.find(W + "pPr"), st.find(W + "rPr"),
                                                   based.get(W + "val") if based is not None else None)
            if st.get(W + "type") == "paragraph" and st.get(W + "default") in ("1", "true"):
                self.default_para = st.get(W + "styleId")

    def chain(self, sid):
        seen, out = set(), []
        while sid and sid in self.styles and sid not in seen:
            seen.add(sid)
            out.append(self.styles[sid])
            sid = self.styles[sid][2]
        return out

    def para_style(self, ppr):
        return style_id(ppr, "pStyle") or self.default_para

    def p_prop(self, ppr, tag):
        """The nearest paragraph property: direct pPr, the paragraph style chain, document defaults."""
        layers = [ppr] + [s[0] for s in self.chain(self.para_style(ppr))] + [self.doc_ppr]
        return self._first(layers, tag)

    def r_prop(self, rpr, ppr, tag):
        """The nearest run property: direct rPr, the character style chain, the paragraph style chain, defaults."""
        layers = ([rpr] + [s[1] for s in self.chain(style_id(rpr, "rStyle"))]
                  + [s[1] for s in self.chain(self.para_style(ppr))] + [self.doc_rpr])
        return self._first(layers, tag)

    @staticmethod
    def _first(layers, tag):
        found = (props.find(W + tag) for props in layers if props is not None)
        return next((el for el in found if el is not None), None)


def snippet(s, n=40):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1] + "..."


def check_part(name, root, styles, report, allow_left):
    """Check one part. Returns True when it holds right-to-left text."""
    found, nodes = False, list(walk(root, set()))
    paragraphs = [el for el in nodes if el.tag == W + "p"]
    for t_no, tbl in enumerate((el for el in nodes if el.tag == W + "tbl"), 1):
        rtl_texts = [t for t in map(para_text, own_paragraphs(tbl)) if first_strong(t) == "R"]
        if rtl_texts:
            tpr = tbl.find(W + "tblPr")
            if tpr is None or not on(tpr.find(W + "bidiVisual")):
                report("warning", name, f"table {t_no}", "right-to-left text in a table without w:bidiVisual: the "
                       "first column shows on the left; set the table right-to-left", snippet(rtl_texts[0]))
    for p_no, p in enumerate(paragraphs, 1):
        text, where, ppr = para_text(p), f"paragraph {p_no}", p.find(W + "pPr")
        bidi = on(styles.p_prop(ppr, "bidi"))
        found = found or has_rtl(text)
        if not bidi and first_strong(text) == "R":
            report("error", name, where, "right-to-left text in a paragraph without w:bidi: it reads left to right",
                   snippet(text))
        if bidi and has_rtl(text):
            jc = styles.p_prop(ppr, "jc")
            if jc is not None and jc.get(W + "val") in ("right", "end"):
                val = jc.get(W + "val")
                report("note" if allow_left else "warning", name, where,
                       f'bidi paragraph aligned "{val}": Word shows it LEFT-aligned; remove the alignment (or use '
                       "left/start) to align it right, or keep it if the left is meant", snippet(text))
        for r in own_runs(p):
            rtext = run_text(r)
            if not rtext.strip():
                continue
            rpr = r.find(W + "rPr")
            rtl = on(styles.r_prop(rpr, ppr, "rtl"))
            if has_rtl(rtext) and not rtl and (bidi or first_strong(text) == "R"):
                report("warning", name, where, "a run with right-to-left letters lacks w:rtl (add it with the "
                       "complex-script twins of its formatting)", snippet(rtext))
            if not rtl:
                continue
            for plain, twin, label in TWINS:
                el = styles.r_prop(rpr, ppr, plain)
                if el is None or (plain != "sz" and not on(el)):
                    continue
                tw = styles.r_prop(rpr, ppr, twin)
                if tw is None or (plain != "sz" and not on(tw)):
                    report("warning", name, where, f"{label} set (w:{plain}) on a w:rtl run without w:{twin}: Word "
                           f"does not apply it to this run", snippet(rtext))
                elif plain == "sz" and tw.get(W + "val") != el.get(W + "val"):
                    report("warning", name, where, f"w:szCs {tw.get(W + 'val')} differs from w:sz "
                           f"{el.get(W + 'val')}: a w:rtl run shows at w:szCs", snippet(rtext))
    return found


def read_parts(path):
    """styles.xml root (or None) and [(name, root)] of the parts to check. Raises ValueError when unreadable."""
    def load(z, n):
        if z.getinfo(n).file_size > MAX_PART:
            raise ValueError(f"{n} is larger than {MAX_PART // 2**20} MB")
        data = z.read(n)
        if b"<!DOCTYPE" in data[:4096]:
            raise ValueError(f"{n} declares a DOCTYPE, which a Word file never does")
        return ET.fromstring(data)

    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "word/document.xml" not in names:
            raise ValueError("no word/document.xml")
        doc = load(z, "word/document.xml")
        if doc.tag.startswith("{" + STRICT_NS):
            raise ValueError("Strict Open XML file; save it as a standard Word document (.docx) and check again")
        styles = load(z, "word/styles.xml") if "word/styles.xml" in names else None
        parts = [("word/document.xml", doc)]
        for n in sorted(names):
            base = n[5:-4] if n.startswith("word/") and n.endswith(".xml") and "/" not in n[5:] else ""
            if base != "document" and base.rstrip("0123456789") in PARTS:
                parts.append((n, load(z, n)))
    return styles, parts


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("docx")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    ap.add_argument("--allow-left", action="store_true",
                    help='report bidi paragraphs aligned "right"/"end" as notes: they are meant to sit on the left')
    a = ap.parse_args(argv)
    getattr(sys.stdout, "reconfigure", lambda **_: None)(encoding="utf-8", errors="backslashreplace")
    try:
        styles_root, parts = read_parts(a.docx)
    except (OSError, zipfile.BadZipFile, ET.ParseError, ValueError, KeyError) as e:
        print(f"check_rtl: cannot read {a.docx}: {e}", file=sys.stderr)
        return 2
    styles = Styles(styles_root)
    counts = {"error": 0, "warning": 0, "note": 0}

    def report(level, part, where, message, text):
        counts[level] += 1
        print(f"{part}: {where}: {level}: {message}: \"{text}\"")

    if not [check_part(name, root, styles, report, a.allow_left) for name, root in parts].count(True):
        print("check_rtl: no right-to-left text found; nothing to check")
    notes = f", {counts['note']} note(s)" if counts["note"] else ""
    print(f"check_rtl: {counts['error']} error(s), {counts['warning']} warning(s){notes} in {len(parts)} part(s)")
    return 1 if counts["error"] or (a.strict and counts["warning"]) else 0


if __name__ == "__main__":
    sys.exit(run())
