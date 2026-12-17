# Which statement takes which lock

From the Postgres documentation ("Explicit Locking" and each command's reference page). "Blocks reads" means plain
`SELECT`; "blocks writes" means `INSERT`, `UPDATE`, `DELETE`. Every lock below also waits for, and then queues ahead
of, conflicting locks: see MS01 in [patterns.md](patterns.md).

| Statement | Lock on the table | Blocks reads | Blocks writes | Duration |
|---|---|---|---|---|
| `CREATE INDEX` | SHARE | no | yes | the whole build |
| `CREATE INDEX CONCURRENTLY` | SHARE UPDATE EXCLUSIVE | no | no | waits for older transactions; slower build |
| `DROP INDEX` | ACCESS EXCLUSIVE | yes | yes | short, after the wait |
| `DROP INDEX CONCURRENTLY` | SHARE UPDATE EXCLUSIVE | no | no | waits for older transactions |
| `REINDEX` | SHARE (+ ACCESS EXCLUSIVE on the index) | most: planning any query locks every index | yes | the whole rebuild |
| `REINDEX CONCURRENTLY` (12+) | SHARE UPDATE EXCLUSIVE | no | no | slower rebuild |
| `ALTER TABLE ADD COLUMN` (no default, or non-volatile default, 11+) | ACCESS EXCLUSIVE | yes | yes | short |
| `ALTER TABLE ADD COLUMN` (volatile default, serial, identity, stored generated) | ACCESS EXCLUSIVE | yes | yes | full rewrite |
| `ALTER COLUMN TYPE` (most changes) | ACCESS EXCLUSIVE | yes | yes | full rewrite + index rebuild |
| `ALTER COLUMN SET NOT NULL` | ACCESS EXCLUSIVE | yes | yes | full scan (skipped in 12+ if a valid CHECK proves it) |
| `ALTER COLUMN SET/DROP DEFAULT` | ACCESS EXCLUSIVE | yes | yes | short |
| `ADD CONSTRAINT CHECK` | ACCESS EXCLUSIVE | yes | yes | full scan, unless `NOT VALID` |
| `ADD CONSTRAINT FOREIGN KEY` | SHARE ROW EXCLUSIVE, on both tables | no | yes | full scan, unless `NOT VALID` |
| `ADD COLUMN ... REFERENCES` (inline) | ACCESS EXCLUSIVE (+ SHARE ROW EXCLUSIVE on the parent) | yes | yes | full scan, even though the column is new |
| `VALIDATE CONSTRAINT` | SHARE UPDATE EXCLUSIVE | no | no | full scan |
| `ADD CONSTRAINT UNIQUE / PRIMARY KEY` | ACCESS EXCLUSIVE | yes | yes | index build |
| `ADD CONSTRAINT ... USING INDEX` | ACCESS EXCLUSIVE | yes | yes | short |
| `RENAME` (column, table) | ACCESS EXCLUSIVE | yes | yes | short |
| `DROP COLUMN` | ACCESS EXCLUSIVE | yes | yes | short (space is reclaimed later) |
| `DROP TABLE`, `TRUNCATE` | ACCESS EXCLUSIVE | yes | yes | short |
| `ENABLE ROW LEVEL SECURITY`, `CREATE/ALTER/DROP POLICY` | ACCESS EXCLUSIVE | yes | yes | short |
| `VACUUM FULL`, `CLUSTER`, `SET UNLOGGED / LOGGED / TABLESPACE` | ACCESS EXCLUSIVE | yes | yes | full rewrite or copy |
| `REFRESH MATERIALIZED VIEW` | ACCESS EXCLUSIVE on the view | yes (the view) | n/a | the whole refresh |
| `ATTACH PARTITION` | SHARE UPDATE EXCLUSIVE on the parent, ACCESS EXCLUSIVE on the partition | the partition | the partition | scan of the partition, unless a CHECK proves the bounds |
| `DETACH PARTITION` | ACCESS EXCLUSIVE on the parent | yes | yes | short |
| `CREATE TRIGGER` | SHARE ROW EXCLUSIVE | no | yes | short |
| `UPDATE` / `DELETE` | ROW EXCLUSIVE + row locks | no | rows it touches | the whole statement |

"Short" still means "after every conflicting query ahead of it finishes". Without `lock_timeout`, short can be minutes.

## Finding who holds a lock, during an incident

```sql
SELECT pid, now() - xact_start AS in_transaction, state, left(query, 80) AS query,
       pg_blocking_pids(pid) AS blocked_by
FROM pg_stat_activity
WHERE datname = current_database() AND state <> 'idle'
ORDER BY xact_start;
```

`pg_cancel_backend(pid)` cancels a query; `pg_terminate_backend(pid)` ends its session. Both are the user's call, not
the reviewer's: name the pid and let them decide.

## Other databases

This skill is for Postgres, including managed hosts built on it. MySQL and MariaDB lock differently (online DDL
algorithms `INSTANT`, `INPLACE` and `COPY`, metadata locks). The deploy-order checks (MS09, MS10, the judgement checks)
still apply there; the lock rules do not. Say so in the review when the migration is not Postgres.
