"""Change settings of a Word part in place, in its bytes, so that everything else stays exactly as it was.

An XML writer would rename prefixes, drop unused namespace declarations that mc:Ignorable still names, and rewrite quotes
and entities. So the part is parsed only to find where each element sits, and the new settings are spliced into the
original bytes. Used by fix_rtl.py; not run by itself. Standard library only.
"""
import re
from typing import NamedTuple
from xml.parsers import expat
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

from rtl_model import W

START_TAG = re.compile(rb"""<([^\s/>]+)(?:"[^"]*"|'[^']*'|[^"'>])*>""")
# (?<!\s): one try for each stretch of white space, however long
ATTRIBUTE = re.compile(rb"""(?<!\s)\s+([^\s=/>]+)\s*=\s*(?:"[^"]*"|'[^']*')""")
CONTAINER = {W + "p": "pPr", W + "r": "rPr", W + "tbl": "tblPr"}
# The order the schema fixes for the children of each container. Word may refuse a file that breaks it.
ORDER = {
    "pPr": """pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs
        suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd
        snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment
        textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange""".split(),
    "rPr": """rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof snapToGrid
        vanish webHidden color spacing w kern position sz szCs highlight u effect bdr shd fitText vertAlign rtl cs em
        lang eastAsianLayout specVanish oMath rPrChange""".split(),
    "tblPr": """tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing
        tblInd tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription tblPrChange""".split(),
}
# The settings a repair may change: whole elements, and single attributes of elements that hold others too.
OURS = {W + c: {W + t for t in tags} for c, tags in
        {"pPr": ["bidi"], "rPr": ["rtl", "bCs", "iCs", "szCs"], "tblPr": ["bidiVisual"]}.items()}
OUR_ATTRIBUTES = {W + "rFonts": {W + "cs", W + "cstheme"}, W + "lang": {W + "bidi"}}
QUOTE = {'"': "&quot;"}
SIDES = {"left", "right", "start", "end"}


class Span(NamedTuple):
    start: int  # of the start tag
    inner: int  # the end of the start tag
    close: int  # the start of the end tag; for <x/> the same as inner
    empty: bool  # written as <x/>


def parse_spans(data):
    """(root, {element: Span}) of a UTF-8 part. Raises ValueError for another encoding: its offsets are not ours."""
    declared = re.match(rb"""(?:\xef\xbb\xbf)?<\?xml[^>]*?\sencoding\s*=\s*["']([^"']+)["']""", data)
    if data[:2] in (b"\xff\xfe", b"\xfe\xff") or (declared and declared[1].lower() not in (b"utf-8", b"utf8", b"us-ascii")):
        raise ValueError("a part is not UTF-8, which Word always writes")
    parser, builder, spans, opened = expat.ParserCreate("UTF-8", "}"), ET.TreeBuilder(), {}, []

    def qualified(name):
        return "{" + name if "}" in name else name

    def start(name, attrs):
        at = parser.CurrentByteIndex
        tag = START_TAG.match(data, at)
        el = builder.start(qualified(name), {qualified(k): v for k, v in attrs.items()})
        opened.append((el, at, tag.end(), tag[0].endswith(b"/>")))

    def end(name):
        el, at, inner, empty = opened.pop()
        spans[el] = Span(at, inner, inner if empty else parser.CurrentByteIndex, empty)
        builder.end(qualified(name))

    def doctype(*_):
        raise ValueError("a part declares a DOCTYPE, which a Word file never does")

    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler, parser.StartDoctypeDeclHandler = builder.data, doctype
    try:
        parser.Parse(data, True)
    except expat.ExpatError as e:
        raise ValueError(str(e)) from e
    return builder.close(), spans


def written(prefix, attrs):
    """The attributes that have a value, as bytes: b' w:bidi="he-IL"'."""
    return "".join(f' {prefix}:{k}="{escape(v, QUOTE)}"' for k, v in attrs.items() if v is not None).encode("utf-8")


def splices(data, spans, el, edits):
    """The changes [(start, end, order, new bytes)] that write edits into the properties of a w:p, w:r or w:tbl.

    edits is {element: {attribute: value, or None to remove it}}, all in the Word namespace."""
    name = CONTAINER[el.tag]
    prefix, colon, _ = START_TAG.match(data, spans[el].start)[1].partition(b":")
    if not colon:
        raise ValueError("a part uses the Word namespace with no prefix, which Word never writes")

    def new_tag(tag, attrs):
        return b"<%b:%b%b/>" % (prefix, tag.encode(), written(prefix.decode(), attrs))

    order = ORDER[name]
    box = el.find(W + name)
    if box is None or spans[box].empty:
        inside = b"".join(new_tag(t, edits[t]) for t in sorted(edits, key=order.index))
        if box is None:
            whole = b"<%b:%b>%b</%b:%b>" % (prefix, name.encode(), inside, prefix, name.encode())
            return [(spans[el].inner, spans[el].inner, 0, whole)]
        at = spans[box]
        tag = data[at.start:at.inner]
        return [(at.start, at.inner, 0, tag[:-2].rstrip() + b">" + inside + b"</" + START_TAG.match(tag)[1] + b">")]

    def rank(child):
        local = child.tag.removeprefix(W)
        return order.index(local) if local in order else len(order)

    changes = []
    for tag, attrs in edits.items():
        old = box.find(W + tag)
        if old is not None:
            changes.append((spans[old].start, spans[old].inner, 0, edited_tag(data, spans[old], attrs)))
            continue
        after = next((c for c in box if rank(c) > order.index(tag)), None)
        at = spans[box].close if after is None else spans[after].start
        changes.append((at, at, order.index(tag), new_tag(tag, attrs)))
    return changes


def edited_tag(data, span, attrs):
    """The start tag at span with attrs set (first, in their order) or removed, and its other attributes untouched."""
    tag = data[span.start:span.inner]
    name = START_TAG.match(tag)[1]
    prefix = name.partition(b":")[0].decode()
    ours = {f"{prefix}:{k}".encode() for k in attrs}
    rest = ATTRIBUTE.sub(lambda m: b"" if m[1] in ours else m[0], tag[1 + len(name):])
    return b"<" + name + written(prefix, attrs) + rest


def apply(data, changes):
    """data with the changes made. Changes at one place follow their order; changes that overlap raise ValueError."""
    out, done = [], 0
    for start, end, _, new in sorted(changes, key=lambda c: (c[0], c[1], c[2])):
        if start < done:
            raise ValueError("two repairs overlap")
        out += [data[done:start], new]
        done = end
    return b"".join(out) + data[done:]


def text_of(root):
    """Every character between the tags of a part: its text, field codes, deleted text and white space."""
    return "".join(root.itertext())


def foreign_attributes(el):
    """The attributes of a setting that no repair may change, or None when the whole element is a repair's to change."""
    attrs = {k: v for k, v in el.attrib.items() if k not in OUR_ATTRIBUTES.get(el.tag, ())}
    if (el.tag in OUR_ATTRIBUTES and not attrs) or (el.tag == W + "jc" and attrs.get(W + "val") in SIDES):
        return None
    return attrs


def outline(root):
    """Everything in a part but the settings a repair may change, as a flat list: two outlines are equal when nothing
    else differs. An empty container counts as none, because a repair may have to add one."""
    out, stack = [], [(root, 0, root.attrib)]
    while stack:
        el, depth, attrs = stack.pop()
        children = [(c, depth + 1, c.attrib) for c in el]
        # the text of an element with children is white space, which a new first child moves; text_of compares it
        text = el.text or "" if not children else (el.text or "").strip()
        if el.tag in OURS:
            children = [(c, depth + 1, foreign_attributes(c)) for c in el if c.tag not in OURS[el.tag]]
            children, text = [c for c in children if c[2] is not None], ""
            if not children and not attrs:
                continue
        out.append((depth, el.tag, sorted(attrs.items()), text))
        stack += reversed(children)
    return out
