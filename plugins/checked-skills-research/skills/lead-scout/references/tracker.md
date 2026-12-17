# Tracker files

Everything lives in the working folder (default `lead-scout/`). The JSON files are the source of truth; `LEADS.md`
and `leads.csv` are generated from them by `leads.py`.

```
<output_dir>/
  data/sites.json            a list of site rows, one per business checked
  data/covered-areas.json    a list of area rows
  shots/<id>-m.jpg, -d.jpg   phone and desktop first-screen screenshots (aim for under 120 KB each)
  fp/<id>.json               fingerprint output
  lh/<id>.json               Lighthouse summary: score, lcp, cls, mb, seo, a11y (delete the full report)
  LEADS.md, leads.csv        generated
  log.md                     one entry per session
```

Keep the folder out of any public repository: it holds business contact details.

## Site row

```json
{
  "id": "lucky-noodle-springfield",
  "name": "Lucky Noodle",
  "town": "Springfield",
  "area": "Main Street",
  "type": "food",
  "url": "https://luckynoodle.example.com",
  "site": "ok",
  "round": "R1",
  "checked": "2026-12-14",
  "source": "Main Street business directory",
  "misses": ["main-job", "pdf-menu", "stale", "access"],
  "finding": "No way to reserve or order; the menu is a 6 MB PDF.",
  "evidence": ["home (phone and desktop)", "phone menu", "footer", "/menu: PDF only", "no booking or order links"],
  "quickWin": "Turn the PDF menu into a page with an Order button.",
  "offers": ["website", "online ordering"],
  "canPay": 2,
  "lh": {"score": 41, "lcp": 7.9, "cls": 0.02, "mb": 6.4, "seo": 83, "a11y": 72},
  "fp": {"builder": "Wix", "overlay": null, "copyrightStale": true, "domainSince": "2011-04-02"},
  "shots": {"m": "shots/lucky-noodle-springfield-m.jpg", "d": "shots/lucky-noodle-springfield-d.jpg"},
  "contact": {"kind": "phone", "value": "+1 555 0100"},
  "status": "new",
  "notes": ""
}
```

- `id`: a slug of name and town. `type`: food, beauty, studio, shop, home or other. `site`: ok, broken or none
  (`url` may be null only when `site` is none).
- `misses`: tags from [the checks](checks.md). Leave `lead` and `score` out: the script computes them.
- `canPay`: 0, 1 or 2. `offers`: names from the user's profile.
- `contact`: leads only, exactly `{kind: email, form or phone, value}`: the business's own published route, a
  contact form or role address before a phone, never a person's name.
- `fp`: the few fingerprint keys worth keeping in the row (`builder`, `overlay`, `copyrightStale`, `domainSince`);
  the full output stays in `fp/<id>.json`.
- `skipReason`: `chain`, `agency` or `client` when ruled out; the script leaves skipped rows out of the ranking.
- `status`: new, contacted, replied, call-booked, not-interested or skip. Only the user changes it.

## Covered-area row

`{"area": "Main Street", "town": "Springfield", "source": "Main Street directory", "date": "2026-12-14",
"checked": 18, "leads": 5, "done": true, "note": "food and beauty only"}` (`done` is true or "partial").
