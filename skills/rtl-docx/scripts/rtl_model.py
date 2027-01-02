"""What Word reads in a .docx: its parts, text direction, inherited settings, fonts and languages.

Shared by check_rtl.py and fix_rtl.py; not run by itself. Standard library only.
"""
import struct
import unicodedata
import zipfile
import zlib
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
STRICT_NS = "http://purl.oclc.org/ooxml/wordprocessingml/main"
MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
DOCUMENT, STYLES, THEME = "word/document.xml", "word/styles.xml", "word/theme/theme1.xml"
PARTS = ("document", "header", "footer", "footnotes", "endnotes", "comments")
MAX_PART, MAX_TOTAL = 200 * 2**20, 500 * 2**20  # unpacked bytes: of one part, and of all the parts a script reads
DOCTYPES = ["<!DOCTYPE".encode(e) for e in ("utf-8", "utf-16-le", "utf-16-be")]
# What opening a damaged, encrypted or foreign file raises (RuntimeError: an encrypted entry, unknown compression).
UNREADABLE = (OSError, EOFError, ET.ParseError, LookupError, RuntimeError, ValueError, struct.error,
              zipfile.BadZipFile, zlib.error)

MARKS = "\u200e\u200f\u061c"  # LEFT-TO-RIGHT MARK, RIGHT-TO-LEFT MARK, ARABIC LETTER MARK
HEBREW = {"he", "iw", "yi", "ji", "lad"}
ARABIC = {"ar", "fa", "ur", "ps", "sd", "ug", "ckb", "prs", "pnb", "ks", "lrc", "mzn", "glk", "bal", "azb", "skr",
          "arz", "ary", "arq", "aeb", "apc", "acm", "ajp"}
# Languages written in more than one script, where the region alone says it is the Arabic one.
ARABIC_BY_REGION = {("ku", "iq"), ("ku", "ir"), ("pa", "pk"), ("az", "ir"), ("uz", "af")}


# --- text -----------------------------------------------------------------------------------------------------------

def strong(ch):
    """'R' for a right-to-left letter, 'L' for a left-to-right one, None for digits, punctuation and spaces."""
    d = unicodedata.bidirectional(ch)
    return "R" if d in ("R", "AL") else "L" if d == "L" else None


def has_rtl(text):
    return any(strong(c) == "R" for c in text)


def mostly_rtl(text):
    """True when right-to-left letters are at least as many as left-to-right ones."""
    letters = [s for s in map(strong, text) if s]
    return letters.count("R") * 2 >= len(letters)


def first_strong(text):
    return next((s for s in map(strong, text) if s), None)


def without_marks(text):
    """text without its invisible direction marks. They have a direction, as letters do, but no script or language."""
    return "".join(c for c in text if c not in MARKS)


def scripts_of(text):
    """The scripts of the right-to-left letters in text, in order of appearance: "Hebr", "Arab" or "Other"."""
    found = []
    for ch in without_marks(text):
        if strong(ch) == "R":
            name = unicodedata.name(ch, "")
            script = "Hebr" if name.startswith("HEBREW") else "Arab" if name.startswith("ARABIC") else "Other"
            if script not in found:
                found.append(script)
    return found


def split_language(tag):
    """(language, script or None, region or None) of a language tag, in lower case: "pa-Arab-PK" is pa, arab, pk."""
    first, *rest = tag.lower().split("-")
    script = rest.pop(0) if rest and len(rest[0]) == 4 and rest[0].isalpha() else None
    region = next((s for s in rest[:1] if (len(s) == 2 and s.isalpha()) or (len(s) == 3 and s.isdigit())), None)
    return first, script, region


def language_script(tag):
    """"Hebr" or "Arab" when the language of a tag is written in that script, else None."""
    first, script, region = split_language(tag)
    if script:
        return {"hebr": "Hebr", "arab": "Arab"}.get(script)
    if first in HEBREW:
        return "Hebr"
    return "Arab" if first in ARABIC or (first, region) in ARABIC_BY_REGION else None


# --- the tree -------------------------------------------------------------------------------------------------------

def walk(root, stop=()):
    """Descendants of root in document order, not entering mc:Fallback copies or any element whose tag is in stop."""
    stack = [iter(root)]
    while stack:
        child = next(stack[-1], None)
        if child is None:
            stack.pop()
        elif child.tag != MC_FALLBACK:
            yield child
            if child.tag not in stop:
                stack.append(iter(child))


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


def on(el):
    """An OOXML on/off element: present and not w:val=false/0/off."""
    return el is not None and el.get(W + "val", "true") not in ("false", "0", "off")


# --- inherited settings ---------------------------------------------------------------------------------------------

def nearest(layers, tag):
    """(element, layer number) of the nearest layer that holds w:tag; (None, None) when none does."""
    for n, props in enumerate(layers):
        el = props.find(W + tag) if props is not None else None
        if el is not None:
            return el, n
    return None, None


def nearest_attr(layers, tag, names):
    """(name, value, layer number) of the nearest w:tag with one of the attributes. In a layer, the first name wins."""
    for n, props in enumerate(layers):
        el = props.find(W + tag) if props is not None else None
        for name in names if el is not None else ():
            if el.get(W + name):
                return name, el.get(W + name), n
    return None, None, None


class Styles:
    """Settings inherited from styles.xml (paragraph styles with basedOn, character styles, document defaults) and the
    fonts of the theme. A layer list runs from the nearest setting to the farthest; layer 0 is written on the element."""

    def __init__(self, root=None, theme=None):
        self.styles, self.default_para, self.doc_ppr, self.doc_rpr = {}, None, None, None
        self.theme = theme
        if root is None:
            return
        self.doc_ppr = root.find(f"{W}docDefaults/{W}pPrDefault/{W}pPr")
        self.doc_rpr = root.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
        for st in root.findall(f"{W}style"):
            self.styles[st.get(W + "styleId")] = (st.find(W + "pPr"), st.find(W + "rPr"), self._ref(st, "basedOn"))
            if st.get(W + "type") == "paragraph" and st.get(W + "default") in ("1", "true"):
                self.default_para = st.get(W + "styleId")

    @staticmethod
    def _ref(props, tag):
        el = props.find(W + tag) if props is not None else None
        return el.get(W + "val") if el is not None else None

    def _chain(self, sid):
        seen, out = set(), []
        while sid and sid in self.styles and sid not in seen:
            seen.add(sid)
            out.append(self.styles[sid])
            sid = self.styles[sid][2]
        return out

    def para_layers(self, ppr):
        """Direct pPr, the paragraph style chain, document defaults."""
        return [ppr] + [s[0] for s in self._chain(self._ref(ppr, "pStyle") or self.default_para)] + [self.doc_ppr]

    def run_layers(self, rpr, ppr):
        """Direct rPr, the character style chain, the paragraph style chain, document defaults."""
        return ([rpr] + [s[1] for s in self._chain(self._ref(rpr, "rStyle"))]
                + [s[1] for s in self._chain(self._ref(ppr, "pStyle") or self.default_para)] + [self.doc_rpr])

    def theme_font(self, name, script=None):
        """The font behind a theme name such as minorHAnsi or majorBidi, for letters of a script. None if unknown."""
        if self.theme is None:
            return None
        face = self.theme.find(f".//{A}{'majorFont' if name.startswith('major') else 'minorFont'}")
        if face is None:
            return None
        if name.endswith("Bidi"):
            fonts = [f for f in face.findall(A + "font") if f.get("script") == script] + [face.find(A + "cs")]
        else:
            fonts = [face.find(A + ("ea" if name.endswith("EastAsia") else "latin"))]
        return next((f.get("typeface") for f in fonts if f is not None and f.get("typeface")), None)


# --- the package ----------------------------------------------------------------------------------------------------

def checked_part(name):
    """True for the body, headers, footers, notes and comments."""
    base = name[5:-4] if name.startswith("word/") and name.endswith(".xml") and "/" not in name[5:] else ""
    return base.rstrip("0123456789") in PARTS


def limit_total(z, names):
    if sum(z.getinfo(n).file_size for n in names) > MAX_TOTAL:
        raise ValueError(f"its parts come to more than {MAX_TOTAL // 2**20} MB")


def read_part(z, name):
    """The bytes of a part, unpacked a piece at a time: one that holds more than it declares fails at its first piece."""
    info = z.getinfo(name)
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):  # the others cannot be unpacked in pieces
        raise ValueError(f"{name} is packed in a way that Word does not use")
    if info.file_size > MAX_PART:
        raise ValueError(f"{name} is larger than {MAX_PART // 2**20} MB")
    with z.open(info) as part:
        return b"".join(iter(lambda: part.read(2**20), b""))


def parse(name, data):
    if any(d in data for d in DOCTYPES):
        raise ValueError(f"{name} declares a DOCTYPE, which a Word file never does")
    return ET.fromstring(data)


def load(z):
    """(Styles, [(part name, root)]) of an open package, the body first. Raises one of UNREADABLE."""
    names = z.namelist()
    if DOCUMENT not in names:
        raise ValueError(f"no {DOCUMENT}")
    others = sorted(n for n in names if checked_part(n) and n != DOCUMENT)
    limit_total(z, [n for n in (DOCUMENT, STYLES, THEME) if n in names] + others)
    doc = parse(DOCUMENT, read_part(z, DOCUMENT))
    if doc.tag.startswith("{" + STRICT_NS):
        raise ValueError("Strict Open XML file; save it as a standard Word document (.docx) and check again")
    styles = parse(STYLES, read_part(z, STYLES)) if STYLES in names else None
    try:
        theme = parse(THEME, read_part(z, THEME))
    except UNREADABLE:  # missing or damaged: its fonts are unknown, and everything else can still be checked
        theme = None
    return Styles(styles, theme), [(DOCUMENT, doc)] + [(n, parse(n, read_part(z, n))) for n in others]
