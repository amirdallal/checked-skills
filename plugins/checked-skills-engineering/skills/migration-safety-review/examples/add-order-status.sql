-- 20261201_add_order_status.sql
-- Adds a status to orders, links orders to warehouses, and tidies the customers table.
-- orders: about 40 million rows. customers: about 2 million rows. Postgres 16.

ALTER TABLE orders ADD COLUMN status text DEFAULT 'pending';
UPDATE orders SET status = 'shipped' WHERE shipped_at IS NOT NULL;
ALTER TABLE orders ALTER COLUMN status SET NOT NULL;

ALTER TABLE orders ADD COLUMN public_id uuid DEFAULT gen_random_uuid();

ALTER TABLE orders ADD COLUMN warehouse_id bigint REFERENCES warehouses (id);
CREATE INDEX orders_status_idx ON orders (status);

ALTER TABLE customers RENAME COLUMN phone TO phone_number;
ALTER TABLE customers DROP COLUMN legacy_score;
