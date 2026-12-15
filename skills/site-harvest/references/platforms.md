# Platform notes: exports and full-size images

Check each platform's own help pages on the day: export menus move. These notes say what to ask for and what the
crawl misses.

## Exports

| Platform | What to ask for | What it misses |
|---|---|---|
| WordPress | Tools > Export > All content (WXR XML), plus a zip of `wp-content/uploads` from the host | Footer and widget text, theme-hard-coded text, category and date archives (add those URLs by hand) |
| Squarespace | Settings > Export (WordPress format, covers some page types only) | Product, event and gallery pages often; the crawl is the source for those |
| Wix | No full export: the crawl is the source | Content loaded by script after the page (check a page's text against the browser view) |
| Shopify | Products CSV export; pages and blog posts by copy or the Admin API | Theme section text (in the theme's JSON templates) |
| Webflow | CMS collections as CSV; static pages by the crawl | Text set in interactions |
| Hand-built or unknown | A zip of the web root from the host | Nothing, if it is complete: crawl it with `--from-dir` |

Put an export in its own new empty folder. Extract clean text per item from it rather than trusting the crawl:
page builders hide content in shortcodes and encoded blocks (one export held over a hundred product cards the crawl
never saw). Then triage: theme-demo pages, lorem ipsum, unused shop pages and reprinted third-party articles are
JUNK-SKIP, listed with the reason. Where the crawl and the export disagree, the export wins for body copy and the
owner decides facts. The export usually misses footer text, so keep the crawl's footer blocks.

## Full-size images

`crawl.py` lists one row per image in `images.tsv`, keyed by the largest copy the host is known to serve. It already
knows these patterns:

| Host | Resized URL | Full-size rule |
|---|---|---|
| Squarespace CDN | `...?format=500w` | `?format=2500w` (or `--size original`) |
| WordPress uploads | `photo-1024x683.jpg`, `photo-scaled.jpg` | drop `-WxH` and `-scaled` |
| Wix static | `.../v1/fill/w_400,h_300,.../photo.jpg` | cut the path at `/v1/` |
| Shopify CDN | `photo_400x.jpg` | drop `_WxH` |
| Next.js optimiser | `/_next/image?url=%2Fphoto.jpg&w=640` | the `url=` value |
| Any `srcset` | several widths | the widest listed |

When the full-size URL fails, `fetch_images.py` falls back to the URL as seen. Anything whose long edge is under the
size the new design needs (ask; 1800 px is a common floor for a full-width photo) goes on the "ask for originals"
list.

## A saved copy

To harvest a site that is already down, behind a login you hold, or simply without touching it again: save it once
(for example `wget --mirror --adjust-extension --page-requisites --no-parent https://www.example.com/`), then run
`crawl.py <site URL> <out> --from-dir <saved folder>`. wget saves into a folder named after the host
(`www.example.com/`): point `--from-dir` at that folder. The saved folder is read as the site: `/about` is found as
`about`, `about.html` or `about/index.html`. The same folder serves the images to `fetch_images.py`, but only those
on the site's own host: images on a CDN are not in a saved copy, and come back as failed.
