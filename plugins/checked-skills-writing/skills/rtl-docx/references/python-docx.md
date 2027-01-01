# Right-to-left with python-docx

python-docx (tested with 1.2.0) has `run.font.rtl`, `run.font.cs_bold`, `run.font.cs_italic` and
`table.table_direction`, but nothing for paragraph direction, complex-script size or the complex-script font. These
helpers add what is missing with raw XML. They were used to build the example in
[../examples/hebrew-letter.md](../examples/hebrew-letter.md), which Word 16 then read as right-aligned,
right-to-left, bold where asked and with the table mirrored.

```python
from docx import Document
from docx.enum.table import WD_TABLE_DIRECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt


AFTER_BIDI = ("w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
              "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap",
              "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange")
AFTER_SZCS = ("w:highlight", "w:u", "w:effect", "w:bdr", "w:shd", "w:fitText", "w:vertAlign", "w:rtl", "w:cs",
              "w:em", "w:lang", "w:eastAsianLayout", "w:specVanish", "w:oMath")


def set_bidi(paragraph_or_style):
    """Right-to-left paragraph direction. Leave alignment unset: in a bidi paragraph that means right."""
    el = getattr(paragraph_or_style, "_p", None)
    if el is None:
        el = paragraph_or_style.element          # a paragraph style
    ppr = el.get_or_add_pPr()
    if ppr.find(qn("w:bidi")) is None:
        ppr.insert_element_before(OxmlElement("w:bidi"), *AFTER_BIDI)
    return paragraph_or_style


def rtl_run(paragraph, text, bold=False, italic=False, size_pt=None, font="Arial", lang="he-IL"):
    """A run of right-to-left text with its complex-script formatting, which is what Word applies to it."""
    run = paragraph.add_run(text)
    f = run.font
    f.rtl = True
    f.complex_script = True
    if bold:
        f.bold = f.cs_bold = True
    if italic:
        f.italic = f.cs_italic = True
    rpr = run._r.get_or_add_rPr()
    fonts = rpr.get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        fonts.set(qn(attr), font)
    if size_pt:
        f.size = Pt(size_pt)
        szcs = OxmlElement("w:szCs")
        szcs.set(qn("w:val"), str(int(size_pt * 2)))
        rpr.insert_element_before(szcs, *AFTER_SZCS)
    lang_el = OxmlElement("w:lang")
    lang_el.set(qn("w:bidi"), lang)
    rpr.insert_element_before(lang_el, "w:eastAsianLayout", "w:specVanish", "w:oMath")
    return run


def ltr_run(paragraph, text, font="Arial", **kw):
    """A left-to-right island (English, a URL, an email, a code) inside a right-to-left paragraph."""
    run = paragraph.add_run(text)
    run.font.rtl = False                       # writes <w:rtl w:val="0"/>: holds even if a default sets w:rtl
    run.font.name = font
    for k, v in kw.items():                    # bold=True, italic=True, size=Pt(12) ...
        setattr(run.font, k, v)
    return run


def rtl_table(table):
    """Mirror column order: the first column shows on the right."""
    table.table_direction = WD_TABLE_DIRECTION.RTL
    for row in table.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                set_bidi(p)
    return table


def rtl_section(section):
    """Right-to-left section: page layout, columns and gutter mirror."""
    sectpr = section._sectPr
    if sectpr.find(qn("w:bidi")) is None:
        sectpr.insert_element_before(OxmlElement("w:bidi"), "w:rtlGutter", "w:docGrid", "w:printerSettings",
                                     "w:sectPrChange")
```

Notes:

- Element order matters: `set_bidi`, `w:szCs`, `w:lang` and the section's `w:bidi` are inserted before the elements
  the schema puts after them. Word tolerates some misordering, but schema validators reject it.
- python-docx's `run.bold` and `font.size` write `w:b` and `w:sz` only. On a right-to-left run (`w:rtl`) Word
  formats every character with the complex-script twins, so always go through `rtl_run`, or set `cs_bold`,
  `cs_italic` and `w:szCs` yourself.
- For a whole document, make the default paragraph style bidi once (`set_bidi(doc.styles["Normal"])`) and the
  heading styles you use; then each paragraph needs no direct setting. The checker follows styles.
- Lists: use a real numbered or bulleted style (`doc.add_paragraph(style="List Bullet")`) and `set_bidi` the
  paragraph. Word puts the bullet on the right of a bidi paragraph.
- Headers and footers: `section.header.paragraphs` are paragraphs like any other; set them too.
- The default template's language for right-to-left text is Arabic (`ar-SA`), so Hebrew written without `rtl_run`'s
  `lang` gets reversed dates in Word. For Persian or Urdu pass `lang="fa-IR"` or `lang="ur-PK"`.
- Run [../scripts/check_rtl.py](../scripts/check_rtl.py) on the saved file. For a file already built without these
  helpers, [../scripts/fix_rtl.py](../scripts/fix_rtl.py) writes a repaired copy.
