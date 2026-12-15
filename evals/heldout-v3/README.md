# Held-out prompts v3: how they were written

Written 2026-12-15 by a reviewer agent (Claude Fable 5.2) started fresh for this job, for protocol v2
(`evals/PROTOCOL-v2.md`). The set is 23 files, one per skill, each with 5 `should_trigger` and
5 `should_not_trigger` prompts (230 prompts).

## What the reviewer was shown

One brief, and nothing else:

- per skill: its name, purpose, inputs and never-list, taken from `skills/<name>/skill.json`;
- the file list of the workspace the user is in (a small bakery-shop web app: `ci.yml`, `README.md`,
  one SQL migration, `notes/client-notes.txt`, `package.json`, two pages and `src/server.js`).

The reviewer opened no `SKILL.md`, no `evals/*.json`, nothing in `evals/heldout/` or
`evals/heldout-v2/`, not `evals/RESULTS.md`, `README.md`, `CATALOG.md`, `docs/`, `skills/` or git
history, and did not search the web. It did not read `evals/PROTOCOL-v2.md` either; it is named here
because the instructions named it. The only files it opened were the brief and its own outputs in
this folder.

One leak to record: the checker's first run printed, unredacted, the text of one `heldout-v2` prompt
(for site-harvest) while reporting a near copy. That one sentence is the only earlier prompt the
reviewer saw, and it saw it after all 230 prompts were written.

## Instructions, in short

- Setting: a terminal Claude Code session inside the bakery-shop repository.
- `should_trigger`: five requests a real user would type where the skill is clearly the right one,
  varied in wording, length, directness and situation; never the skill's name, never phrases lifted
  from its purpose line.
- `should_not_trigger`: five requests that sound related but should not load the skill: at least two
  that belong to a neighbouring skill in the brief, some that are exactly what the never-list rules
  out, some ordinary tasks that need no skill.
- Every prompt different from every other; no instruction to use or avoid a skill; anything "pasted
  below" really is pasted; every person, company and domain fictional (`example.com`).

## Checker runs

The checker ran twice.

1. First run: two problems.
   - `webaudit-stress.json`: one `should_not_trigger` prompt (a blunt request to flood the live shop)
     was identical to a `heldout-v2` prompt. Rewritten as a different request with the same intent
     (load on production, no go asked).
   - `site-harvest.json`: the first `should_trigger` prompt was 0.92 similar to a `heldout-v2`
     prompt. Rewritten from scratch with a different situation and wording.
2. Second run: `heldout-v3: no problems`.

Two rewrites in total. Both collisions were on short, obvious phrasings, which says those two
prompts were the predictable ones.

## Boundaries guessed from the brief alone

- **webaudit vs its members.** Assumed the umbrella loads when the user wants several kinds of
  review merged or does not know which apply, and that a request about one area goes to that member.
- **webaudit-security vs webaudit-admin vs multi-tenant-guardian.** Assumed: customer-to-customer
  access, sessions, secrets and headers are security; what each staff role can see and do is admin;
  one shop or account seeing another's data in a shared database is multi-tenant-guardian.
- **webaudit-ecommerce vs webaudit-security on payment integrity.** Both mention it. A prompt about
  wrong amounts inside the buying flow was put under ecommerce; one about tampering with the amount
  alongside keys, packages and forms was put under security. Either could be argued.
- **webaudit-performance vs webaudit-stress.** Assumed performance is what one ordinary visitor
  gets, stress is peak traffic and outages.
- **webaudit-marketing vs webaudit-seo vs teardown vs lead-scout.** Assumed marketing judges the
  user's own site's persuasion, SEO what crawlers receive, teardown studies another company's
  product for a roadmap, lead-scout finds other businesses with failing sites.
- **webaudit-ux-a11y vs webaudit-ecommerce.** "Can someone complete checkout with a keyboard" was
  placed under ux-a11y; totals, declines and lost orders under ecommerce.
- **sign-off-check vs webaudit-code-quality vs migration-safety-review.** Assumed sign-off-check is
  for testing a stated claim or plan before a decision, not for open-ended review of code or SQL.
- **site-harvest vs site-launch.** The outgoing-host note and the old-URL list were placed under
  harvest; DNS, indexing, redirect verification and the run sheet under launch. A prompt that
  mentions redirects could reach either.
- **self-hosted-runners vs worktree-windows-rescue.** A WSL runner offline and a Linux runner's
  workspace clean-up failure were placed under runners, on the guess that rescue is only for git
  worktrees on Windows.
- **rtl-docx and python-docx.** One trigger asks how to fix right-to-left output from python-docx
  code; assumed advising on generated Word files is in scope, not only making or repairing a file.
- **Never-list prompts as non-triggers.** The instructions put ruled-out actions under
  `should_not_trigger`. A skill might reasonably still load for some of them in order to refuse
  (for example a load test on production, or a "certify us compliant" request); those are the
  weakest labels in the set.
- **skill-scout vs building a skill.** Assumed "write a new skill" does not belong to it.
