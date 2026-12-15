# Host steps: Vercel worked in full, the others in outline

Every command marked WRITE runs only after the user's go for its gate. Never print or decrypt an environment
value: production values are often stored write-only, and the read-only checks (`check_live.py`) are the proof.

The five things a launch asks of any host:

| Step | Gate | What it means |
|---|---|---|
| Open indexing | 1 | Whatever keeps the production build noindex today stops: an environment flag, a robots meta in the layout, a `Disallow: /` in robots.txt, a password or "coming soon" page. Then a fresh production build. |
| Add the launch hostnames | A4 | The main domain (apex and www) is attached to the project, so the host can say which DNS records it wants and issue a certificate. Nothing changes for visitors until DNS points there, **unless the host also runs the domain's DNS** (Vercel DNS, Netlify DNS, a Cloudflare zone): then attaching can write web records at once, so it is a Gate 3 DNS change, snapshotted first and named in the go. |
| Redirect domains | 2 | Each forwarding hostname is attached as a permanent redirect to the main domain, keeping the path. |
| Certificates | 4.2 | Usually automatic once DNS points at the host; a manual re-issue exists for when it stalls. |
| Roll back | C | Promote the last good build; detach redirect domains; close indexing again. |

## Vercel (worked example)

Tested on Vercel CLI 54.4.1 (2026-10-13). Run in the site's repository, linked to its project (`vercel link`).
`<team>` is the team slug, `<project>` the project name.

**Open indexing (Gate 1).** The variable names are the site's own (`SITE_INDEXABLE` below is an example): read the
site's code for what gates the robots meta and robots.txt.

```
vercel env ls production --scope <team>                                         # read: names only
vercel env add SITE_INDEXABLE production --value true --scope <team>            # WRITE (add --force to overwrite)
vercel env add SITE_URL production --value https://www.example.com --scope <team>   # WRITE, if the site builds absolute URLs
vercel env rm SITE_PASSWORD production --yes --scope <team>                     # WRITE, only if a holding page was on
vercel ls <project> --environment production --scope <team>                     # read: the newest Ready deployment
vercel redeploy <deployment url> --target production --scope <team>             # WRITE: env changes reach new builds only
vercel inspect <new deployment url> --scope <team>                              # read: READY
```

A flag compared exactly (`=== "true"`) fails silently on a stray space or newline: the checks catch it.

**Launch hostnames (A4) and redirect domains (Gate 2).** One body file per hostname:

```json
{ "name": "example.com" }
{ "name": "www.example.com", "redirect": "example.com", "redirectStatusCode": 308 }
{ "name": "old-example.org", "redirect": "example.com", "redirectStatusCode": 301 }
```

```
vercel api "/v10/projects/<project>/domains?slug=<team>" --method POST --input apex.json     # WRITE
vercel domains inspect example.com --scope <team>                                         # read: the records it wants
```

A domain redirect keeps the path, so the site's own redirects still apply after it: two permanent hops, which
search engines follow. For an old host that needs host-conditioned rules (a reused path; see
[scenarios.md](scenarios.md)), attach it as a normal domain and add `redirects()` rules in `next.config.*` (or
`vercel.json` `redirects`) with `has: [{ "type": "host", "value": "old-example.org" }]`, the specific paths first,
then a catch-all for that host.

**Certificates (Gate 4.2).**

```
vercel domains inspect example.com --scope <team>                       # read: configured, certificate state
vercel certs issue example.com www.example.com --scope <team>           # WRITE: only after ~15 min without one, and no CAA in the way
```

Early connection failures right after issuing are the certificate propagating: re-run before diagnosing.

**Rollback (Part C).**

```
vercel promote <last good deployment url> --scope <team>                                     # WRITE
vercel api "/v9/projects/<project>/domains/<domain>?slug=<team>" --method DELETE             # WRITE, per redirect domain
vercel env rm SITE_INDEXABLE production --yes --scope <team>                                 # WRITE
vercel redeploy <current production deployment> --target production --scope <team>          # WRITE
```

Read deployment and domain status from the API or dashboard rather than by polling the live site in bursts:
scripted bursts can trip bot protection, and its 403s look like an outage.

## Netlify (outline)

Indexing: the site's own flag in Site configuration > Environment variables (or `netlify env:set`), and remove
any password protection; then trigger a production deploy. Hostnames: Domain management > Add a domain. Netlify
redirects only the www/apex pair of the primary domain by itself; any other domain alias **serves the site** rather
than redirecting, which leaves two copies in search. Add a host rule per redirect domain in `_redirects`, forced
with `!` so it applies even where a file exists: `https://old-example.org/* https://example.com/:splat 301!`
(and the same for its www). Path redirects: `_redirects` or `netlify.toml`, matched on host by writing the full
old URL as the source, specific paths before the catch-all. Certificates: Domain
management > HTTPS > Verify DNS configuration, then Renew. Rollback: Deploys > a previous deploy > Publish deploy.

## Cloudflare Pages (outline)

Indexing: the project's environment variables for Production, then a new deployment; remove any Access policy
that guarded the preview. Hostnames: Custom domains > Set up a domain. An **apex** domain needs the domain's zone
on Cloudflare (a nameserver move: the scenarios.md variant); a subdomain such as www can stay at another DNS host
with a CNAME. When the zone is on Cloudflare, setting up the domain writes the record itself: that is a DNS change
(Gate 3), and you still read it back. Redirects: `_redirects` in the build output for paths; a Bulk Redirect or a
redirect rule for whole hostnames. Rollback: Deployments > a previous deployment > Rollback.

## A plain server (nginx shown)

Indexing: remove the `X-Robots-Tag: noindex` header or the robots meta, and the `auth_basic` block if the
preview had one; reload. Redirect domains: a `server` block per old hostname with
`return 301 https://example.com$request_uri;`. Certificates: the ACME client the server uses, for every hostname
the server answers, the old ones included, or their HTTPS redirects fail before they redirect (for example
`certbot --nginx -d example.com -d www.example.com -d old-example.org -d www.old-example.org`), after DNS points at
it. Rollback: restore the previous
configuration and release from version control, then reload.

Check the host's own documentation on the day for every outline above; dashboards move.
