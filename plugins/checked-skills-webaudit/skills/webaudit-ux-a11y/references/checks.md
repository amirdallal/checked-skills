# UX and accessibility checks

Success criteria are WCAG 2.2, level AA unless marked. These checks cover the criteria most often failed on commercial
sites, not all 55 A and AA criteria; the report says which criteria were not checked rather than implying full
conformance. **[url]** needs the site; **[code]** needs the source.

## Tools

| Need | Preferred | Fallback |
|---|---|---|
| Automated scan | axe-core in a browser (an axe extension, or axe's own command-line tool if the user agrees to add or download it) | Lighthouse accessibility category; a browser DevTools accessibility audit |
| Names, roles, states | The browser's accessibility tree (for example a DevTools MCP snapshot) | Reading the rendered HTML |
| Contrast | The scanner's contrast results, then a contrast checker on the colour pair | Computing the ratio from the CSS colours |
| Screen reader | NVDA or JAWS (Windows), VoiceOver (macOS, iOS), TalkBack (Android) | Accessibility tree only; say so |

## Keyboard and focus

- [url] Every control reachable with Tab and usable with Enter, Space, arrows, Escape (2.1.1). No trap (2.1.2).
- [url] Focus order follows reading order (2.4.3); focus always visible (2.4.7) and not fully hidden by sticky
  headers, cookie bars or chat buttons (2.4.11).
- [url] Skip link or landmarks let users bypass repeated blocks (2.4.1).
- [url] Link purpose clear from the link text or its context (2.4.4).
- [url] Focusing or changing a field does not submit, navigate or open something unexpected (3.2.1, 3.2.2).
- [url] Navigation and repeated components are in the same order and named the same way across pages (3.2.3, 3.2.4).
- [url] Time limits, such as checkout or session timeouts, can be turned off, adjusted or extended with a warning
  (2.2.1).
- [url] Dialogs move focus in, keep it inside, close on Escape and return focus to the trigger.
- [code] Common breakers: `outline: none` without a replacement; `div` or `span` with click handlers; custom selects,
  date pickers and carousels without keyboard support.

## Names, roles and states

- [url] Every control has an accessible name that matches its visible label (4.1.2, 2.5.3); icon-only buttons named.
- [url] Buttons do things, links go places; toggles expose their state (`aria-expanded`, `aria-pressed`).
- [url] Status messages (added to cart, saved, errors) announced without moving focus (4.1.3), through a live region.
- [code] ARIA only where native HTML cannot do it; no `role="button"` on a `div` when a `button` would do.

## Structure

- [url] Page title unique and descriptive (2.4.2); `lang` on the page (3.1.1).
- [url] Headings exist where the content has sections and are marked up as headings (1.3.1); they describe their
  section (2.4.6).
- [url] Lists, tables and form groups use the matching elements (1.3.1).
- Best practice, not a WCAG failure on its own (report as `usability` or P3): one `main` landmark, navigation in
  `nav`, heading levels not skipped.

## Perceivable

- [url] Text contrast 4.5:1, large text 3:1 (1.4.3); control borders, focus rings and icons 3:1 (1.4.11).
- [url] Images: meaningful `alt`, empty `alt` on decoration (1.1.1). Product images describe what matters to buy.
- [url] Video captioned (1.2.2); audio has a transcript; video has audio description where visuals carry meaning
  (1.2.5).
- [url] Text shown as text, not as images of text, except logos (1.4.5).
- [url] Content that appears on hover or focus (tooltips, menus) can be dismissed, hovered and stays until dismissed
  (1.4.13).
- [url] Colour is not the only signal for errors, required fields, links in text or stock state (1.4.1).
- [url] Text resizes to 200% without loss (1.4.4); content reflows at 320 CSS px without sideways scrolling (1.4.10);
  text spacing can be increased (1.4.12).
- [url] Motion: no flashing over three times a second (2.3.1); auto-playing carousels can be paused (2.2.2); large
  animations respect `prefers-reduced-motion` (best practice).

## Forms

- [url] Visible labels, not placeholder-only (3.3.2, 1.3.1); `autocomplete` on personal fields (1.3.5).
- [url] Errors identified in text next to the field and linked to it (3.3.1), with a suggestion (3.3.3); legal and
  financial submissions can be reviewed or undone (3.3.4).
- [url] Information already given is not asked again in the same process (3.3.7).
- [url] Sign-in has no cognitive test: paste and password managers allowed, no puzzle without an alternative (3.3.8).

## Mobile and pointer

- [url] Targets at least 24 by 24 CSS px or spaced so (2.5.8); 44 by 44 is the better aim for primary actions (2.5.5,
  AAA).
- [url] Multi-point or path gestures (pinch, swipe) have a single-tap alternative (2.5.1); actions fire on release
  and can be cancelled by moving away (2.5.2).
- [url] Dragging has a single-pointer alternative (2.5.7); actions do not depend on hover; orientation not locked
  (1.3.4).
- [url] Fixed headers and bottom bars leave enough content visible on a small phone.

## States

- [url] Every async action shows progress, then success or a recoverable error; buttons disabled while working.
- [url] Empty states (no results, empty cart, no orders) say why and offer the next step.
- [url] Errors are in plain language, say what happened and what to do, and keep the user's input.
- [url] Destructive actions ask for confirmation or can be undone.

## Navigation and copy

- [url] Main tasks reachable from the home page in a few steps; search finds products by the words customers use.
- [url] Help (contact, chat, FAQ) appears in the same place on every page (3.2.6).
- [url] Button labels say the action ("Add to cart", "Book Tuesday 10:00"), not "Submit" or "Click here".
- [url] Footer has contact, delivery, returns, privacy and terms where the site sells or collects data.
