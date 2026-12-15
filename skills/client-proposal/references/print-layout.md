# Print layout

Use this when the user wants a PDF or a styled page. Otherwise deliver Markdown. The owner notes are never part of
this layout; they go in their own file or in chat.

## House style

Take colours, typefaces and the logo from the profile's house style. Without one, use a neutral style: one dark
accent colour for headings and rules, black text on white, one sans-serif family, body text 11-12 pt, headings
16-24 pt. Do not invent a brand.

## Region

The profile's region sets the paper and the dates: Letter and month-day-year spelled out ("December 14, 2026") for
the US and Canada; A4 and day-month-year ("14 December 2026") for most other regions. Write currency with its symbol
or code from the profile.

## Building the page

- Write one HTML file with a print stylesheet: `@page { size: letter; }` or `A4`, margins about 0.6 in (15 mm), and
  `print-color-adjust: exact` so tinted boxes print.
- One `<section>` per printed page or block. Add `break-inside: avoid` to boxes, table rows, figures and step lists so
  none splits across a page; add `break-before: page` where a new page must start.
- Repeat table headers on each page (`thead { display: table-header-group; }`).
- Put the contact line and "Page X of Y" in a footer.
- Use local font files when the client may open the HTML offline; a system font stack is a fine fallback.

## Making it fit

- Render to PDF with whatever the user has: a browser's Print to PDF, or a headless browser if one is installed.
- Look at every page before handing it over. If a page overflows, cut words, tighten spacing or move a block to the
  next page. **Never shrink the body type** to make it fit: many readers read on paper or a phone.
- A proposal must fit its page count. A quote may run to a third page; a statement of work or handover guide may be
  any length.
- If you cannot render or view the pages, hand over the HTML and say plainly that the page fit was not checked.

## Pictures

When the owner marks spots on photos, drawings or screenshots:

1. Fix the orientation, then remove the metadata (location, device) before the file goes into a client document.
2. Replace each owner mark with a clean, numbered marker in the accent colour; use a dashed marker for a "possible"
   spot.
3. Crop around each marker so the spot is clear, and keep the numbers the same as in the core offer.
4. Save at a size that prints sharply (about 1300 px wide) without bloating the PDF.

If you cannot edit images, use the owner's pictures as they are and give each a numbered caption.

Leave out pictures that show people, private interiors or anything the client has not agreed to show.

## Files

Keep the source next to the PDF (the HTML, styles, images, fonts) so the owner can revise it. Name files
`<Client>_<Document>_v1.pdf` and bump the version for each revision instead of overwriting.
