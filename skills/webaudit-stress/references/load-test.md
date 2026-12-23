# Load-test protocol

A load test can take a site down, run up bills and send real messages. Every step here is required.

## Before any run

1. **Target.** A non-production URL the user names. Production is never a target, and neither is any host the user
   did not name.
2. **Isolation.** The user confirms the target does not share with production: database, cache, queues, payment
   account (test mode only), email sending (sandbox or disabled), third-party API keys. If anything is shared, list it
   and stop unless the user removes the sharing.
3. **Terms.** The user confirms their hosting and CDN allow load tests, or checks with the provider. Some providers
   require notice or forbid them.
4. **Tool.** Use a load tool already present (k6, Artillery, Locust, autocannon, hey, wrk). Ask before adding or downloading one.
5. **Plan for each run**, shown to the user before it starts:
   - journeys and requests (read-only first; any write journey uses test-mode payments and creates listed test data);
   - arrival rate cap (start at the expected normal rate, step up, never above the agreed maximum);
   - duration cap (minutes, not hours);
   - abort rule: stop at once when the error rate passes 5% for 30 seconds, p95 latency passes 10 seconds, or the user
     says stop;
   - who is watching the target's dashboards during the run.
6. **Go.** The user says go for this run. A go covers one run with the plan shown, not later runs.

## During the run

- Watch errors and latency. Apply the abort rule without asking.
- Never raise the rate above the cap within a run.

## After the run

- Record: tool and version, script, start and end time, rates, p50, p95, p99, error rate by type, and the first
  resource that saturated (from the target's metrics if the user shares them).
- List test data created and how to remove it.
- Compare results with the static capacity review; a large gap is a finding in itself.

## Script shape

A minimal staged plan, in any tool:

```
stage 1: normal rate for 2 minutes   (e.g. 2 requests/second)
stage 2: expected peak for 3 minutes (e.g. 10 requests/second)
stage 3: 1.5x peak for 2 minutes, only if stages 1-2 stayed under the abort rule
journeys: home -> listing -> detail (read-only); optional: add to cart -> checkout page (no payment)
```

Write the script to the user's `output_path` folder so it can be rerun; never commit it to their repository.
