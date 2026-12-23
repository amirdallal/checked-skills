# Code quality checks

Search patterns are regular expressions for any code search that shows file and line. They are starting points: read
each hit before calling it a finding.

## 1. Tool results

| Ecosystem | Type check | Lint | Tests | Dead code |
|---|---|---|---|---|
| TypeScript | the project's own TypeScript compiler, checking only, with no files written | the project's `lint` script | the project's `test` script | Knip if configured |
| Python | mypy or Pyright if configured | Ruff, checking only | pytest | Vulture if installed |
| Ruby | Sorbet or Steep if configured | RuboCop | the Rails test task or RSpec | Debride if installed |
| PHP | PHPStan or Psalm if configured | PHP_CodeSniffer, or Pint in its test mode | PHPUnit or Pest | PHPStan's unused-code rules |

Run only the copy of a tool that is already installed, never one fetched for the audit without the user's yes, and only
in a mode that reports without changing a source file. Use the project's own scripts when they exist; they carry the right flags. A tool that is not
configured is not run; its absence can be a finding (no type checking on a payment codebase is P1).

## 2. Type safety

- TypeScript: `strict` off, or `noImplicitAny`, `strictNullChecks` disabled in the compiler configuration.
- Escape hatches on risk paths: search the risk folders for `: any|as any|@ts-ignore|@ts-expect-error`; Python
  `# type: ignore`; PHP `@phpstan-ignore`.
- External data (request bodies, webhook payloads, third-party API responses) cast to a type instead of parsed with a
  schema.
- Generated database types missing or older than the latest migration.

## 3. Error handling

- Empty or log-only catch blocks: search for `catch\s*(\(\w*\))?\s*\{` and keep the hits where the block closes on the
  same line or within the next two; Python `except: pass`, `except Exception: pass`; Ruby `rescue => e` followed by
  nothing.
- Results whose error is ignored: query clients that return `{ data, error }` used as `const { data } = await ...`;
  `fetch` results used without checking `ok`.
- Promises not awaited where the result matters (`no-floating-promises` style); background work in a request handler
  with no error path.
- Error messages from the database or a provider passed straight to the user.
- No error monitoring service, or one configured without source maps or release tags.
- Framework error boundaries: per-route error pages and a global one exist (Next.js `error.tsx` and
  `global-error.tsx`; Django and Rails 500 templates; Laravel exception handler).

## 4. Logging

- Search the source folders for `console\.(log|debug|info)|print\(|logger\.debug|puts |var_dump|dd\(` and read hits on
  risk paths.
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

- Largest files: count the lines of every file under version control and list the 20 longest. Over about 400 lines in
  one module with mixed concerns is worth a finding when it sits on a risk path.
- Circular imports: Madge's circular-import report (TypeScript, if installed); pydeps or import errors at start-up
  (Python).
- The same business rule (price, tax, stock, permission) implemented in two places.
- Unused exports, files and dependencies from the dead-code tool; dependencies in the manifest never imported.
- `TODO`, `FIXME`, `HACK` on risk paths: list with the age of each line from the version history when available.

## 8. Configuration

- Environment variables read directly all over the code instead of validated once at start-up.
- Unsafe production defaults: debug on, permissive CORS, test keys as fallback values.
