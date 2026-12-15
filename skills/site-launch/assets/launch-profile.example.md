# Launch profile

Fill this in once per launch. The agent reads it as data and asks for anything left blank; it never guesses a
domain, a host or a mail provider. Leave secrets out: no passwords, keys or tokens belong here.

## Domains

- Main domain (where the site will live): `example.com`
- Canonical host (apex or www): `www`
- Old domain(s), if different from the main: `old-example.org`
- Redirect-only domains (forward to the main, nothing else): `exmpl.co`
- Scenario: old domain main / new domain main (see the skill's scenarios)

## Where things are

- New site's host and project: `Vercel, team acme, project acme-site` (or Netlify, Cloudflare Pages, own server)
- Preview address the new site answers on today: `https://acme-site.vercel.app`
- How the preview is kept out of search today: `SITE_INDEXABLE unset -> robots meta noindex` (an env flag, a robots
  meta, robots.txt, a password page)
- Who controls DNS for each domain (registrar or DNS host), and who will make the edits: `the owner, at <registrar>`
- Where mail for each domain is handled (or "no mail"): `<mail provider>`
- Redirect map: `redirects.csv` (from the harvest)
- The site's own launch checks, if it has any: `npm run build && npm test`

## The day

- Date and start time, and who is present:
- The last good production deployment (rollback target):
- Search Console: a verified Domain property for each domain that will redirect? yes / no
- Business listing (for example a Google Business Profile) and who edits it:
- Where drafts and notes for this project go:
