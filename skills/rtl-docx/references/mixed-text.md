# Mixed right-to-left and left-to-right text

Hebrew and Arabic text often carries English words, product names, URLs, emails, file paths, code and numbers. Word
orders them with the Unicode bidirectional algorithm, which works well when the paragraph is right-to-left and each
run says what it is.

## Rules

1. **Keep the paragraph right-to-left** even when it holds English. Do not flip a paragraph to left-to-right for one
   English term.
2. **One run per island.** An English phrase, URL, email, path, version or code goes in its own run without the
   right-to-left flag. The right-to-left text around it keeps its flag. A single Latin word with no formatting of
   its own (`LED`, `PDF`) can stay inside the right-to-left run; it rendered in order in Word 16.
3. **Plain numbers need nothing.** Digits always read left to right inside right-to-left text: `17,300` stays
   `17,300`. A number with a unit or currency sign usually orders itself; check prices, dates and ranges in the
   output.
4. **Neutral characters at an edge can jump.** Punctuation, brackets, slashes and spaces take the direction of what
   surrounds them. A period after an English word at the end of a Hebrew sentence, or brackets around English, may
   show on the wrong side. Fix in this order:
   - attach the punctuation to the run it belongs to logically (the period to the Hebrew run);
   - if it still lands wrong, add a direction mark next to it: U+200F RIGHT-TO-LEFT MARK after the neutral in
     right-to-left context, U+200E LEFT-TO-RIGHT MARK in left-to-right context. The marks are invisible and are kept
     when the text is copied.
5. **Brackets mirror.** In right-to-left text, `(` displays as `)` and the reverse. Write brackets in logical order
   (opening first, in reading order) and let Word mirror them. Never swap them by hand.
6. **Hyphenated numbers and ranges** (`10-12`, `2025-2026`) keep their order as numbers; a Hebrew prefix before a
   number (`ב-12`) is normal and needs no mark.
7. **A leading `+` or `-`** (an international phone number, a negative amount) can move to the far side of the
   number in right-to-left text. Put the number in its own left-to-right run, or add U+200E LEFT-TO-RIGHT MARK
   before the sign, and check it in the output (not measured here).
8. **Keep U+200C ZERO WIDTH NON-JOINER** in Persian (and Urdu) text: it prevents a join inside a word (`می‌خواهم`).
   Never strip it as invisible clutter.

## Digits

Hebrew uses the same digits as English. Arabic, Persian and Urdu text may use Arabic-Indic (U+0660-0669) or Extended
Arabic-Indic (U+06F0-06F9) digits. Keep whatever digits the user's text uses. Do not convert digits the user did not
ask to convert; a figure in a contract or invoice must stay exactly as given.

Word for Windows also has a per-installation option (Options, Advanced, "Numeral": Arabic, Hindi, Context, System)
that can display Western digits in Arabic-script text as Arabic-Indic. It is stored on the reader's machine, not in
the file, so the same document can show different digits to different readers; the stored characters do not
change. This was not tested here. When the digit shapes matter (contracts, invoices), write the digits the reader
should see and say so in the note.

## Fonts

Set the complex-script font (`w:cs` in `w:rFonts`; `cs` in docx-js) to a font with the script's letters:

| Script | On Windows and macOS | Windows only (with the language's fonts) | Free download |
|---|---|---|---|
| Hebrew | Arial, Times New Roman | David | Noto Sans Hebrew, Noto Serif Hebrew |
| Arabic | Arial, Times New Roman | Traditional Arabic | Noto Naskh Arabic, Noto Sans Arabic |
| Persian | Arial, Tahoma | | Noto Naskh Arabic, Vazirmatn |
| Urdu | | | Noto Nastaliq Urdu, Jameel Noori Nastaleeq |

Urdu readers expect Nastaliq; a Naskh font works but looks foreign, and Nastaliq fonts are often missing on the
reader's machine, so name the font the reader must have. A font missing on the reader's machine is replaced. Arial and Times New Roman are the safest for files that travel.
Arabic-script letters join and change shape: the font and Word do this; never insert presentation-form characters
by hand.

## Language tag

`w:lang w:bidi="he-IL"` (or `ar-SA`, `fa-IR`, `ur-PK`) on right-to-left runs tells Word which language the text is in.
It sets the spelling checker, and it also changes how dates are drawn. *Measured in Word 16*, on `w:rtl` runs:

- **Another script's language**: the Hebrew date `12/05/2031` tagged `ar-SA` was drawn as `2031/05/12`. The stored text
  was the same.
- **No language**: Word used a default of its own. On the PC measured it was Hebrew, so Hebrew looked right and the
  Arabic dates came out in another order. On another PC it may be the other way round, so always write the tag.
- **No region** (`he`, `ar`): Word did not recognise it and fell back in the same way. Write the region.

The checker warns about all three. It cannot tell Persian or Urdu from Arabic, so check that tag yourself.
