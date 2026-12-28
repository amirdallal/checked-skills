-- Worked example, unsafe on purpose: do not run or copy it. projects-tenancy.review.md explains each mistake.
-- 20261205_projects.sql: projects and invoices for each workspace (the tenant).
-- Supabase project. The app reads the tenant from the signed-in user's JWT.
CREATE TABLE projects (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  name text NOT NULL,
  created_by uuid NOT NULL
);
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;

CREATE POLICY projects_read ON projects FOR SELECT
  USING (tenant_id = (auth.jwt() -> 'user_metadata' ->> 'tenant_id')::uuid);

CREATE POLICY projects_write ON projects FOR ALL TO authenticated
  USING (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid))
  WITH CHECK (true);

CREATE TABLE invoices (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  project_id bigint NOT NULL REFERENCES projects (id),
  amount_cents bigint NOT NULL,
  paid boolean NOT NULL DEFAULT false
);

CREATE VIEW project_totals AS
  SELECT p.tenant_id, p.id AS project_id, sum(i.amount_cents) AS total_cents
  FROM projects p JOIN invoices i ON i.project_id = p.id
  GROUP BY p.tenant_id, p.id;
