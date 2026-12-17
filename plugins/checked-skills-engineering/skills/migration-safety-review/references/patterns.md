# The patterns

Each pattern has the rule id that `scripts/scan_migration.py` prints, how to spot it, why it breaks in production, and
the fix. Lock names are the ones in the Postgres documentation, chapter "Explicit Locking"; the lock table in
[locks.md](locks.md) says what each one blocks. Version notes give the first major version where a behaviour holds.

"Large" means big enough that a full scan or rewrite takes longer than your users will wait: for most apps, anything
past about a million rows or a gigabyte. Ask for the row count and size when they matter; never guess them.

## MS01: No lock_timeout (the lock queue)

**Spot:** a file that alters or indexes an existing table and never runs `SET lock_timeout`.
**Why it breaks:** a statement that needs ACCESS EXCLUSIVE waits for every query already running on the table. While
it waits, every new query on the table, plain reads included, queues behind it. One slow report ahead of a
millisecond `ALTER TABLE` becomes an outage. This is the most common way a "fast" migration takes a site down.
**Fix:** set a short lock timeout for the migration and retry on failure:

```sql
SET lock_timeout = '3s';         -- or SET LOCAL inside the migration's transaction
SET statement_timeout = '15min'; -- bound the work itself too, except in CONCURRENTLY files (below)
```

Retry the migration a few times with a pause when it fails with `lock_not_available` (SQLSTATE 55P03). Run it when
long queries are rare, and check `pg_stat_activity` for long transactions just before.

Two traps. A `statement_timeout` that kills `CREATE INDEX CONCURRENTLY` leaves an INVALID index behind (MS02): in
those files set it to `0` or to well above the build time. Behind a transaction-mode pooler (PgBouncer and similar),
a session `SET` may land on another connection: use `SET LOCAL` inside the migration's transaction, or set the
timeouts on the migration role (`ALTER ROLE migrator SET lock_timeout = '3s'`).

## MS02: CREATE INDEX without CONCURRENTLY

**Spot:** `CREATE INDEX` or `CREATE UNIQUE INDEX` on a table that already exists.
**Why it breaks:** a plain index build takes a SHARE lock: reads continue but every INSERT, UPDATE and DELETE waits
until the build ends, minutes on a large table.
**Fix:** `CREATE INDEX CONCURRENTLY`. It takes longer and cannot run in a transaction block (MS03). If it fails it
leaves an INVALID index that still slows writes: find it with
`SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid;`, then `DROP INDEX CONCURRENTLY` and retry.
`CREATE INDEX CONCURRENTLY IF NOT EXISTS` skips a leftover invalid index silently, so check validity after it runs.
An index on a table created in the same migration needs no CONCURRENTLY.

## MS03: CONCURRENTLY inside a transaction

**Spot:** `CONCURRENTLY` in a file that runs as one transaction, explicitly or because the runner wraps each file.
**Why it breaks:** Postgres refuses it with "cannot run inside a transaction block", so the deploy fails halfway.
**Fix:** put it in its own migration and turn the runner's transaction off for that file. Examples: Rails
`disable_ddl_transaction!`, Django `atomic = False` on the Migration class, Alembic
`with op.get_context().autocommit_block():`, Knex `exports.config = { transaction: false }`. For other runners, read
their docs before deciding; ask the user which runner they use.

## MS04: SET NOT NULL on an existing column

**Spot:** `ALTER COLUMN ... SET NOT NULL`.
**Why it breaks:** it holds ACCESS EXCLUSIVE while it scans every row to prove there is no NULL. It does not rewrite
the table, but the scan alone blocks all traffic on a large one.
**Fix (Postgres 12+):** prove it with a constraint first, then the scan is skipped:

```sql
ALTER TABLE orders ADD CONSTRAINT orders_status_not_null CHECK (status IS NOT NULL) NOT VALID;  -- instant
ALTER TABLE orders VALIDATE CONSTRAINT orders_status_not_null;  -- scans, but under SHARE UPDATE EXCLUSIVE
ALTER TABLE orders ALTER COLUMN status SET NOT NULL;             -- no scan: the valid CHECK proves it
ALTER TABLE orders DROP CONSTRAINT orders_status_not_null;
```

Run `VALIDATE` in its own migration: if the later `SET NOT NULL` times out on its lock, the scan is not thrown away.
Before 12 there is no shortcut: keep the CHECK constraint instead of `NOT NULL`, or accept the scan off-peak.
Postgres 18 can also add a `NOT NULL` constraint as `NOT VALID` and validate it later; check your version's
`ALTER TABLE` page before relying on it.

## MS05: A column that rewrites the table

**Spot:** `ADD COLUMN` with a volatile default (`gen_random_uuid()`, `random()`, `clock_timestamp()`, `nextval()`),
a `serial` type, an identity column, or `GENERATED ALWAYS AS (...) STORED`.
**Why it breaks:** Postgres has to write a different value into every row, so it rewrites the table and its indexes
under ACCESS EXCLUSIVE. Since Postgres 11 a non-volatile default is instant: a constant, or a stable function such as
`now()`, which is evaluated once.
**Fix:** add the column with no default (or a constant one), set the default for new rows with
`ALTER COLUMN ... SET DEFAULT`, backfill old rows in batches (MS13), then add constraints.

## MS06: CHECK or FOREIGN KEY validated in place

**Spot:** `ADD CONSTRAINT ... CHECK` or `... FOREIGN KEY` without `NOT VALID`, and `ADD COLUMN ... REFERENCES`.
**Why it breaks:** Postgres checks every existing row while holding the lock. A foreign key takes SHARE ROW EXCLUSIVE
on both tables, so writes to the parent stop too. Written inline in `ADD COLUMN`, the check runs under that
statement's ACCESS EXCLUSIVE lock, and it still reads the whole table even though the new column is all NULL.
**Fix:** add the column bare, then `ADD CONSTRAINT ... NOT VALID` (instant; new rows are checked from now on), then
`VALIDATE CONSTRAINT` in a later step: it scans under a lock that lets reads and writes continue.

## MS07: UNIQUE or PRIMARY KEY added directly

**Spot:** `ADD CONSTRAINT ... UNIQUE` or `... PRIMARY KEY` without `USING INDEX`.
**Why it breaks:** it builds the index under ACCESS EXCLUSIVE: no reads or writes until it finishes.
**Fix:** `CREATE UNIQUE INDEX CONCURRENTLY orders_public_id_key ON orders (public_id);` then
`ALTER TABLE orders ADD CONSTRAINT orders_public_id_key UNIQUE USING INDEX orders_public_id_key;` (instant).
For a primary key, every column must already be `NOT NULL` (MS04), or this step scans.

## MS08: Column type change

**Spot:** `ALTER COLUMN ... TYPE`.
**Why it breaks:** most type changes rewrite the table and rebuild every index on it, under ACCESS EXCLUSIVE.
Changes that need no rewrite: `varchar(n)` to a larger `n` or to `text`, removing a length limit, and raising a
`numeric` precision with the same scale. Anything else, assume a rewrite. A type change also breaks app code that
binds the old type.
**Fix:** expand and contract: add a new column of the new type, write to both from the app, backfill in batches, switch
reads, then drop the old column in a later release.

## MS09: Rename

**Spot:** `RENAME COLUMN`, `RENAME TO` (table, index, view, type).
**Why it breaks:** the statement is instant, but every app instance still running the old code fails on the old name.
During a rolling deploy, old and new code run at the same time.
**Fix:** expand and contract. Add the new name (a new column kept in sync, or for a table a view with the old name),
deploy code that uses the new name, then remove the old one. Or skip the rename: a name is cheaper to live with than
an outage.

## MS10: Drop

**Spot:** `DROP COLUMN`, `DROP TABLE`, `TRUNCATE`, `DROP INDEX` without CONCURRENTLY.
**Why it breaks:** code still reading the column or table fails, and the data is gone. Some ORMs cache the column list
at boot and fail even on columns they never use. `DROP INDEX` takes ACCESS EXCLUSIVE; a dropped index can also make
a hot query slow enough to look like an outage.
**Fix:** first deploy code that no longer reads or writes it (in Rails, `ignored_columns`), then drop it in a later
release. Use `DROP INDEX CONCURRENTLY`. Write the recovery plan before you apply it: the backup or snapshot taken
just before, and how long a restore takes. "Restore from backup" is not a rollback if it loses an hour of orders.

## MS11: Enum value added

**Spot:** `ALTER TYPE ... ADD VALUE`.
**Why it breaks:** before Postgres 12 it cannot run inside a transaction block. From 12 it can, but the new value
cannot be used until that transaction commits, so a migration that adds the value and then inserts rows using it
fails. Removing or renaming an enum value is far harder than adding one.
**Fix:** add the value in its own migration, before the one that uses it. Old app code that does not know the value
may crash when it reads one: deploy code that tolerates it first.

## MS12: Row-level security change

**Spot:** `ENABLE`, `DISABLE` or `FORCE ROW LEVEL SECURITY`; `CREATE`, `ALTER` or `DROP POLICY`.
**Why it breaks:** each takes ACCESS EXCLUSIVE on the table (MS01 applies). Worse, it changes which rows every query
sees. Enabling RLS with no policy denies every row to every role except the table owner, superusers and roles with
`BYPASSRLS`: the app sees empty tables. On the policy side, a `WITH CHECK` that is looser than its `USING` (or
`WITH CHECK (true)`) lets a user write rows they cannot read, or into another tenant's space. An omitted `WITH CHECK`
on a `FOR ALL` or `FOR UPDATE` policy reuses `USING`, so it is not by itself a hole.
**Fix:** create the policies and enable RLS in the same migration, test as the app's real role (not as the owner or a
superuser, who skip RLS), and index the columns the policy filters on. For the policy logic itself, run a
multi-tenant review alongside this one (such as the `multi-tenant-guardian` skill, if installed).

## MS13: Backfill in the migration

**Spot:** `UPDATE` or `DELETE` in a schema migration, above all without a key range.
**Why it breaks:** one statement over millions of rows holds row locks for its whole run, writes a burst of WAL that
replicas lag behind, and bloats the table. Inside the migration's transaction, every lock taken earlier in the file
(often ACCESS EXCLUSIVE) is held until the backfill finishes.
**Fix:** schema change in the migration; backfill as a separate job in batches of a few thousand rows by primary key,
committing between batches and pausing if replicas lag. Keep it re-runnable (`WHERE status IS NULL`). Then add the
constraint (MS04, MS06).

## MS14: Table or index rewrite commands

**Spot:** `VACUUM FULL`, `CLUSTER`, `REINDEX` without CONCURRENTLY, `REFRESH MATERIALIZED VIEW` without
CONCURRENTLY, `ALTER TABLE ... SET UNLOGGED / LOGGED / TABLESPACE`.
**Why it breaks:** `VACUUM FULL`, `CLUSTER` and the `SET` forms rewrite or copy the table under ACCESS EXCLUSIVE. A
plain `REINDEX` blocks writes, and since the planner locks every index of a table while planning, it stalls most reads
too. A plain refresh blocks every read of the materialized view until it finishes.
**Fix:** `REINDEX ... CONCURRENTLY` (Postgres 12+). `REFRESH MATERIALIZED VIEW CONCURRENTLY` (needs a unique index on
the view). For bloat, an online tool such as `pg_repack` instead of `VACUUM FULL`, if the host allows extensions.

## MS15: Foreign key without an index on the child column

**Spot:** `REFERENCES parent (id)` where the child column has no index.
**Why it breaks:** Postgres indexes the parent's key but not the child's column. Every DELETE or key UPDATE on the
parent then scans the child table to check references: fine at a thousand rows, a cliff at a hundred million.
Joins from parent to child are slow too.
**Fix:** `CREATE INDEX CONCURRENTLY child_parent_id_idx ON child (parent_id);` in its own migration. The scanner
only sees the file in front of it: confirm against the schema whether the index already exists.

## MS16: Partitioned tables

**Spot:** `ATTACH PARTITION`, `DETACH PARTITION`, and any index on a partitioned parent.
**Why it breaks:** attaching scans the new partition to prove its rows fit the bounds, under a lock on the partition
(and SHARE UPDATE EXCLUSIVE on the parent). Detaching without CONCURRENTLY takes ACCESS EXCLUSIVE on the parent.
`CREATE INDEX CONCURRENTLY` is refused on a partitioned parent, so a plain `CREATE INDEX` there locks every partition.
**Fix:** before attaching, add a `CHECK` constraint matching the bounds (NOT VALID, then VALIDATE), and the attach
skips the scan. Use `DETACH PARTITION ... CONCURRENTLY` (Postgres 14+, outside a transaction). For an index:
`CREATE INDEX ... ON ONLY parent` (instant, starts invalid), then `CREATE INDEX CONCURRENTLY` on each partition and
`ALTER INDEX parent_idx ATTACH PARTITION partition_idx` for each; the parent index becomes valid when all are attached.

## Judgement checks the scanner cannot make

- **Deploy order.** For every change, ask: does the code running now still work after this migration, and does the
  new code work before it? If either answer is no, split the change (expand, deploy, contract).
- **One transaction, many locks.** Several statements in one transaction hold every lock until commit. Order them so
  the heaviest lock is taken last, or split the file.
- **Re-runs.** A migration that half-applied must be safe to run again: `IF NOT EXISTS`, `ON CONFLICT DO NOTHING`,
  guarded backfills. But `IF NOT EXISTS` also hides drift (an index with the right name and the wrong columns). Say so
  when it matters.
- **Seed and secret data.** Inserts of real emails, keys or tokens into a migration end up in every environment and
  in version control.
- **Privileges.** New tables, views and functions get default grants. Check who can read them, and that a
  `SECURITY DEFINER` function sets `search_path`.
- **Sequences and integer keys.** A new `integer` primary key on a table that grows fast will run out; prefer
  `bigint`. Changing it later is MS08 on the biggest table you have.
