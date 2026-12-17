# Worked example (fictional)

Every business, address and number here is made up. The phone numbers use the 555-01xx range kept for fiction.

## Input

> scout leads on Main Street in Springfield: restaurants, salons and shops. Stop at 10 leads. My offer profile is
> attached.

The profile lists the offers `website`, `online ordering` and `care plan`, and skips Example Bakery.

## One site, step by step

1. **Screen.** Lucky Noodle's home page at 412 x 915: a photo, an address and a "Menu" link. No Reserve, Order or
   delivery link in the page, the phone menu or the footer. "Menu" opens a 6 MB PDF.
2. **Fingerprint:** `python3 <skill folder>/scripts/fingerprint.py luckynoodle.example.com --out lead-scout/fp/lucky-noodle-springfield.json`
   reported `builder: Wix`, `copyrightStale: true` (© 2019), no booking or ordering links.
3. **Deep check** (it is a lead): Lighthouse mobile score 41, LCP 7.9 s (not "slow": under 10 s), accessibility 72
   (two images with no description, one link with no name), so it also gets `access`. Fingerprint with `--history`:
   online since 2011.
4. **Write-up:** finding "No way to reserve or order; the menu is a 6 MB PDF."; quick win "Turn the PDF menu into a
   page with an Order button."; contact: the phone number printed on the site. No owner name recorded.
5. **Save** the row to `data/sites.json` (the first row of [the example file](scout/data/sites.json)).

Glow Studio became a lead because its phone screenshot showed the shrunken desktop page the fingerprint predicted
(`noViewport`). Corner Books was checked and is not a lead: slow alone never makes one. Big Burger was skipped as a
chain.

## Output: LEADS.md after `leads.py`

| score | name | town | type | finding | misses | quick win | status |
|---|---|---|---|---|---|---|---|
| 11 | Lucky Noodle | Springfield | food | No way to reserve or order; the menu is a 6 MB PDF. | main-job, pdf-menu, stale, access | Turn the PDF menu into a page with an Order button. | new |
| 7 | Glow Studio | Springfield | beauty | Desktop page shrunk onto phones; the Book link is there but tiny. | no-phone-layout, dated | A phone-friendly home page with a big Book button. | new |

Lucky Noodle's 11: misses its main job 3, three supporting misses 3, can likely pay 2, fits two offers 2, quick win 1.
`leads.csv` carries the same rows plus every reason (`scoreWhy`), the contact route, and the non-leads.

## Output: the chat report

- 3 sites checked on Main Street, 2 leads, 1 skipped (chain).
- Top: Lucky Noodle (11), Glow Studio (7).
- Not covered yet: the business association's home-services list.
- Next: the shops on Oak Avenue.
