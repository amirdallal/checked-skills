# Checks, misses and scoring

## The main-job test, by business type

A site **misses its main job** (`main-job`) when a phone visitor cannot do the thing they came for within about two
taps from the home page. Booking or ordering through a linked platform counts, as long as the link works.

| Type | Main job (at least one way to do it) | Also record |
|---|---|---|
| `food`: food and drink | Reserve (a booking platform or own form) **or** order (an ordering platform, own shop, delivery apps), whichever fits the place. A bar or counter cafe with neither is fine if it shows menu, hours and address. | Menu as HTML, PDF, image or none; hours; address or map; tap-to-call. |
| `beauty`: beauty and wellness | A Book button or link. "Call to book" counts only if the number is tappable. | Services or prices, hours, contact. |
| `studio`: studios and classes | A class schedule **or** sign-up, plus a way to contact them. | Pricing or intro offer, address. |
| `shop`: shops | Buy online, **or** at least products shown plus hours and address. | Shop platform, rough product count. |
| `home`: home services | A request-a-quote form, or a tappable phone or email on the home page. | Service area, photos of past work. |
| `other` | Name the main job in the evidence before testing it. | - |

## Core misses (any one makes a lead)

- `no-website`: only a social page, a map listing or a link-in-bio, or the domain is dead. Set `site: "none"`.
  Screenshot what does exist only if it is public without signing in.
- `broken`: the site is down, a parked domain, an expired certificate or a "coming soon" page; or a main button
  returns 404 or loops home; or a `mailto:` or `tel:` link is malformed; or a booking or order widget fails to load.
  Set `site: "broken"` when the whole site is down.
- `main-job`: fails the test above.
- `no-contact`: no email, form or tappable phone anywhere.
- `no-phone-layout`: the fingerprint says `noViewport` **and** the phone screenshot shows a shrunken desktop page.
  A page drawn entirely by script can lack the tag in its first HTML, so the screenshot decides.

## Supporting misses (never a lead on their own)

- `slow`: Lighthouse mobile Largest Contentful Paint over 10 s. Run once more to confirm; keep both runs.
- `stale`: the copyright year 3 or more years old, events or menus from a past season, dead social links.
- `hidden-on-phone`: the main button is desktop-only, or a pop-up covers the page with no way to close it.
- `pdf-menu`: the menu or price list is only a PDF or an image.
- `dated`: the fingerprint's `datedBuild` (jQuery 1 or 2, `<font>` tags, or no secure connection).
- `access`: Lighthouse accessibility under 80. Note the top two failing checks in plain words in the evidence.
- `overlay-gap`: an accessibility overlay is installed and Lighthouse still finds failing checks. Never name
  the vendor in a pitch.

## Other signals (recorded, not misses)

- **Builder:** Wix, Squarespace, GoDaddy and similar do-it-yourself builders (`diyBuilder`). It tells the user the
  likely pitch ("move off the builder") and the fee the business already pays.
- **Domain age:** `domainSince` and `archivedSince` say how long the business has been online, not when the site
  was last rebuilt. Colour for notes only.

## Lead score (computed by `scripts/leads.py`, never by hand)

| Signal | Points |
|---|---|
| `no-website` or `broken` | 4 (once) |
| `main-job` | 3 |
| `no-contact` | 3 |
| `no-phone-layout` | 3 |
| Each supporting miss | 1, up to 3 |
| `canPay`: a storefront or office, visible staff, many good reviews (one quick look at the listing) | 2, or 1 if only partly |
| `offers`: each of the user's offers (from the profile) that clearly fits | 1, up to 2 |
| `quickWin`: one small fix to pitch as a first paid job | 1 |

A site with no core miss is "checked, not a lead" whatever its other points.

## Write-up per site

- `finding`: one blunt line about the biggest miss.
- `evidence`: the pages, menus and link targets checked (required for any core miss).
- `quickWin`: the first job to pitch, in one line, leads only.
- `offers`: which of the profile's offers fit.
