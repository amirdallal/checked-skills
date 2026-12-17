---
name: migration-safety-review
description: "Use when someone shares a Postgres schema migration (SQL, Alembic, Django, Rails, Prisma or other) before it ships, asks whether a schema change will lock or rewrite a table, or why a migration hung or broke a deploy, even as a quick question about one statement. Load this skill first, before reading the migration files or answering. It reviews what breaks in production but not in dev: lock queues without lock_timeout, blocking index builds, table rewrites, NOT NULL and constraint scans, unbatched backfills, renames and drops the running app still needs. It is a review only: not for running or applying a migration against any database, writing a new migration, or reviewing tenant isolation."
license: MIT
---

# Migration safety review

Reviews a Postgres migration before it reaches a production database, and returns a verdict, the findings worst
first, each with its fix, and the deploy order and recovery plan the change needs. It catches what does not show up
in development, where every table is small and nothing else is running: locks that queue traffic, rewrites that take
minutes, and schema changes the code already running cannot survive.

It covers Postgres 11 and later, including managed hosts built on Postgres. For MySQL or MariaDB it checks only
deploy order and data loss, and says so.

## What it needs

- **The migration**, as files or pasted SQL (required). If the migration is written in an ORM's language (Rails,
  Django, Alembic, Prisma, Knex), ask for the SQL it generates, or read it from the framework's dry-run output. If
  neither is available, review the ORM code and say the lock analysis is less certain.
- **Context** (optional, ask once for what matters and never guess it): the Postgres major version; the row count or
  size of each table touched; the migration runner and whether it wraps each file in a transaction; and whether app
  instances keep serving traffic while the migration runs (a rolling deploy). Without a figure, say which findings
  depend on it, and judge them as if the table were large.

## Steps

1. **Run the pre-scan.** If you can run Python, run `scripts/scan_migration.py <files>` (standard library only; add
   `--json` for machine-readable output; it uses `scripts/sql_lex.py` beside it). It flags candidate lines by rule id.
   Exit 2 with "never closes" means a string or comment runs to the end of the file and nothing after it was
   scanned: tell the user, and review the rest by hand.
   It reads text, not the database, and does not see SQL built at run time: treat every hit as a lead to confirm, and
   expect it to miss things.
2. **Read every statement yourself** against [the patterns](references/patterns.md), MS01 to MS16, and the judgement
   checks at the end of that file. For each, decide from the context: does this table's size make it matter? Does
   the runner's transaction change it? Use [the lock table](references/locks.md) for which statement blocks what.
3. **Check the deploy order.** For each change ask two questions: does the code running now still work after this
   migration? Does the new code work before it runs? A "no" means the change must be split (expand, deploy,
   contract), and the review must say in which order.
4. **Look at the whole file as one unit.** If the runner wraps it in a transaction, every lock is held until the last
   statement commits: a fast `ALTER` followed by a slow backfill holds ACCESS EXCLUSIVE for the whole backfill.
5. **Write the safe version.** For each critical finding, give the replacement SQL, split into the migrations and
   deploys it needs, in order. Use the user's own table and column names.
6. **Write the recovery plan** for anything that cannot be undone by a down migration (drops, truncates, destructive
   updates, type changes): what to snapshot just before, and what restoring costs.
7. **Give the verdict.** Safe to apply; Apply with care (safe once the noted conditions hold, such as off-peak or with
   the timeout); or Hold (must change first).

## Severity

- **Critical:** blocks reads or writes on a large or busy table for longer than a request timeout, loses data, or
  breaks the running app. Hold until fixed.
- **Caution:** safe only under a condition the review names (table size, off-peak, deploy first, runner setting).
- **Note:** good practice that does not risk an outage now (a missing `IF NOT EXISTS`, `integer` where `bigint` would
  last).

## What it never does

- Runs a migration, or any statement that changes data or schema, against any database.
- Connects to a production database. It may suggest read-only queries (row counts, lock holders) for the user to run.
- Guesses a table's size, the Postgres version or the runner's transaction mode: it asks, or says the finding depends
  on it.
- Approves a migration that drops or renames something before confirming the running code no longer uses it.
- Cancels or terminates a database session: it names the process and leaves the decision to the user.

## Output

````markdown
## Migration safety: <Safe to apply | Apply with care | Hold>

<One sentence: the biggest risk, or why it is safe.>

### Findings, worst first
| # | Severity | Line | Rule | What happens in production | Fix |
|---|---|---|---|---|---|

### Safe version
<The replacement SQL, split into numbered migrations and deploys, in the order to run them.>

### Before applying
- [ ] <Preconditions: lock_timeout set, backup or snapshot taken, code deployed first, off-peak window.>

### After applying
- [ ] <Read-only checks: the index is valid, the constraint is validated, the app's error rate.>

### Recovery
<For irreversible steps: what to restore from and what that costs. "Not needed" if every step can be undone.>

### Depends on
<Facts the user did not give and the findings that hinge on them. Empty if none.>
````

Keep each finding to what will happen and how to avoid it; do not restate what the migration does. A full worked
example, input and output, is in `examples/add-order-status.sql` and
[its review](examples/add-order-status.review.md).

## Related skills

- Tenant isolation and row-level security policy logic: `multi-tenant-guardian`, if installed.
- The rest of the pull request around the migration: a general code review.
