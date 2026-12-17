# The idea ledger

Plain files in the user's output folder, so ideas from every company stay in one place and in version control if
the user wants them there.

```
<output_dir>/ledger/
  runs/<company-slug>-<YYYY-MM-DD>.json   one file per run; written by that run only
  LEDGER.md                               generated: every idea, ranked per product
  ledger.csv                              generated: one row per idea and product, for a spreadsheet
```

One file per run means two runs at the same time never edit the same file. Never edit another run's file, except to
set `status` and `ref` when the user decides or the idea ships, or to score a row for a new product (add the key to
that file's `run.products` and to the row's `fit`).

## Run file

```json
{
  "run": {
    "company": "Globex Invoicing",
    "date": "2026-12-01",
    "products": ["acme-books"],
    "lenses": ["onboarding", "pricing"],
    "access": "public",
    "memo": "teardowns/globex-invoicing-2026-12-01/memo.md"
  },
  "rows": [
    {
      "id": "globex-invoicing-01",
      "idea": "At most 12 words: what the product would build",
      "pattern": "At most 25 words: what the company does",
      "patternKey": "import-history-at-signup",
      "lens": "onboarding",
      "source": "teardowns/globex-invoicing-2026-12-01/memo.md#2-onboarding",
      "evidence": [{"url": "https://globex.example.com/help/import", "read": "2026-12-01", "kind": "claimed"}],
      "fit": {
        "acme-books": {"value": 4, "effort": "S", "confidence": 2, "status": "proposed", "ref": null,
                       "flags": [], "note": "At most 20 words"}
      }
    }
  ]
}
```

- `id`: `<company-slug>-NN`, unique across the whole ledger. A later run on the same company continues the
  numbering from the highest existing number.
- `patternKey` (optional): a short slug naming the pattern itself, not the company. Use the same key whenever the
  same pattern turns up at another company; check `LEDGER.md` for keys already in use. Rows sharing a key are
  repeats: the script lists the other companies under "seen also at" and sets confidence to 3.
- `supersedes` (optional): the id of an older row this one replaces, from a delta run. The older row drops out of
  the ranking; its file is not edited.
- `evidence`: at least one `{url or file, read: YYYY-MM-DD, kind: claimed, observed or user-supplied}`. The memo
  holds the full citations; this is the minimum the script can check.
- `fit`: exactly one key per product in `run.products`. `null` means the idea does not apply to that product.
- `priority` and `tier` are filled in by the script; do not write them by hand.

## Lens names

| Interview lens | `lens` value |
|---|---|
| onboarding and setup | onboarding |
| add-ons and modules | modules |
| home screen, to-dos and empty states | home |
| daily workflows | workflow |
| UI craft | ux |
| AI features and approvals | ai |
| developer platform and API | dev-platform |
| pricing and packaging | pricing |
| business model and go-to-market | gtm |
| ads and offers | ads |
| reviews and customer voice | reviews |
| competitive landscape | landscape |
| trust, security and compliance | trust |
| an integration with another product | integration |
| anything else | other |

## The script

`python3 <skill folder>/scripts/ledger.py <output_dir>/ledger` (on Windows, `python`). Standard library only. It:

- reads every `runs/*.json` (a byte-order mark is fine);
- fails, listing every problem, on a duplicate id, a value outside 1-5, an effort other than S, M or L, a confidence
  outside 1-3, an unknown status or lens, missing or undated evidence, a `fit` key missing from or not in
  `run.products`, or a `supersedes` that names no row;
- fills in `confidence` (1), `status` (`proposed`), `flags` and `ref` when missing, links repeats, then sets
  `priority` and `tier`;
- writes `LEDGER.md` and `ledger.csv` (cells that would start a spreadsheet formula are prefixed with `'`), and
  prints a one-line JSON summary.

It never edits the run files. Run it on the user's ledger folder, never inside the skill's own folder.
