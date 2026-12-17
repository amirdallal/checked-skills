# Domain scenarios

Decide with the site's owner, not for them, and write the choice down. A launch is one main scenario plus any
number of redirect-only domains. "Both sites live" is never a scenario beyond a preview: two live copies compete
with each other in search.

| | Old domain main | New domain main | Redirect-only |
|---|---|---|---|
| What happens | The new site moves into the domain the owner already uses | A new domain becomes primary; the old apex and www redirect to it | An extra domain only forwards to the main one |
| Recommend when | The old domain carries the email, the business listing and the backlinks | The owner wants the new name and accepts the cost | A short or alias domain, often bought for email |
| Search cost | None: the domain's history stays | Some standing is lost for a while; Change of Address limits it | None |
| Gate 1 (indexing) | open indexing on the old domain's build | open indexing on the new domain's build | none |
| Gate 2 (redirect domains) | the preview domain and any alternates, if they should forward | old apex and old www (and alternates) | this domain and its www |
| Gate 3 (DNS) | web records on the old domain (or a nameserver move) | web records on the old domain point at the new host; the new domain's records already serve | web records on this domain |
| Gate 4 (old URLs) | on the old domain itself | on both old hostnames, landing on the new domain | the path is kept; spot-check a few |
| Search Console | submit the sitemap; no Change of Address | submit the sitemap on the new property; **Change of Address** on the old one (needs a verified Domain property made before the switch) | nothing, unless it had its own indexed site |
| Business listing | unchanged, if it already shows this domain | website field to the new domain | unchanged |
| Mail | MX untouched | MX untouched on both | MX untouched |

## Variants

- **Nameserver move (old domain main).** The old host's DNS is retired and the whole zone moves to a new DNS host.
  Rebuild the whole zone on the new host first from the owner's **full zone export** at the current DNS host (a
  lookup snapshot cannot list names nobody asked for, such as DKIM selectors or old subdomains): MX, SPF, DKIM,
  DMARC, verification TXT records, everything. Here the mail records do move to a new DNS host, with the same
  values: "MX untouched" means the values, and proving them on the new nameservers is the gate. Ask the new nameservers directly for MX before switching: no MX in their answer means do not
  switch. Send a test email from an outside account right after the switch. Rollback is setting the old
  nameservers back, so the old DNS host keeps its zone untouched for at least 14 days.
- **Record edit.** The registrar keeps DNS; only the apex A (and AAAA) records and the www CNAME change. Some
  registrars group records into "presets" (the site's records in one, the mail provider's in another): remove or
  edit only the site's preset.
- **Canonical host.** Pick apex or www as canonical before the day; the other redirects to it. If the old host
  redirected apex to www, a fresh www-to-apex redirect can loop through stale caches: serve www directly for a day,
  then redirect.
- **A path the new site reuses.** The redirect map calls out an old path the new site also serves with different
  content (the old `/about` was a gallery). A host-level redirect domain answers at the edge and keeps the path, so
  `/about` would land on the new `/about`. Serve the old host as a normal domain instead and add a redirect rule
  that matches only the old host for that path (most hosts can condition a rule on the host; see
  [hosts.md](hosts.md)), plus a catch-all for the old host's other paths after the specific rules.
