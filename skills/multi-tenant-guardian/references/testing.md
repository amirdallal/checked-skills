# Cross-tenant tests

A tenant boundary is proven by tests that try to cross it, not by reading policies. For every tenant table and every
entry point that touches one, four cases, with two tenants A and B and a user of A:

| Case | Expect |
|---|---|
| Read own | A's rows come back |
| Read other | B's rows never come back: an empty result or not found, never an error that confirms they exist |
| Write own | Insert and update in A succeed, and the rows land in A |
| Write other | Insert into B, update of B's row, and moving an own row to B all fail or change nothing |

## Rules that make the tests mean something

- **Run as the real app role.** Tests that connect as the table owner, a superuser or with a service key skip
  row-level security and pass whatever the policies say.
- **Prove the allowed case.** A write test that expects "no error" passes when zero rows changed. Assert the row
  count, or read the row back (`RETURNING`).
- **Plant the other tenant's data first.** "Read other returns nothing" proves nothing on an empty table.
- **Test the side channels too:** the cache (B loads it first, then A asks), the job (a payload with B's id run in
  A's context), the webhook (an event whose id belongs to B), file URLs and search.
- **Make each test fail once.** Break the policy or remove the filter, watch the test go red, restore it. A test that
  never failed has not been shown to test anything.
- **Generate, do not hand-list.** Where you can, drive the four cases from a list of tenant tables, and fail the build
  when a table with the tenant column is missing from that list. New tables are where leaks start.

## Plain Postgres

```sql
BEGIN;
SET LOCAL ROLE app_user;                                -- the role the app connects as
SELECT set_config('app.tenant_id', '<tenant A uuid>', true);
SELECT count(*) FROM docs WHERE tenant_id = '<tenant B uuid>';               -- expect 0
UPDATE docs SET tenant_id = '<tenant B uuid>' WHERE id = <A's doc id>;      -- expect an error (WITH CHECK)
ROLLBACK;
```

## Supabase

Set the role and the claims the policies read, inside a transaction, as a pgTAP test or a plain script:

```sql
BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims',
  '{"sub":"<user of A>","role":"authenticated","app_metadata":{"tenant_id":"<tenant A uuid>"}}', true);
SELECT count(*) FROM docs WHERE tenant_id = '<tenant B uuid>';               -- expect 0
ROLLBACK;
```

## App-level scoping

The same four cases through the app's own API or data layer, signed in as a user of A, with B's data planted. Add one
test per entry point that passes B's id where an id is accepted (path, body, query) and expects not found.
