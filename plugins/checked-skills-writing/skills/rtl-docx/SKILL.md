---
name: rtl-docx
description: "Use when someone wants a Word document (.docx) written in Hebrew, Arabic, Persian or Urdu, alone or mixed with English, such as a letter, quote or contract, or a .docx in one of them has text, alignment, bold, tables or embedded English or numbers on the wrong side, even as a quick question. Load this skill first, before writing any file, running commands or asking for the text, even if the text has not been pasted yet. It sets right-to-left direction, alignment, bold and size that reach RTL text, mirrored tables and mixed English, numbers and email addresses, with python-docx, docx-js or XML, plus a checker. Pairs with a docx skill. Only for Word .docx files: not Google Docs, PDF, web pages, pptx or xlsx."
license: MIT
---

# Right-to-left Word documents

Generated Word documents in Hebrew, Arabic, Persian or Urdu often come out wrong in ways that are easy to miss in
code: text left-aligned, a bold heading that is not bold, a table whose first column sits on the left, an email
address that jumps to the wrong end of the line. This skill makes a .docx right-to-left correctly, whether it is
built with python-docx, docx-js or by editing the XML, and checks the saved file with a script that reads what Word
reads. A second script repairs what can be repaired without a guess, in a new file.

It adds right-to-left handling to whatever builds the document. For document mechanics (page size, styles,
images, validation), use the tools or a docx skill you already have; Anthropic's `docx` skill builds with docx-js,
and its RTL options are in [references/docx-js.md](references/docx-js.md).

## What it needs

- **content** (required): the text, or the document to change. Ask for it; never invent names, figures or dates.
- **language** (optional): Hebrew, Arabic, Persian, Urdu or another right-to-left language. Read it from the
  script of the text: Hebrew letters mean Hebrew; Arabic script can be Arabic, Persian or Urdu, so ask when the
  text does not make it clear. It sets the language tag and the font choice.
- **document** (optional): an existing .docx to fix or edit. Work on a copy; never overwrite the user's file
  without asking.

## Four things Word needs

Marked *measured* where Word 16 was checked (its object model, and a render to PDF); the rest follows the Office
Open XML standard.

1. **Paragraph direction**: `w:bidi` on each right-to-left paragraph, or once in the default paragraph style.
   *Measured.*
2. **Alignment left unset.** In a right-to-left paragraph, Word reads alignment logically: no alignment, `left` or
   `start` shows on the right; **`right` or `end` shows on the left**. *Measured.* The obvious `jc="right"` is the
   most common bug; write it only to place a paragraph on the left on purpose (a date, a signature). Never use a
   library's plain RIGHT: docx-js 9.16 swaps it only when the same paragraph sets bidirectional itself.
3. **Right-to-left runs with complex-script formatting**: `w:rtl` on each run of right-to-left text, and every bold,
   italic or size on such a run set twice: `w:b` with `w:bCs`, `w:i` with `w:iCs`, `w:sz` with `w:szCs`. Word
   formats **every character of a `w:rtl` run** (Latin too) with the `Cs` twin only: `w:b` alone shows plain and
   `w:sz` alone shows the default size (*measured* for bold and size; italic follows the standard). A run without
   `w:rtl` uses `w:b` and `w:sz`. The same goes for the font: on a `w:rtl` run, right-to-left letters take
   `w:rFonts w:cs`, and a font named only in `w:ascii` does not reach them (*measured*). Set `w:cs` to a font with the
   script's letters. Set the language too, with its region (`w:lang w:bidi="he-IL"`): under an Arabic tag Word showed
   the Hebrew date 12/05/2031 as 2031/05/12 (*measured*).
4. **Mirrored structures**: `w:bidiVisual` on tables (first column on the right; *measured*), `w:bidi` in the
   section properties (page layout, columns and gutter), and the same paragraph settings in headers, footers and
   table cells.

## Steps

1. **Choose the route.**
   - Building with python-docx: use the helpers in [references/python-docx.md](references/python-docx.md).
   - Building with docx-js: use the options in [references/docx-js.md](references/docx-js.md).
   - Editing an existing file's XML: [references/ooxml.md](references/ooxml.md).
2. **Set defaults once.** Make the default paragraph style right-to-left, set the default complex-script font and
   size, and make the section right-to-left. Then each paragraph needs little of its own.
3. **Write the content.** Right-to-left text in right-to-left runs. URLs, emails, file paths, code and English
   phrases each in their own left-to-right run inside the right-to-left paragraph; a single Latin word (an
   abbreviation, a product name) may stay in the right-to-left run when it needs no formatting of its own. Plain
   numbers need nothing. [references/mixed-text.md](references/mixed-text.md) covers punctuation at the edges,
   direction marks, brackets, digits and fonts.
4. **Tables and lists.** Tables right-to-left, with right-to-left cell paragraphs. Lists through the library's
   numbering or list styles, never typed bullet characters; with the paragraph right-to-left the bullet sits on the
   right.
5. **Check the saved file** with [scripts/check_rtl.py](scripts/check_rtl.py), from this skill's folder (`python3`
   on macOS and Linux, `python` or `py` on Windows):

   ```bash
   python scripts/check_rtl.py <file.docx> --strict
   ```

   It reads the body, headers, footers, notes, comments and styles, and lists every right-to-left paragraph without
   direction, every one aligned `right` or `end`, every right-to-left run without `w:rtl`, every `w:rtl` run whose
   formatting misses its `Cs` twin, whose font is named for Latin letters only, or whose language is missing, of another
   script or without a region, and every table with right-to-left text that is not mirrored. Fix each finding (step 6
   does most of it) and run it again until it prints `0 error(s), 0 warning(s)`. When the only warnings left are
   paragraphs placed on the left on purpose, run it with `--allow-left` and name them in your note. It does not check
   section direction, table styles, or whether Arabic script is Arabic, Persian or Urdu, and its rules are Word's.
6. **Repair a finished file** with [scripts/fix_rtl.py](scripts/fix_rtl.py), when the document came from somewhere
   else or building it again is not an option:

   ```bash
   python scripts/fix_rtl.py <file.docx> <new.docx> [--lang fa-IR]
   ```

   It repairs paragraph direction, tables, size, bold and italic, font and language, and prints each change. It
   changes settings, never text; writes a new file and refuses to overwrite any; and refuses signed, encrypted or
   unreadable files. For Arabic letters with no language, or one of another script, it stops until `--lang` names it: ask
   the user whether the text is Arabic, Persian or Urdu, never guess. Arabic letters already tagged as Arabic are not
   questioned, so ask about those too. It leaves what the author may have meant and lists it: two sizes side by side, a
   paragraph on the left, a complex-script font that a style names, a paragraph or table that is mostly English, a run
   that mixes Hebrew and Arabic. A direction switched off on right-to-left text is switched on, like a missing one.
   Text can be drawn in a different font, size or weight afterwards, so tell the user, then run step 5 on the new file.
   Both scripts share [scripts/rtl_model.py](scripts/rtl_model.py) (reads the file),
   [scripts/rtl_rules.py](scripts/rtl_rules.py) (the rules) and [scripts/rtl_edit.py](scripts/rtl_edit.py) (edits
   settings in place).
7. **Look at it** if a word processor is available: open the file and check alignment, a bold heading, a table's
   first column, and a line with English in it. The checker reads markup; only a renderer shows the final order of
   mixed text. Say plainly which of these checks were done. What neither covers is listed under "Not covered" in
   [references/ooxml.md](references/ooxml.md).

## What it never does

- Writes `w:jc="right"` (or a library's plain RIGHT that emits it) on a right-to-left paragraph meant to sit on the
  right.
- Converts the user's digits, names or figures, or invents content the user did not give.
- Overwrites the user's original document without asking.
- Installs a package to do its work: it is instructions and standard-library scripts (the `rtl-docx` package on PyPI is unrelated).
- Claims a document renders correctly without the checker passing, and says so when no renderer was used.

## Output

The .docx, and a short note: the route used, the checker's final line, what the repair script changed if it ran, any
paragraph left on the left on purpose, whether the file was opened in a word processor, and anything the user should
look at (mixed-text lines, fonts that may be missing on the reader's machine). A worked example is in
[examples/hebrew-letter.md](examples/hebrew-letter.md).
