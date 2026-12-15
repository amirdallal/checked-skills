# The review, point by point

Work through every point for each change. Each leak vector has an id (V01 to V14) to cite in findings. The points
hold for any stack; [postgres-rls.md](postgres-rls.md) adds the database side when isolation is row-level security,
and [app-scoping.md](app-scoping.md) the per-stack detail when the app enforces it.

For audit write-ups: V01 to V06 and V10 are instances of OWASP API Security Top 10 (2023) API1, Broken Object Level
Authorization; V12 and V13 of API5, Broken Function Level Authorization.

## 1. The isolation model

Name it before reviewing anything, from the profile or the code. Everything after depends on it.

| Model | Where isolation lives | What usually breaks |
|---|---|---|
| Shared tables, row-level security | The database, per query | Privileged connections that skip it; policies; views and functions |
| Shared tables, app-level scoping | Every query in the app (`WHERE tenant_id = ?`, an ORM scope or middleware) | One query that forgets the filter; raw SQL; joins |
| Schema per tenant | The connection's search path or schema prefix | A connection reused with the last tenant's search path; shared tables |
| Database per tenant | The connection string | The routing that picks the connection; cross-database jobs |

Many systems mix two (row-level security as a backstop under app-level scoping). Say which layer is the guarantee and
which is defence in depth, and review the guarantee hardest.

## 2. Where the tenant comes from (V01, V02)

For every entry point in the change (route, RPC, GraphQL resolver, job, webhook, CLI, scheduled task), trace the tenant
to its source. Acceptable sources: the authenticated session or a server-signed token claim that the user cannot edit,
or a server-side lookup from something the user owns (a membership row).

- **V01 Tenant from the request.** A tenant id in the body, query string, path or a header the client sets, used
  without checking the user belongs to it. The commonest leak. A path segment like `/t/:tenant/...` is fine only if
  the code checks membership on every request.
- **V02 Editable identity.** A claim the user can change (profile metadata, a cookie that is not signed, a
  client-set header) treated as authoritative.
- **Multi-tenant users.** When one user belongs to several tenants, the "current tenant" must be chosen per request
  and checked against membership each time, not cached from the first request of the session.

## 3. Every data access is scoped (V03, V04, V05)

- **V03 Missing filter.** A query on a tenant table without the tenant condition (app-level model), or a lookup by
  global id alone: `find(id)` returns another tenant's row if the ids are guessable or leaked. Check `update` and
  `delete` as well as reads; check bulk operations and exports most.
- **V04 Privileged connection.** A service key, admin role, superuser or table-owner connection skips row-level
  security. Every use of one in a request path must scope by hand, and say why it needs the privilege.
- **V05 Joins and child rows.** A child row (invoice) pointing at a parent (project) of another tenant. A scoped
  parent does not scope its children. Either filter both sides of every join on the tenant, or make the database
  refuse the mismatch with a composite foreign key `(tenant_id, parent_id) REFERENCES parent (tenant_id, id)`.
- **Ids.** Sequential ids leak counts and invite guessing. They are not a control, but random ids do not fix a
  missing filter either: say so if the change leans on them.

## 4. Writes cannot cross (V06)

- **V06 Tenant column writable.** A create or update that takes `tenant_id` from input, or mass-assigns all fields,
  lets a user create rows in, or move rows to, another tenant. The tenant column is set by the server, once, and never
  updated by user input. In row-level security, the write check (`WITH CHECK`) must pin it.

## 5. Everything outside the request (V07 to V11)

- **V07 Caches.** A cache key, CDN key, memoised function or HTTP cache that does not include the tenant serves one
  tenant's data to another. Also invalidation: a purge keyed only by object id misses or over-purges.
- **V08 Background jobs and queues.** A job runs without a session. The payload must carry the tenant or an id the job
  resolves to its tenant, and the job must scope every query by it. Never "the current user" or a global default.
  Watch batch jobs that loop over all tenants and reuse state between iterations.
- **V09 Webhooks and integrations.** An inbound event (payments, email, a CMS) must be mapped to a tenant through an id
  the provider controls and you stored, after verifying its signature. Metadata the customer could set is a claim, not
  proof. Outbound: per-tenant credentials, never one tenant's token used for another.
- **V10 Files and search.** Object storage paths and signed URLs, search indexes, vector stores, analytics and data
  warehouse exports: each needs the tenant in the key or the filter, and its own access rule. A search index shared by
  all tenants with a tenant filter added by the caller is V03 again.
- **V11 Logs, errors, emails and AI context.** Error reports and logs that include another tenant's data, emails
  rendered with the wrong tenant's branding or records, and prompts or retrieval context for an AI feature built from
  rows that were not scoped.

## 6. Privilege and elevation (V12, V13)

- **V12 Admin and support access.** Platform staff who act across tenants (support, impersonation) need a separate,
  audited path: an explicit permission check in one place, a reason, a time limit and an audit row naming both the
  staff member and the tenant. A role check copied into each handler drifts; flag new copies.
- **V13 In-tenant roles.** Inside one tenant, roles (owner, admin, member) are a second boundary. Check that an
  invite, role change or ownership transfer cannot target a user or tenant outside the caller's own.

## 7. Evidence (V14)

- **V14 No audit trail.** Writes to sensitive tenant data, and every cross-tenant staff action, should leave an audit
  row that records the tenant. Without it, an incident cannot be scoped.
- **Tests.** Each new tenant table or entry point needs the cross-tenant tests in [testing.md](testing.md). Check the
  tests exist and run as the real app role, rather than assuming they do.

## 8. Lifecycle

- A new tenant: is every default row created inside that tenant, never copied with another tenant's ids?
- Tenant deletion or export: does it reach every table, file store, cache and index above?
- Seed and fixture data: no hard-coded tenant ids that could exist in production.
