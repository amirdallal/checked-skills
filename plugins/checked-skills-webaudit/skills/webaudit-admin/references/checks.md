# Admin checks

**[code]** source; **[login]** a test account per role on a non-production environment; **[url]** the admin in a browser.

## Mapping the admin surface

- Next.js: pages and `route.ts` files under the admin segment; files with `"use server"`; middleware matchers.
- Express or Fastify: routers mounted under the admin prefix and their middleware.
- Django: admin site registrations and `ModelAdmin` permission methods; staff-only views.
- Rails: `namespace :admin` routes; controllers' `before_action`; Pundit or CanCanCan policies.
- Laravel: route groups with admin middleware; Gates and Policies; Filament or Nova resources.
- Hosted platforms and CMSs: staff roles and their permission lists in the platform's settings; apps or plugins
  that add admin screens.

## Permission matrix

- [code] Every admin action has a server-side check naming the permission it needs. A check only in the page, the menu
  or a hidden button is not a gate.
- [code] Bulk actions, exports and API endpoints behind admin screens are gated like the screens.
- [code] Role and permission tables cannot be written by roles below the top one; no endpoint lets a user change their
  own role; the last owner cannot be removed or demoted.
- [code] Permission results that are cached are invalidated when roles change.
- [login] For each role, attempt two or three actions it should not have (a read of a restricted page, a write to a
  test record). Expect 403 or a redirect, and no change.

Matrix row shape:

| Action | Intended roles | Actual (server) | Confirmed | Finding |
|---|---|---|---|---|
| Refund order | owner, finance | owner, finance, support | yes, as support: 200 | ADM-002 |

## Data exposure

- [code, login] Customer personal data (address, phone, email) visible only to roles that serve customers.
- [code, login] Payment data limited to what the provider allows showing (brand, last four, expiry); never full card
  numbers.
- [code, login] Cost, margin and supplier prices hidden from roles that do not need them.
- [code] Exports: who can run them, what they include, whether they are logged.

## Forms

- [code] Every admin write validated on the server: types, ranges (no negative prices or stock unless allowed),
  lengths, allowed values, ids that exist and belong to the same store or account.
- [code] Money stored in minor units or decimals, never floats.
- [code] Uploads checked for type and size; rich text sanitized before display to other staff or customers.

## Destructive actions

For each delete, cancel, refund, role change, bulk edit and data export:

| Action | Confirmation | Permission | Logged | Undo or warning |
|---|---|---|---|---|

- [url, login] Confirmation names what will happen and to what ("Delete 3 products"), not just "Are you sure?".
- [code] Soft delete where history matters; hard delete only with a clear warning.

## Audit log

- [code] Written for every sensitive action: sign-in, role and permission changes, refunds, deletions, exports,
  settings changes.
- [code] Each entry has actor, action, target, time, and before and after values where they apply; no secrets.
- [code] Append-only for every role, including the top one where possible; retention defined.
- [code] A failure to write the log is itself logged, and the policy (block the action or not) is deliberate.

## Invitations and roles

- [code] Invite tokens random, stored hashed, single-use, expiring (days, not months).
- [code] Accepting an invite assigns the invited role, not a role chosen by the accepter.
- [code] Removing a staff member ends their sessions and revokes API keys.

## Integrity

- [code] Foreign keys, not-null and unique constraints match the rules the admin enforces; the database refuses what
  the form refuses.
- [code] Stock cannot go below zero silently; prices cannot publish empty.
- [code] Soft-deleted records excluded from the storefront, reports and exports consistently.

## Daily use

- [url, login] Tables paginate on the server and load quickly with realistic data; filters and search work.
- [url, login] Forms and buttons behave the same across sections; save gives feedback; errors say what to fix.
- [url, login] Usable on a tablet if staff work on one.
- [url, login] Failed saves show an error and keep input; nothing reports success after failing.
