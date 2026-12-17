# App-level scoping, by stack

When the app, not the database, enforces isolation, every query path is the boundary. The pattern that holds up in
every stack has three parts:

1. **One place sets the current tenant** per request or job, from the verified session (never the request body),
   into request-scoped state: a context variable, request-local storage, or the job's own argument.
2. **One place adds the filter** to every query on a tenant model: a default scope, a manager, a client extension, a
   repository base class. Writes set the tenant from that state and never accept it from input.
3. **The escape hatches are listed and reviewed**: raw SQL, "unscoped" calls, admin tools, bulk jobs, exports.
   Each one scopes by hand, and a test proves it.

What to look for in each stack follows. The library names are examples of the shape, not recommendations.

## Django

- A custom manager or queryset that filters by the current tenant, set by middleware into a `contextvars.ContextVar`
  (thread-locals leak between requests under async servers).
- The default manager is the hole: if `objects` is unscoped, every `Model.objects.get(pk=...)` is V03. Make the
  scoped manager the default, and give the unscoped one a name that reads as a warning.
- `.raw()`, `connection.cursor()`, `extra()`, the admin site, management commands and Celery tasks bypass request
  middleware: each must set or pass the tenant.
- Related managers (`project.invoices.all()`) are scoped by the parent only (V05).

## Rails

- A `Current.tenant` set in a controller filter, and models that scope on it (a default scope or a concern).
- `unscoped`, `find_by_sql`, `connection.execute`, and `update_all` / `delete_all` on a hand-built relation skip or
  replace the scope. So do background jobs that never set `Current`.
- `default_scope` applies to `new` and `create` too: check it sets the tenant on writes, and that mass assignment
  cannot override it (strong parameters must not permit the tenant column).

## Node: Prisma, Drizzle, Knex, TypeORM

- A client extension or wrapper that injects `where: { tenantId }` into every operation on tenant models, built from
  request context (AsyncLocalStorage), not from a module-level variable.
- `$queryRaw` / `sql` templates and the base client used anywhere outside the wrapper are V03.
- `findUnique({ where: { id } })` cannot take an extra filter in some ORMs: use `findFirst` with both fields, or a
  compound unique key on `(tenantId, id)`.

## MySQL, SQL Server and others without Postgres-style policies

- MySQL has no row-level security: isolation is app-level (above), or views per tenant with grants, which rarely
  scale. SQL Server has security policies with predicate functions; the same review applies (who sets
  `SESSION_CONTEXT`, which roles skip it).

## Document and key-value stores (MongoDB, DynamoDB, Firestore)

- Put the tenant in the key: the partition key prefix in DynamoDB, a required field in every MongoDB filter, a
  per-tenant collection path in Firestore. A query that omits it is V03.
- DynamoDB can enforce it in IAM with a condition on the leading key, when each tenant's requests run with scoped
  credentials. Firestore security rules can check the tenant against the signed-in user's token claims.
- Aggregations, scans and exports run across partitions: review each.

## Schema or database per tenant

- The routing that picks the schema or connection is the boundary: it must come from the verified session, and a
  pooled connection must have its search path or database reset before reuse.
- Shared tables (users, billing, plans) still need the row-level review above.
- Migrations run per tenant: a failure halfway leaves tenants on different schema versions; code must cope.

## Tests

The same four cases as [testing.md](testing.md), run through the app's own data layer, plus one test per escape hatch.
A test that lists the tenant models and fails when a new one is not covered keeps the list honest.
