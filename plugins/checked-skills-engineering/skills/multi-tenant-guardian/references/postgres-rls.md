# Row-level security in Postgres (and Supabase)

Facts the review relies on, from the Postgres documentation (`CREATE POLICY`, "Row Security Policies") and the
Supabase guide to row-level security. Rule ids TG01 to TG12 are what `scripts/rls_scan.py` prints.

## How policies combine

- With row-level security enabled and no policy for a command, that command sees and changes no rows (default deny).
- **Permissive** policies (the default) are OR-ed: a row is allowed if any one allows it. One loose permissive policy
  opens the table, whatever the others say (TG04). **Restrictive** policies (`AS RESTRICTIVE`) are AND-ed on top.
- `USING` filters the rows a command can see or target (SELECT, and the rows UPDATE and DELETE can touch).
  `WITH CHECK` tests the new row an INSERT or UPDATE writes. For `FOR ALL` and `FOR UPDATE`, an omitted `WITH CHECK`
  reuses the `USING` expression, so a `USING`-only `FOR ALL` policy does pin writes too. The real holes are
  `WITH CHECK (true)`, a `WITH CHECK` looser than `USING`, and a separate permissive INSERT or UPDATE policy that
  checks less (TG08).
- An UPDATE or DELETE that reads the table (a `WHERE` on its columns, or `RETURNING`) also applies the SELECT
  policies; for UPDATE, to the new row as well as the old one. So an UPDATE that would move a row out of the user's
  view can fail on the SELECT policy even when its own `WITH CHECK` is open. Do not count on that: a plain INSERT
  under the same open check succeeds, and a request without `RETURNING` behaves differently.
- A policy with no `TO` clause applies to `PUBLIC`: every role, including anonymous ones (TG06).
- `TRUNCATE` is not subject to row-level security, and referential-integrity checks (foreign keys) read the parent
  table without it. A unique or foreign-key violation also tells the caller that a row they cannot see exists: with
  guessable keys, that leaks existence across tenants.

## Who skips it

- Superusers and roles with `BYPASSRLS` always skip row-level security.
- The **table owner** skips it unless the table has `FORCE ROW LEVEL SECURITY`. If the app connects as the role that
  owns the tables (common with simple setups and some ORMs), row-level security does nothing until you force it or
  connect as another role. Ask what role the app connects as.
- A **view** checks the underlying tables' policies as its owner, not as the caller, unless created
  `WITH (security_invoker = true)` (Postgres 15+). When the owner skips row-level security (a superuser, a
  `BYPASSRLS` role, or the tables' owner without `FORCE`; on Supabase views are usually owned by `postgres`), the view
  returns every tenant's rows. A materialized view stores the rows and applies no policy at all (TG10).
- With `--app-is-owner`, the scanner reports tables that enable but do not force row-level security (TG13).
- A **`SECURITY DEFINER` function** runs as its owner. It must `SET search_path` (to an empty or fixed path, with
  schema-qualified names inside), check the caller's tenant itself, and not live in a schema the API exposes (TG11).
- Supabase: the service-role key and secret keys skip row-level security. The anon and authenticated roles do not.

## Where the tenant comes from, in SQL

- A claim in a signed token: Supabase `auth.jwt()`. Use claims only the server can set (`app_metadata`), never
  `user_metadata`, which the user edits from the client (TG03). Claims can be stale until the token refreshes: a
  removed member keeps access until then, so for revocation that must be immediate, check a membership table.
- A setting the app sets per transaction: `SELECT set_config('app.tenant_id', $1, true)` and in the policy
  `current_setting('app.tenant_id', true)::uuid`. Set it with `true` (local to the transaction), or a pooled connection
  keeps the last tenant's value for the next request; and set it inside the same explicit transaction as the queries,
  because outside one the setting is gone before the next statement runs. A setting never set returns NULL, but one
  set earlier in the session and since reset returns an empty string, and `''::uuid` raises an error: read it as
  `nullif(current_setting('app.tenant_id', true), '')::uuid`. Make sure NULL matches no row, and never write
  `... IS NULL OR ...` or `coalesce(<setting>, tenant_id)` (TG07).
- A membership table: `tenant_id IN (SELECT tenant_id FROM memberships WHERE user_id = (select auth.uid()))`. Most
  flexible, one more lookup; index `memberships (user_id, tenant_id)`. If `memberships` has its own policy that
  refers back, the policies recurse (error 42P17): break the cycle with a `SECURITY DEFINER` helper.

## Performance (a slow policy becomes an outage, then a "temporary" bypass)

- Index every column a policy filters on, `tenant_id` first in composite indexes.
- Wrap per-query values so they are computed once, not per row: `(select auth.uid())`, `(select current_setting(...))`
  (TG09).
- Prefer simple comparisons over joins in `USING`; put the join in a `SECURITY DEFINER` helper that returns the
  user's tenant ids, if needed.

## A bad policy and a good one

```sql
-- Bad: user-editable claim, no TO clause, per-row evaluation, open write check
CREATE POLICY docs_all ON docs
  USING (tenant_id = (auth.jwt() -> 'user_metadata' ->> 'tenant_id')::uuid)
  WITH CHECK (true);

-- Good: server-set claim, named role, evaluated once, writes pinned, one policy per command
CREATE POLICY docs_select ON docs FOR SELECT TO authenticated
  USING (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
CREATE POLICY docs_insert ON docs FOR INSERT TO authenticated
  WITH CHECK (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
CREATE POLICY docs_update ON docs FOR UPDATE TO authenticated
  USING (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid))
  WITH CHECK (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
```

Plain Postgres, same shape: replace the claim with
`(select nullif(current_setting('app.tenant_id', true), '')::uuid)` and the role with the app's role.

## Grants

Row-level security filters rows; grants decide which roles reach the table at all. On platforms that expose tables
through an API (Supabase, PostgREST), new tables in the exposed schema may be granted to client roles by default.
A grant to `PUBLIC` or an anonymous role on a tenant table (TG12) is safe only with row-level security on and
policies that exclude that role.

## Supabase Storage and Realtime

- **Storage** files are rows in `storage.objects`, protected by policies on that table. Put the tenant in the path
  (`<tenant id>/...`) and check it in the policy, for example
  `(storage.foldername(name))[1] = (select auth.jwt() -> 'app_metadata' ->> 'tenant_id')`, plus the bucket id.
  A public bucket serves every file to anyone with the URL, whatever the policies say.
- **Realtime** change feeds (`postgres_changes`) respect the table's row-level security for the subscriber. Broadcast
  and presence channels do not touch your tables: make them private channels, which are authorised by policies on
  `realtime.messages`, and check the tenant in the channel name there.

## Scanner rules

| Rule | Meaning |
|---|---|
| TG01 | Table has the tenant column (directly, by `LIKE`, `AS SELECT` from one, or `PARTITION OF` one), and row-level security is not enabled, or was disabled later |
| TG02 | Row-level security enabled, no policy left in the files given |
| TG03 | A policy, or a function in the files, reads `user_metadata` |
| TG04 | Permissive policy whose `USING` admits every row: `true`, `1 = 1`, `x = x`, `col IS NOT NULL`, `... OR true` |
| TG05 | Policy on a tenant table never mentions the tenant column |
| TG06 | Policy without a `TO` clause |
| TG07 | Fallback when the identity is missing: `<claim> IS NULL OR ...`, `coalesce(<claim>, tenant_id)` |
| TG08 | Write policy whose check admits any row, or an INSERT policy without `WITH CHECK` |
| TG09 | Call of `auth.uid()`, `auth.jwt()` or `current_setting()` outside a `(select ...)` |
| TG10 | View over tenant data (directly or through another view) without `security_invoker = true`; any materialized view over it |
| TG11 | `SECURITY DEFINER` function without `SET search_path` |
| TG12 | Grant on a tenant table, or all tables in its schema, to `PUBLIC` or `anon` |
| TG13 | With `--app-is-owner`: row-level security enabled but not forced |

The scanner reads files in the order given, does not see SQL built at run time (`EXECUTE` of a string) or grants
made outside the files, and a clean run is not a proof: confirm against the live database with the tests in
[testing.md](testing.md).
