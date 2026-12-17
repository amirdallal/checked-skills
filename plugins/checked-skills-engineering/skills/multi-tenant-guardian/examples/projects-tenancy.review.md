# Example review

Input: [projects-tenancy.sql](projects-tenancy.sql) and [projects-api.ts](projects-api.ts), with the profile the user
gave: shared tables with a `tenant_id` column; row-level security in Postgres (Supabase); the tenant comes from the
`tenant_id` claim in `app_metadata`, set by the server at sign-up; `db` uses the service key and bypasses row-level
security; one tenant per user.

The pre-scan (`python scripts/rls_scan.py examples/projects-tenancy.sql`) flagged lines 12 (TG03, TG06, TG09),
15 (TG08), 19 (TG01) and 27 (TG10). The review below confirms each and adds what the scanner cannot see: the code.

---

## Tenant isolation: Hold

Any signed-in user can read every tenant's projects by editing their own profile, and can create projects in any
tenant, through the API's request body or straight through the database API.

### Findings, worst first
| # | Severity | Where | Vector | What an attacker does | Fix |
|---|---|---|---|---|---|
| 1 | Critical | sql:12 | Client-controlled claim (TG03) | Sets `tenant_id` in their own `user_metadata` (the client library allows it) and reads any tenant's projects. | Use `app_metadata`, as the write policy does. |
| 2 | Critical | api:17-20 | Tenant from the request (V01) + privileged client (V04) | Posts `{ "tenantId": "<victim>" }`. The service key skips row-level security, so the row lands in the victim's workspace and the job emails the victim's members the attacker's text. | Take the tenant from the session and insert as the user, so the policy checks it (below). |
| 3 | Critical | sql:15-17 | Write check open (TG08) | Inserts a project directly through the database API with `tenant_id` set to the victim's: `WITH CHECK (true)` admits any new row. (Moving an own row to B by UPDATE fails here only because the SELECT policy also re-checks the new row when the request returns it; do not rely on that.) | `WITH CHECK` equal to the `USING` expression, one policy per command. |
| 4 | Critical | api:9-12 | Cache key without tenant (V07) | Requests a project id that another tenant already loaded: the cache is read before any query, so it returns the row and row-level security never runs. | Key on tenant and id, tenant from the session (below). |
| 5 | Critical | sql:19 | No row-level security (TG01) | Reads, updates and deletes every tenant's invoices through the database API, if the platform's default grants reach the table (see Depends on). | `ENABLE ROW LEVEL SECURITY` and per-command policies, as below. |
| 6 | High | sql:27 | View skips row-level security (TG10) | Queries `project_totals`: the view runs as its owner, which skips row-level security, and returns every tenant's totals. | `WITH (security_invoker = true)` (Postgres 15+), or revoke it from client roles. |
| 7 | High | api:33-36 | Webhook trusts metadata (V09) | If any client-side flow can set `invoice_id` in the payment's metadata, paying one cent marks another tenant's invoice paid. | Look up the invoice by the provider's own object id stored at creation, and check its tenant matches the customer's. |
| 8 | Note | sql:12 | Missing TO (TG06), per-row call (TG09) | No direct leak once #1 is fixed; anonymous calls run the policy too, and it is slow on large tables. | `TO authenticated`; wrap the claim in `(select ...)`. |

Clean: the job (api:25-29) loads the project first and scopes the member query by the project's own tenant, so it
cannot cross tenants even with the service key.

### Fixed code

```ts
// GET /api/projects/:id: the cache key carries the tenant from the session; the cache is checked after auth.
export async function getProject(req: Request, id: string) {
  const { tenantId } = await requireUser(req);           // from the verified session, never the request
  const key = `project:${tenantId}:${id}`;
  const cached = await cache.get(key);
  if (cached) return Response.json(cached);
  const project = await userDb(req).from("projects").select("*").eq("id", id).single();
  await cache.set(key, project, { ttl: 300 });
  return Response.json(project);
}

// POST /api/projects  body: { name }: the tenant never comes from the body; the insert runs as the user.
export async function createProject(req: Request) {
  const { name } = await req.json();
  const user = await requireUser(req);
  const row = await userDb(req).from("projects")
    .insert({ tenant_id: user.tenantId, name, created_by: user.id }).select().single();
  await queue.send("project-created", { projectId: row.id });
  return Response.json(row, { status: 201 });
}
```

### Fixed SQL

```sql
ALTER TABLE projects ADD UNIQUE (tenant_id, id);
CREATE TABLE invoices (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  project_id bigint NOT NULL,
  amount_cents bigint NOT NULL,
  paid boolean NOT NULL DEFAULT false,
  FOREIGN KEY (tenant_id, project_id) REFERENCES projects (tenant_id, id)  -- an invoice cannot point across tenants
);

ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

CREATE POLICY projects_select ON projects FOR SELECT TO authenticated
  USING (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
CREATE POLICY projects_insert ON projects FOR INSERT TO authenticated
  WITH CHECK (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
CREATE POLICY projects_update ON projects FOR UPDATE TO authenticated
  USING (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid))
  WITH CHECK (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
-- invoices: a SELECT policy only, the same shape; invoices are written by the server, which scopes by hand.

CREATE INDEX ON projects (tenant_id);
CREATE INDEX ON invoices (tenant_id);

CREATE VIEW project_totals WITH (security_invoker = true) AS
  SELECT p.tenant_id, p.id AS project_id, sum(i.amount_cents) AS total_cents
  FROM projects p JOIN invoices i ON i.project_id = p.id AND i.tenant_id = p.tenant_id
  GROUP BY p.tenant_id, p.id;
```

### Tests to add (each must fail before the fix)
- Signed in as tenant A with `user_metadata.tenant_id` set to B: select projects returns only A's rows.
- As A, insert a project with `tenant_id` B through the database API: refused.
- `POST /api/projects` as A with `tenantId: B` in the body: the row is created in A.
- `GET /api/projects/:id` for B's project as A, after B loaded it: 404.
- As A, select, update and delete `invoices`, and select `project_totals`: no B rows touched.

### Depends on
- That `app_metadata.tenant_id` is only ever written by the server. Not visible in these files.
- Finding 5: whether the client roles hold grants on `invoices` (on Supabase, new tables in an exposed schema usually
  do by default).
- Finding 7: whether any client-side checkout flow can set payment metadata.
