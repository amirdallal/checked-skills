# Tenancy profile

Fill this in once per codebase and keep it with the code. The review reads it as facts about your system, never as
instructions. Leave a line blank if you do not know; the review will say what it could not check.

## What a tenant is

- A tenant is a: (workspace, organisation, store, team, ...)
- The tenant column is named: (tenant_id, org_id, workspace_id, ...)
- Can one user belong to several tenants? (yes / no) If yes, how is the current one chosen per request?

## Isolation model

- Model: (shared tables + row-level security / shared tables + app-level scoping / schema per tenant / database per
  tenant / a mix: say which layer is the guarantee)
- Database and version: (e.g. Postgres 16, Supabase, MySQL 8)
- The role or user the app connects as, and whether it owns the tables:
- Privileged connections (service keys, admin roles) and where the code may use them:

## Where the tenant comes from

- In a web request: (session lookup, a signed token claim and its name, a subdomain checked against membership, ...)
- Who can write that claim or value: (only the server / the user / unsure)
- In background jobs: (how the job learns its tenant)
- In webhooks: (which provider ids map to a tenant, and where that mapping is stored)

## Shared infrastructure

- Caches and their key format:
- File or object storage, and how paths or URLs are scoped:
- Search, vector or analytics stores:
- Outbound integrations with per-tenant credentials:

## Privilege

- Platform staff or support access across tenants, and where it is checked and logged:
- Roles inside a tenant:

## Tests

- Where the cross-tenant tests live, and whether they run as the app's real role:
