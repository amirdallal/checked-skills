# Capacity and failure checks

**[code]** source; **[profile]** plan limits and traffic from the profile; **[url]** the running site.

Provider limits change. Take each limit from the profile's `plan_limits` or the provider's current documentation, and
write the source and the date beside it. Never quote a limit from memory.

## The limits table

For each resource on a key journey:

| Resource | Limit | Source and date | Per request | Traffic at the limit |
|---|---|---|---|---|
| Function timeout | (plan) | (docs URL, date) | longest observed or estimated work | requests taking longer fail |
| Concurrent executions or workers | | | 1 per in-flight request | peak concurrency |
| Database connections | | | per request, per pool | concurrent requests that open one |
| Payment API rate | | | calls per checkout | checkouts per second |
| Email API rate | | | sends per order | orders per second, newsletter bursts |

Concurrency from traffic: concurrent requests ≈ requests per second × average response time in seconds. Show the
arithmetic.

## Compute

- [code] Work inside a request that can exceed the timeout: large exports, image processing, sending many emails,
  calling several APIs in sequence. Move to a queue or background job.
- [code] Cold-start-sensitive paths (checkout, webhooks) with heavy imports at start-up.
- [code] Module-level mutable state that leaks between requests in long-lived processes.

## Database

- [code] A new client or connection per request instead of a shared pool; serverless functions connecting directly
  instead of through a pooler.
- [code] Queries without an index on their filter or sort columns: check migrations for indexes on foreign keys and on
  columns used in `where` and `order by` on large tables.
- [code] Offset pagination on large tables; exports and reports loading every row into memory.
- [code] Long transactions or row locks on hot rows (stock counters, sequence tables).

Probes: `create index` in migrations; ORMs' eager loading (`include`, `select_related`, `includes`, `with`) on
list pages; every place a database client or pool is constructed, and whether that runs once per process or once per
request.

## Third parties

- [code] Retries with exponential backoff and jitter on rate-limit and 5xx responses; no tight retry loops.
- [code] Fan-out bursts (subscription renewals, campaign sends) spread out or queued.
- [code] Timeouts set on every outgoing call; defaults are often unbounded.

## Correctness under concurrency

- [code] Stock: decrement with a conditional update (`where stock >= qty`) or a lock, in the same transaction as the
  order; otherwise two buyers can take the last item.
- [code] Idempotency: webhook event ids and checkout submissions recorded with a unique constraint.
- [code] Double submit: buttons disabled and server rejects duplicates with an idempotency key.

## Caching

- [code, url] Peak pages (home, top products, launch page) served from cache or rendered ahead; personalised parts
  loaded separately.
- [url] Cache headers on HTML and assets; cache hit ratio from the CDN if the user can share it.

## Failure scenarios

Read the code for each; test only in a safe environment the user provides.

| # | Dependency fails | What good looks like |
|---|---|---|
| 1 | Database slow (2 s per query) | Timeouts, friendly error, no pile-up of connections |
| 2 | Database down | Static pages still served; clear message elsewhere |
| 3 | Payment provider down | Checkout says so before card entry; nothing half-created |
| 4 | Email provider down | Order completes; email queued or flagged for retry |
| 5 | Webhook endpoint down for an hour | Provider retries succeed later; no duplicates when they arrive |
| 6 | Search or recommendations down | Page renders without them |
| 7 | Traffic at 3× peak for 10 minutes | Degrades (slower, queued) rather than failing; no oversell |
| 8 | A large admin export during peak | Does not starve customer requests |

## Observability

- [code] A health endpoint that checks dependencies without exposing details.
- [code] Error alerts reach a person; a dashboard or log query shows saturation (errors, latency, connections) live.
