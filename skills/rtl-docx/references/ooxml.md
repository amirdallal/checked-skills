# Right-to-left in the Word XML (editing an existing .docx)

When a document is edited by unpacking it and changing `word/document.xml` (and `styles.xml`, headers, footers),
these are the elements that matter. Prefer setting them once in a style or in `w:docDefaults` in `styles.xml`.

## Paragraph: `w:bidi` in `w:pPr`

```xml
<w:p>
  <w:pPr>
    <w:bidi/>                     <!-- right-to-left paragraph -->
  </w:pPr>
  <w:r>
    <w:rPr>
      <w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>
      <w:b/><w:bCs/>              <!-- bold: bCs is what the RTL letters use -->
      <w:sz w:val="28"/><w:szCs w:val="28"/>
      <w:rtl/>                    <!-- right-to-left run -->
      <w:lang w:bidi="he-IL"/>
    </w:rPr>
    <w:t>שלום עולם</w:t>
  </w:r>
</w:p>
```

Element order inside `w:pPr` and `w:rPr` is fixed by the schema. In `w:rPr`: `rFonts`, `b`, `bCs`, `i`, `iCs`, ...,
`sz`, `szCs`, ..., `rtl`, `cs`, ..., `lang`. In `w:pPr`, `w:bidi` comes before `w:spacing`, `w:ind` and `w:jc`.
Word may refuse a file with elements out of order.

## Alignment: logical in a bidi paragraph (measured)

How Word 16 showed a right-to-left paragraph for each `w:jc` value (read back through Word's object model, and
confirmed by rendering to PDF and reading the text positions):

| `w:jc` in a paragraph with `w:bidi` | Word shows |
|---|---|
| none | right-aligned |
| `left` or `start` | right-aligned |
| `right` or `end` | **left-aligned** |
| `both` | justified |

And the reverse: choosing "Align Left" on a right-to-left paragraph in Word wrote `<w:jc w:val="right"/>`, and
"Align Right" wrote no `w:jc` at all. So to align right-to-left text to the right, write no `w:jc`. Writing
`w:jc="right"`, the obvious choice, gives left-aligned text; that is also the correct way to place one paragraph
on the left on purpose (a date, a signature). Other programs (LibreOffice, Google Docs, older Word)
were not measured and may read these values differently: one more reason to leave alignment unset and check the
result in the program the reader will use.

## Complex-script twins (measured)

What switches Word to the complex-script set is the run's `<w:rtl/>`, not its letters. Rendered in Word 16:

| Run | `w:b` alone | `w:sz` alone | `w:bCs` or `w:szCs` alone |
|---|---|---|---|
| with `w:rtl` (Hebrew or Latin text) | not bold | default size | applied |
| without `w:rtl` (Hebrew text) | bold | applied | ignored |

`<w:bCs w:val="0"/>` next to `<w:b/>` on a `w:rtl` run also shows plain. So on every `w:rtl` run, set each pair
to the same value; the italic pair (`w:i`, `w:iCs`) follows the same rule in the standard. Setting bold through
Word's own object model (`Font.Bold`, rather than `Font.BoldBi`) wrote `w:b` alone, so files that Word or a Word
macro produced can have the same gap: check them too.

## Font: `w:cs` in `w:rFonts` (measured)

On a `w:rtl` run, right-to-left letters take the font in `w:cs` (or `w:cstheme`), never the one in `w:ascii`. A run with
`<w:rFonts w:ascii="Tahoma" w:hAnsi="Tahoma"/>` showed its Hebrew in Arial, the font inherited for `w:cs`. Name all three.
Without `w:rtl` the letters took the `w:ascii` font. So turning `w:rtl` on, by hand or with
[../scripts/fix_rtl.py](../scripts/fix_rtl.py), can change the font a reader sees even when nothing else changes. The
language tag (`w:lang w:bidi`) is in [mixed-text.md](mixed-text.md).

## Tables: `w:bidiVisual` in `w:tblPr`

```xml
<w:tbl>
  <w:tblPr>
    <w:bidiVisual/>               <!-- columns mirror: the first column shows on the right -->
    <w:tblW w:w="9360" w:type="dxa"/>
  </w:tblPr>
  ...
</w:tbl>
```

Each cell paragraph still needs `w:bidi` (or a default that gives it). Table alignment is mirrored too (measured): in a
`w:bidiVisual` table, `<w:jc w:val="left"/>` or none puts the table on the right, and `right` on the left. The repair script
swaps them, so the table keeps its side. It does not touch an alignment written on a row (`w:jc` in `w:trPr`).

## Section: `w:bidi` in `w:sectPr`

`<w:bidi/>` inside `w:sectPr` makes the section right-to-left: column order, gutter side and page layout mirror. In
`w:sectPr` it comes after `w:textDirection` and before `w:rtlGutter`, `w:docGrid` and `w:printerSettings`.

## Defaults in `styles.xml`

```xml
<w:docDefaults>
  <w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/><w:sz w:val="24"/>
    <w:szCs w:val="24"/><w:lang w:bidi="he-IL"/></w:rPr></w:rPrDefault>
  <w:pPrDefault><w:pPr><w:bidi/></w:pPr></w:pPrDefault>
</w:docDefaults>
```

Heading styles that set their own `w:pPr` still inherit `w:bidi` from the defaults unless they turn it off. Keep
`w:rtl` on the runs rather than in the defaults: a default `<w:rtl/>` makes every run right-to-left, so each
left-to-right island then needs `<w:rtl w:val="0"/>`, and every bold or size anywhere needs its twin. The checker
follows both ways.

## Not covered (not measured; check in a renderer)

- Table details under `w:bidiVisual`: `w:jc` on a row, `w:tblInd`, and left and right cell borders and margins may be read from the
  mirrored side.
- Tab stops and indents in right-to-left paragraphs (a footer with "page X of Y" on a right tab), text boxes, tables
  of contents, footnote reference styles.
- Arabic justification with kashida (`w:jc` values `lowKashida`, `mediumKashida`, `highKashida`).
- The older copy of a text box that Word keeps for old versions (`mc:Fallback`): neither script reads or repairs it.
- LibreOffice, Google Docs, Pages and older Word versions: the checker's rules are Word 16's.
