# Code quality checks

Probes use `rg` (ripgrep); `grep -rn` works too. They are starting points: read each hit before calling it a finding.

## 1. Tool results

| Ecosystem | Type check | Lint | Tests | Dead code |
|---|---|---|---|---|
| TypeScript | `npx --no-install tsc --noEmit` | the project's `lint` script | the project's `test` script | `npx --no-install knip` if configured |
| Python | `mypy` or `pyright` if configured | `ruff check` | `pytest -q` | `vulture` if installed |
| Ruby | Sorbet or Steep if configured | `rubocop` | `bin/rails test` or `rspec` | `debride` if installed |
| PHP | `phpstan` or `psalm` if configured | `phpcs` or `pint --test` | `phpunit` or `pest` | `phpstan` unused rules |

Use the project's own scripts when they exist; they carry the right flags. A tool that is not configured is not run;
its absence can be a finding (no type checking on a payment codebase is P1).

## 2. Type safety

- TypeScript: `strict` off, or `noImplicitAny`, `strictNullChecks` disabled in `tsconfig.json`.
- Escape hatches on risk paths: `rg -n ": any|as any|@ts-ignore|@ts-expect-error" <risk dirs>`; Python
  `# type: ignore`; PHP `@phpstan-ignore`.
- External data (request bodies, webhook payloads, third-party API responses) cast to a type instead of parsed with a
  schema.
- Generated database types missing or older than the latest migration.

## 3. Error handling

- Empty or log-only catch blocks: `rg -n -A2 "catch\s*(\(\w*\))?\s*\{" | rg -B1 "^\S*-\s*\}"`; Python `except: pass`,
  `except Exception: pass`; Ruby `rescue => e` followed by nothing.
- Results whose error is ignored: query clients that return `{ data, error }` used as `const { data } = await ...`;
  `fetch` results used without checking `ok`.
- Promises not awaited where the result matters (`no-floating-promises` style); background work in a request handler
  with no error path.
- Error messages from the database or a provider passed straight to the user.
- No error monitoring service, or one configured without source maps or release tags.
- Framework error boundaries: per-route error pages and a global one exist (Next.js `error.tsx` and
  `global-error.tsx`; Django and Rails 500 templates; Laravel exception handler).

## 4. Logging

- `rg -n "console\.(log|debug|info)|print\(|logger\.debug|puts |var_dump|dd\(" src app lib` and read hits on risk paths.
- Logging of whole request bodies, user objects, tokens, emails or addresses. Report the line, never a value.

## 5. Data access

- Queries inside loops (N+1): a query call inside `map`, `forEach`, `for` over rows.
- Multi-step writes (order plus line items plus stock) without a transaction.
- `.single()`-style calls where zero rows is valid, turning "not found" into a crash.
- Hand-built SQL strings (also a security finding; flag `Related`).

## 6. Tests

- Which risk paths have tests: payment amount calculation, webhook handling, permission checks, sign-in, refunds.
- Tests that cannot fail: assertions on mocks only, snapshot-only tests of logic, tests skipped with `.skip`, `xit`,
  `@pytest.mark.skip` and no reason.
- Tests that need the network or a shared database without isolation.

## 7. Structure

- Largest files: `git ls-files | xargs wc -l | sort -rn | head -20`. Over about 400 lines in one module with mixed
  concerns is worth a finding when it sits on a risk path.
- Circular imports: `npx --no-install madge --circular` (TypeScript, if installed); `pydeps` or import errors at start-up (Python).
- The same business rule (price, tax, stock, permission) implemented in two places.
- Unused exports, files and dependencies from the dead-code tool; dependencies in the manifest never imported.
- `TODO`, `FIXME`, `HACK` on risk paths: list with age from `git blame` when available.

## 8. Configuration

- Environment variables read directly all over the code instead of validated once at start-up.
- Unsafe production defaults: debug on, permissive CORS, test keys as fallback values.
