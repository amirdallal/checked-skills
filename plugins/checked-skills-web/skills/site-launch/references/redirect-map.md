# The redirect map: `redirects.csv`

One file carries every old URL from the harvest to the launch. `site-harvest` writes it, people fill it in, and
`site-launch` checks the live site against it. Both skills ship this same page, word for word.

## Columns

`old_url,new_url,action,note`, UTF-8, comma-separated, one header row, one row per old URL.

| Column | Value |
|---|---|
| `old_url` | The absolute URL as the old site served it, scheme and host included (`https://www.example.com/about-us`). Keep the trailing slash and query string exactly as served. |
| `new_url` | Where it must land: a root-relative path (`/about`, `/services#boilers`) or an absolute URL. Empty when `action` is `keep` (same path on the new site) or `410`. |
| `action` | `301` moved permanently (a `308` from the host also passes), `keep` the same path serves the right page, or `410` gone on purpose (a `404` also passes). |
| `note` | Free text: why, who decided, "query URL: check by hand", "old site already answered 404". |

## Rules

1. Every old URL gets a row: every page that answered 200, every linked PDF, every URL in the old sitemap that
   already answered 404, and every query-string URL (`/?p=123`).
2. No chains: a `new_url` is never another row's `old_url`. Point both straight at the final page.
3. No duplicates: two rows whose `old_url` differs only by case or a trailing slash are one URL; keep the form the
   old site served and drop the other.
4. Hacked-site spam URLs are `410`, never redirected to the home page.
5. A retired page goes to its nearest equivalent (`/cart` to `/shop`), not to the home page by default. A home-page
   redirect for content that no longer exists reads as a soft 404 to search engines; `410` is more honest.
6. Watch a path the new site reuses for different content (the old `/about` was a photo gallery, the new `/about` is
   the team). If `action` is `301` and the new site also serves that path itself, the redirect must be one that only
   the old host answers, or old visitors land on the wrong page. Say so in `note`.
7. Keep the redirects live as long as you can, at least a year (Google Search Central's site-move guide).

## Opening it in a spreadsheet

The file starts with no byte-order mark. Read it with a BOM-tolerant reader (`utf-8-sig`) if a spreadsheet saved
it. A cell that starts with `=`, `+`, `-` or `@` was written with a leading `'` so a spreadsheet does not run text
from the old site as a formula; remove the quote only if the value is really meant to start that way.

## Example

```csv
old_url,new_url,action,note
https://www.example.com/,,keep,
https://www.example.com/about-us,/about,301,
https://www.example.com/services/,/services,301,old site served the trailing slash
https://www.example.com/contact.html,/contact,301,
https://www.example.com/files/price-list.pdf,,keep,PDF copied to the new site
https://www.example.com/?p=123,/journal/first-post,301,query URL: check by hand
https://www.example.com/old-offer,,410,old site already answered 404
```
