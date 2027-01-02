# Example: a Hebrew price quote with English, numbers, a list and a table

## Input

> Write a short quote letter in Hebrew to Acme Ltd as a Word file: renovation of the 3rd-floor office, following our
> meeting on 12 December. Items: demolition and waste removal, new LED lighting, two coats of paint. Prices:
> demolition 4,500, painting 12,800, total 17,300 shekels before VAT. Contact office@example.com or
> www.example.com/quote-2471. Use python-docx.

## What the skill does

Uses the helpers from [../references/python-docx.md](../references/python-docx.md):

```python
doc = Document()
set_bidi(doc.styles["Normal"])            # every paragraph right-to-left by default
rtl_section(doc.sections[0])

h = doc.add_paragraph(style="Heading 1"); set_bidi(h)
rtl_run(h, "הצעת מחיר לעבודות שיפוץ", bold=True, size_pt=16)   # bold + bCs, sz + szCs

p = doc.add_paragraph(); rtl_run(p, "לכבוד אקמי בע״מ, שלום רב.")

p = doc.add_paragraph()
rtl_run(p, "בהמשך לפגישתנו ב-12 בדצמבר, מצורפת הצעה לשיפוץ המשרד בקומה 3. לשאלות: ")
ltr_run(p, "office@example.com")          # left-to-right island
rtl_run(p, " או באתר ")
ltr_run(p, "www.example.com/quote-2471")
rtl_run(p, ".")

for item in ("פירוק מחיצות ופינוי פסולת", "התקנת תאורת LED חדשה", "צביעה בשתי שכבות"):
    li = doc.add_paragraph(style="List Bullet"); set_bidi(li); rtl_run(li, item)   # one Latin word may stay

t = doc.add_table(rows=3, cols=2); t.style = "Table Grid"
for r, (a, b) in enumerate((("סעיף", "מחיר (₪)"), ("פירוק", "4,500"), ("צביעה", "12,800"))):
    rtl_run(t.cell(r, 0).paragraphs[0], a, bold=(r == 0))
    rtl_run(t.cell(r, 1).paragraphs[0], b, bold=(r == 0))
rtl_table(t)

p = doc.add_paragraph(); rtl_run(p, "סה״כ: 17,300 ₪ לפני מע״מ.", bold=True)
doc.save("quote.docx")
```

No alignment is set anywhere: in a right-to-left paragraph, that is what shows on the right.

Then checks the file:

```text
$ python scripts/check_rtl.py quote.docx --strict
check_rtl: 0 error(s), 0 warning(s) in 1 part(s)
```

Word was available, so the file was also opened there. Word reported every text paragraph as right-to-left and
right-aligned, the heading bold at 16 pt for the Hebrew letters, the three items as a bulleted list, the table as
right-to-left, and the section as right-to-left.

## Output

```text
quote.docx: Hebrew quote to Acme Ltd, right-to-left throughout (python-docx 1.2.0).
Checker: 0 error(s), 0 warning(s). Opened in Word 16: alignment, bold heading, list and mirrored table as intended.
Look at: the email and web address lines; the ₪ amounts. Font: Arial, present on Windows and macOS.
```

## The same mistakes, caught

Had the heading used `paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT`, and the total line a plain
`run.font.rtl = True; run.bold = True`, the checker would print:

```text
word/document.xml: paragraph 1: warning: bidi paragraph aligned "right": Word shows it LEFT-aligned; remove the alignment (or use left/start) to align it right, or keep it if the left is meant: "הצעת מחיר לעבודות שיפוץ"
word/document.xml: paragraph 2: warning: bold set (w:b) on a w:rtl run without w:bCs: Word does not apply it to this run: "סה״כ: 17,300 ₪ לפני מע״מ."
word/document.xml: paragraph 2: warning: language "ar-SA" on a w:rtl run belongs to another script: Word can reorder a date (a Hebrew 12/05/2031 showed as 2031/05/12): "סה״כ: 17,300 ₪ לפני מע״מ."
check_rtl: 0 error(s), 3 warning(s) in 1 part(s)
```

Word 16 agreed: it showed that heading left-aligned and that total line not bold. (The heading's own plain bold
passes: python-docx's Heading 1 style already carries `w:bCs`, and the checker follows styles. The language comes from
python-docx's template, which says Arabic.) `python scripts/fix_rtl.py quote.docx quote-fixed.docx` repairs the bold and
the language, and leaves the alignment, because only the author knows whether the left was meant.
