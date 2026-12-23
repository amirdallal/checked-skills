# Security checks

Each check names what it needs: **[code]** source access, **[url]** the running site, **[login]** test accounts.
Probes are examples. The Node and Next.js ones are the most detailed; for other stacks, apply the same intent with
that stack's tools, and say in the report that you did. Chapter numbers refer to OWASP ASVS 5.0.

## 1. Access control (ASVS V8)

- [code] List every handler that reads or writes by id. Each must load the object with the caller's identity in the
  query, or compare the owner after loading. A handler that takes an id from the URL or body and returns the row is a
  finding (CWE-639).
- [code] Server-side gate on every admin or staff endpoint, not only in the page or menu. Hidden buttons are not a gate.
- [code] The server never trusts role, price, discount, quantity limits or user id sent by the browser.
- [code] Row-level policies, where the database has them, are enabled on every table holding user data, and a
  service or admin key that bypasses them is used only in server code that does its own check.
- [login] With customer A signed in, request one of customer B's objects by id. Expect 404 or 403. One request.
- [login] With the lowest staff role, call one endpoint reserved for a higher role. Expect 403.

Probes:
- Next.js: every file containing `"use server"` and every `app/**/route.ts`; check each exported handler for an auth and
  ownership check before the data call.
- Express or Fastify: list `router.(get|post|put|patch|delete)` and check the middleware chain for each.
- Django: views without `login_required` or permission classes; querysets not filtered by `request.user`.
- Rails: controllers without `before_action :authenticate_*`; `find(params[:id])` without a scope.
- Laravel: routes outside an `auth` middleware group; policies not called in controllers.
- Postgres row-level security: tables in migrations without `enable row level security`; policies using
  `using (true)`.
- Hosted platforms: staff accounts and their permissions, the apps or plugins on the site and the scopes each holds.

## 2. Authentication and sessions (ASVS V6, V7)

- [code, url] Session cookies: `HttpOnly`, `Secure`, `SameSite=Lax` or stricter; inspect `Set-Cookie` on sign-in.
- [code] Sessions expire and rotate on sign-in and on privilege change; sign-out invalidates server-side.
- [code] Reset and invitation tokens: random from a secure source, stored hashed, single use, short expiry, compared in
  constant time.
- [code, url] Rate limit or lockout on sign-in, reset and one-time-code endpoints. Check code or configuration; do not
  test it by hammering the endpoint.
- [code, url] Sign-in and reset answers do not reveal whether an email has an account. Read it in code first; testing
  the reset form live sends a real email, so ask before doing it, and only with a test address.
- [code] Passwords stored with a slow, salted hash (Argon2id, scrypt, bcrypt or PBKDF2 with a high work factor), never
  reversible or a fast hash (CWE-916).
- [code] State-changing requests protected against cross-site request forgery: framework CSRF tokens, or session
  cookies with `SameSite` plus an origin check (CWE-352).

Probes: WordPress keys and salts set in its main configuration file, `DISALLOW_FILE_EDIT` on, XML-RPC disabled if
unused, user enumeration through `/?author=1` and the REST users endpoint, admin accounts with two-factor; WooCommerce
order and customer endpoints requiring keys.

## 2a. Tokens and third-party sign-in (ASVS V9, V10)

- [code] Self-contained tokens (JWT and similar): signature verified with a fixed algorithm (no `none`, no algorithm
  taken from the token), expiry checked, audience and issuer checked, no secrets inside.
- [code] OAuth or OpenID sign-in: `state` checked, PKCE used for public clients, redirect URIs exact, tokens kept out of
  URLs and browser storage where avoidable.
- [code] Staff accounts can and should use multi-factor sign-in.

## 3. Secrets (ASVS V13, V14)

- [code] No keys in the repository or its history. Search without printing values. In the whole history (every branch, tag,
  remote branch and stash), find the commits that added or removed each provider's documented key prefix (the version control system's search by
  changed text), listing commit ids and file names only. In the current tree, list only the names of the files that
  contain it. Or use a secret scanner in its redacting mode, if one is already present. Never print a commit's changes, and
  never run a search that prints the matching lines. Report the commit, file and line, never the value.
- [code] Search for key prefixes from the providers the profile lists (payment, email, cloud, database); look each
  prefix up in the provider's documentation.
- [code] Variables exposed to the browser (`NEXT_PUBLIC_*`, `VITE_*`, `PUBLIC_*`, `REACT_APP_*`) hold nothing secret.
- [code] Example env files contain placeholders only.
- [url] The built JavaScript contains no secret: search the downloaded bundles for key prefixes.

## 4. Payments and webhooks (ASVS V2, V4)

- [code] The amount charged is computed on the server from the catalogue, never taken from the request.
- [code] Every webhook verifies the provider's signature with the raw body before parsing.
- [code] Each event id is recorded before acting, so a replay does nothing (CWE-294 style replay, CWE-841 flow).
- [code] Fulfilment happens on the provider's confirmed event, not on the browser's return to a success page.
- [code] Refund and cancel actions are staff-only and logged.
- [url, code] Payment pages: every script on a page that collects card data is listed, authorized and checked for
  integrity, and changes to those pages and their headers are detected. Sites that take cards under PCI DSS 4.0.1
  have these as requirements 6.4.3 and 11.6.1; a hosted payment page or embedded provider fields reduce, but do not
  remove, the duty for the page that embeds them.

## 5. Input and output (ASVS V1, V2)

- [code] Schema validation at every server boundary (Zod, Pydantic, strong parameters, form requests).
- [code] No string-built SQL or shell commands with user input (CWE-89, CWE-78).
- [code] Raw HTML insertion (`dangerouslySetInnerHTML`, `|safe`, `html_safe`, `{!! !!}`, `v-html`) only with
  sanitized input (CWE-79).
- [code] Redirect targets from the request are checked against an allowlist (CWE-601).
- [code] Server-side fetches of user-given URLs are restricted to allowed hosts (CWE-918).

## 6. Files (ASVS V5)

- [code] Uploads: type checked by content, not only extension; size limit; stored outside the web root or in object
  storage with private access; generated names (CWE-434, CWE-22).
- [code] Private files are served through a check or short-lived signed URLs.

## 7. Headers and transport (ASVS V3, V12)

- [url] Request only the response headers, without following redirects, of the home page, a signed-in page and an API
  route. Expect: HTTPS redirect, HSTS,
  `Content-Security-Policy` (at least `frame-ancestors`, `object-src 'none'`, no `unsafe-inline` for scripts where
  avoidable), `X-Content-Type-Options: nosniff`, `Referrer-Policy`, a `Permissions-Policy`.
- [url] CORS: `Access-Control-Allow-Origin: *` together with credentials, or a reflected origin, is a finding.
- [url] TLS: no old protocol versions; certificate valid. Public TLS checkers can publish the host names they scan;
  use their "do not show results" option, or check from this machine with a TLS client already present, and ask the user
  first.

## 8. Dependencies (ASVS V15)

- [code] Run the ecosystem's own dependency audit (JavaScript, Python, Ruby and PHP each have one, in the package
  manager or as a separate tool): the report only, never its automatic fix, and without development-only packages where
  it can leave them out. If the tool is not present, ask before adding or downloading it, or list the dependency audit under
  "Not checked". Report high and critical items that are reachable in production code.
- [code] Framework on a supported version line with current security patches.
- Hosted platforms: themes, apps and plugins updated; abandoned ones listed.

## 9. Logging and errors (ASVS V16)

- [url] Error pages show no stack trace, query, path or version.
- [code] Sign-in failures, permission denials, role changes and refunds are logged with who and when, without secrets.

## Severity hints

- Reading or changing another user's data, unauthenticated admin actions, charging the wrong amount, a live secret in
  the repository: P0.
- Missing webhook signature check, missing rate limit on sign-in, missing CSP on a site with user content: P1.
- Missing secondary headers, verbose errors on a staging host: P2 or P3.
