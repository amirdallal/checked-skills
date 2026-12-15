# Example review

Input: [add-order-status.sql](add-order-status.sql), with the context the user gave: Postgres 16, `orders` about
40 million rows, `customers` about 2 million, Rails runner (one transaction per file), rolling deploys.

The pre-scan (`python scripts/scan_migration.py examples/add-order-status.sql`) flagged lines 5, 6, 7, 9, 11, 12, 14
and 15. The review below confirms each against the context and adds what the scanner cannot see.

---

## Migration safety: Hold

As one transaction, this file holds an ACCESS EXCLUSIVE lock on `orders` (no reads, no writes) from line 5 until the
40-million-row update, a table rewrite, a foreign-key scan and an index build have all finished: likely many minutes
of total outage on the busiest table.

### Findings, worst first
| # | Severity | Line | Rule | What happens in production | Fix |
|---|---|---|---|---|---|
| 1 | Critical | 5-12 | Transaction + MS13 | Line 5's lock is held through line 6's update of every shipped order and everything after it. | Split into the migrations below; backfill outside the migration. |
| 2 | Critical | 9 | MS05 | `gen_random_uuid()` is volatile: Postgres rewrites all 40M rows and their indexes. | Add the column with no default, set the default after, backfill in batches. |
| 3 | Critical | 7 | MS04 | Scans 40M rows under ACCESS EXCLUSIVE to prove no NULL. | `CHECK (status IS NOT NULL) NOT VALID`, then `VALIDATE`, then `SET NOT NULL`. |
| 4 | Critical | 11 | MS06 | The inline `REFERENCES` checks all 40M rows under the `ADD COLUMN`'s ACCESS EXCLUSIVE lock, though every value is NULL. | Add the column bare, then the FK `NOT VALID`, then `VALIDATE`. |
| 5 | Critical | 12 | MS02 | Every insert and update on `orders` waits for the index build. | `CREATE INDEX CONCURRENTLY` in its own non-transactional migration, after the backfill. |
| 6 | Critical | 14 | MS09 | Instances still on the old code query `phone` and fail until the deploy finishes. | Keep `phone`; add `phone_number`, write both, backfill, switch reads, stop writing, drop later. |
| 7 | Critical | 15 | MS10 | Rails caches columns at boot: old instances fail on `customers` writes after the drop. The data is gone. | Add `legacy_score` to `ignored_columns`, deploy, then drop in a later release. |
| 8 | Caution | 5 | MS01 | Without `lock_timeout`, one long report on `orders` queues every query behind this `ALTER`. | `SET lock_timeout = '3s'` and retry on timeout. |
| 9 | Caution | 11 | MS15 | No index on `orders.warehouse_id`: deleting a warehouse scans 40M orders. | `CREATE INDEX CONCURRENTLY orders_warehouse_id_idx`. |
| 10 | Caution | 6 | Deploy order | The backfill marks orders shipped so far; orders shipped later stay `pending` unless the code sets `status` when it ships. | Deploy code that writes `status` before the backfill runs. |
| 11 | Note | 5 | - | `DEFAULT 'pending'` is a constant: instant on Postgres 11+. Fine as written. | None. |

### Safe version

Migration 1 (transactional, fast):

```sql
SET LOCAL lock_timeout = '3s';
ALTER TABLE orders ADD COLUMN status text DEFAULT 'pending';
ALTER TABLE orders ADD COLUMN public_id uuid;
ALTER TABLE orders ALTER COLUMN public_id SET DEFAULT gen_random_uuid();  -- new rows only
ALTER TABLE orders ADD COLUMN warehouse_id bigint;
ALTER TABLE orders ADD CONSTRAINT orders_warehouse_id_fkey
  FOREIGN KEY (warehouse_id) REFERENCES warehouses (id) NOT VALID;
ALTER TABLE orders ADD CONSTRAINT orders_status_not_null CHECK (status IS NOT NULL) NOT VALID;
ALTER TABLE customers ADD COLUMN phone_number text;  -- same type as phone: confirm
```

Deploy A: code sets `status` when an order ships, writes both `phone` and `phone_number`, and lists `legacy_score` in
`ignored_columns`.

Backfill job (not a migration), after deploy A, batches of 5,000 by `id`, pausing on replica lag, re-runnable:

```sql
UPDATE orders SET status = 'shipped'
 WHERE id BETWEEN :lo AND :hi AND shipped_at IS NOT NULL AND status = 'pending';
UPDATE orders SET public_id = gen_random_uuid() WHERE id BETWEEN :lo AND :hi AND public_id IS NULL;
UPDATE customers SET phone_number = phone
 WHERE id BETWEEN :lo AND :hi AND phone_number IS NULL AND phone IS NOT NULL;
```

Migration 2, after the backfill (runner transaction off, `disable_ddl_transaction!`; `statement_timeout` 0):

```sql
CREATE INDEX CONCURRENTLY orders_status_idx ON orders (status);
CREATE INDEX CONCURRENTLY orders_warehouse_id_idx ON orders (warehouse_id);
```

Migrations 3 and 4, one statement each, so a lock timeout in one does not throw away the other's scan:

```sql
ALTER TABLE orders VALIDATE CONSTRAINT orders_status_not_null;
```

```sql
ALTER TABLE orders VALIDATE CONSTRAINT orders_warehouse_id_fkey;
```

Migration 5 (both statements are fast once the CHECK is valid):

```sql
SET LOCAL lock_timeout = '3s';
ALTER TABLE orders ALTER COLUMN status SET NOT NULL;   -- no scan: the valid CHECK proves it
ALTER TABLE orders DROP CONSTRAINT orders_status_not_null;
```

Deploy B: code reads and writes `phone_number` only, and lists `phone` in `ignored_columns`.

Migration 6, a release after deploy B is fully rolled out:

```sql
SET LOCAL lock_timeout = '3s';
ALTER TABLE customers DROP COLUMN phone, DROP COLUMN legacy_score;
```

### Before applying
- [ ] No transaction older than a few minutes in `pg_stat_activity` on `orders`.
- [ ] Migrations 1, 5 and 6 retry on `lock_not_available`.
- [ ] Deploy A is fully rolled out before the backfill; deploy B before migration 6.
- [ ] Snapshot taken before migration 6 (it drops data).

### After applying
- [ ] `SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid;` returns no row.
- [ ] `SELECT conname, convalidated FROM pg_constraint WHERE conrelid = 'orders'::regclass;` shows the FK validated.
- [ ] `SELECT count(*) FROM orders WHERE public_id IS NULL;` is 0 before anything relies on it.

### Recovery
Migrations 1 to 5 can be undone with down migrations. Migration 6 cannot: recovering `legacy_score` and `phone`
means restoring the snapshot into a side table and copying the columns back.

### Depends on
- The warehouse FK assumes `warehouses.id` is unique and `bigint`; not checked against the schema.
- `phone_number text` assumes `phone` is `text`; not given.
