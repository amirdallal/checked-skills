# Right-to-left with docx-js (the `docx` npm package)

Tested with docx 9.16.2: the XML each option below emits was read back from the saved file and checked with
[../scripts/check_rtl.py](../scripts/check_rtl.py), and a test document was opened in Word 16, which showed it
right-to-left and right-aligned, with bold and size applied to the Hebrew text and the table mirrored.

## Document defaults

```javascript
const { Document, Paragraph, TextRun, Table, TableRow, TableCell, AlignmentType, HeadingLevel } = require("docx");

const doc = new Document({
  styles: {
    default: {
      document: {
        run: { font: "Arial", size: 24 },        // 12 pt; docx-js also writes szCs 24
        paragraph: { bidirectional: true },      // every paragraph right-to-left
      },
    },
  },
  sections: [{ children: [/* paragraphs and tables */] }],
});
```

Leave `rightToLeft` out of the default run: set it on each right-to-left run (the `rtl` helper below). A default
`rightToLeft: true` makes every run right-to-left, including English islands, which then each need
`rightToLeft: false`.

docx 9.16.2 has no option for section direction (`w:bidi` in `w:sectPr`): an unknown `properties: { bidi: true }`
is silently ignored. If the page layout must mirror (columns, gutter), add `<w:bidi/>` to the section in
`word/document.xml` after saving, before `w:rtlGutter` and `w:docGrid` ([ooxml.md](ooxml.md)). A single-column
document did not need it to read right-to-left.

## Runs

docx 9.16.2 writes the complex-script twins for you: `bold`, `italics` and `size` emit `w:b`+`w:bCs`,
`w:i`+`w:iCs` and `w:sz`+`w:szCs`, in runs and in styles. `boldComplexScript`, `italicsComplexScript` and
`sizeComplexScript` are needed only to make the complex-script value differ. (Other libraries do not do this; see
[python-docx.md](python-docx.md).)

```javascript
const rtl = (text, o = {}) => new TextRun({
  text, rightToLeft: true,
  font: { ascii: "Arial", hAnsi: "Arial", cs: "Arial" },   // cs is the font for the RTL letters
  language: { bidirectional: "he-IL" },                   // ar-SA, fa-IR, ur-PK ...
  ...o,
});

new Paragraph({
  heading: HeadingLevel.HEADING_1,
  children: [rtl("כותרת ראשית", { bold: true, size: 32 })],
});
```

A left-to-right island (an email, a URL, a code, an English phrase) is its own run without `rightToLeft`:

```javascript
new Paragraph({ children: [
  rtl("לשאלות: "), new TextRun({ text: "office@example.com" }), rtl(" או בטלפון."),
] });
```

## Alignment: use START or nothing, never RIGHT

In a right-to-left paragraph, leave `alignment` unset or use `AlignmentType.START`: both show right-aligned.

`AlignmentType.RIGHT` is a trap. docx 9.16.2 swaps `RIGHT` to `jc="left"` (and `LEFT` to `jc="right"`) only when
the same paragraph has `bidirectional: true` set directly. When the direction comes from the default style, as
above, `RIGHT` emits `jc="right"`, which Word shows **left**-aligned; the same happens for `alignment: RIGHT` in a
paragraph style. `END` emits `jc="end"`, which is also left in a right-to-left paragraph. `JUSTIFIED` (`both`) is
fine. To place a paragraph on the left on purpose (a date, a signature), `END` does it.

## Tables

```javascript
new Table({
  visuallyRightToLeft: true,           // the first column shows on the right
  rows: [new TableRow({ children: [
    new TableCell({ children: [new Paragraph({ children: [rtl("סעיף")] })] }),
    new TableCell({ children: [new Paragraph({ children: [rtl("מחיר")] })] }),
  ] })],
});
```

## Lists

Use the library's numbering config, never typed bullet characters. With the paragraph right-to-left, Word puts the
bullet or number on the right. For indents, prefer the logical `start` side (`indent: { start: 720, hanging: 360 }`),
which is the right side in a right-to-left paragraph.

## Headers and footers

Header and footer paragraphs are paragraphs: the default paragraph setting above covers them; their text needs
`rtl` runs like the body.
