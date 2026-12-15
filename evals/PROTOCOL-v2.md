# Trigger eval protocol v2 (pre-registered)

This file was committed and pushed on its own, before any run under it. It is the protocol in force: the tools read
the highest `evals/PROTOCOL-v<n>.md` (`current_protocol` in `tools/skillpack/workspace.py`), so `tools/validate.py`
checks the workspace hash, the call limit and the held-out folders named here, and `tools/run_evals.py` takes its cost
cap from here. [PROTOCOL.md](PROTOCOL.md) is protocol v1. Its text and its results stay as they were, as history.
Nothing below changes after the first run under it; a later change is protocol v3, in a new file.

## Why a new protocol

Protocol v1's headline set, held-out v2, is spent: it was measured twice (judge v2, then judge v3) and its results
were read between the two, and descriptions were rewritten in between. The judge changed too: an outside review of
the eval tooling found shell commands judged wrongly, and judge v4 fixed that, which made every saved run stale. Under
v1 the pack has no current measurement. A fair number needs a fresh blind set, measured once, under the fixed judge.

## Setup (unchanged from v1 except the judge)

- **Workspace.** The same `evals/workspace/` as protocol v1 (Acme Bakery's shop, fictional), copied, made a git
  repository with one fixed commit, the pack installed in `.claude/skills/`. Workspace hash `532aabf75674e6a0`.
  Unchanged: no result motivated a change, and changing it would mix two variables.
- **Isolation.** `claude -p --output-format stream-json --setting-sources project --strict-mcp-config`, an empty MCP
  config, `--permission-prompts none`, as in v1.
- **Call limit: 8.** Unchanged, for the reason v1 gives.
- **Judge v4** (`JUDGE_VERSION = 4` in `tools/skillpack/triggers.py`): the v1 rules, with shell commands judged per
  program and quote-aware (OSS-3i). Rules hash `19f496a93d49` at registration. Errors and timeouts (180 s) are never
  verdicts; the runner fills them, and a prompt still missing runs is reported as incomplete, which is not a pass.
- **Model** `haiku` (Claude Haiku 5.5), Claude Code CLI 2.1.328 on the runner's machine, default effort.

## Prompt sets

- **Held-out v3 (`evals/heldout-v3/`), the headline.** Written for this protocol by a NEW Fable agent that has never
  seen any skill description, any `SKILL.md`, or any authored, v1 or v2 prompt. It is given only each skill's
  `purpose`, `inputs` and `never` from `skill.json`, plus the workspace's file list. It writes exactly five
  should-load and five should-not-load prompts per skill, saved as `evals/heldout-v3/<name>.json`, with a
  `README.md` in that folder saying what it saw. The set is committed and pushed before any run under this protocol
  and before the tuning round below. The maintainer does not read the v3 files until the measurement.
- **The validator enforces on v3:** a file for every skill; exactly five different prompts a side; no prompt that is
  also an authored, v1 or v2 prompt; and, new for v3, no should-load prompt that is a near copy (difflib ratio above
  0.75 after case and whitespace folding) of the same skill's earlier should-load prompts. For v2 a near copy was
  only a warning; for v3 it fails validation.
- **Spent sets, reported beside it:** authored (`evals/<skill>.json`), held-out v1 (`evals/heldout/`) and held-out
  v2 (`evals/heldout-v2/`). Descriptions were tuned against or looked at with all three.

## Tuning allowance (before the measurement, spent sets only)

One round, optional, after v3 is committed and before it is run:

- **Who it is for:** the seven skills below their bar in the last published result (judge v3, v2 set):
  `webaudit-code-quality`, `sign-off-check` and `webaudit-performance` (recall); `migration-safety-review`,
  `worktree-windows-rescue`, `webaudit-ux-a11y` and `rtl-docx` (false loads); and the OSS-3g review notes (loosely
  backed claims, "Do not load" clauses that did not stop false loads, dropped trigger phrases, description length).
- **What it may read and run:** the spent sets only (authored, v1, v2), run with `--set authored`, `--set heldout`
  and `--set heldout-v2`, never `--set heldout-v3` or `--set all`.
- **Bounds:** at most 3 iterations and at most $10 of model spend, failed runs included.
- **Keep rule:** a description change is kept only if it improves the spent sets without adding a false load on
  them. If nothing helps, the descriptions stay as they are and the report says so. Each changed skill gets a patch
  version bump and the catalog is rebuilt.
- Never edited in the round: a skill's `never` list in `skill.json`, any prompt, the judge, the workspace.

## Measurement

- **Held-out v3 is measured once,** first: 3 runs per prompt, a should-load prompt counts when at least 2 of 3 load
  the skill, a should-not-load prompt counts against it when any run loads it. Filling failed runs is part of the one
  measurement; running v3 again after its numbers are seen is not allowed.
- Then, in the same pass and only if the budget allows, authored, v1 and v2 are re-measured under judge v4 with the
  same descriptions, reported as spent.
- **Bars, unchanged:** each skill loads for at least 75% of its should-load prompts and for none of its
  should-not-load prompts; across the pack, at least 85% and at most 5%.
- **The verdict is the held-out v3 pack line:** PASS only when the pack bar holds and every skill meets its own bar.
  Otherwise FAIL, with a diagnosis per failing skill. `RESULTS.md` and the README are regenerated with v3 as the
  headline and v1 and v2 marked spent. Nothing (description, `SKILL.md`, prompt, judge rule) changes after the run in
  the same change.
- No Sonnet row under this protocol.

## Cost cap

- Estimate before any run, from the last saved runs (2,142 runs under judge v3 on this workspace: $4.35 at Haiku 5.5
  list prices, about $0.002 a run): v3 is 690 runs, about $1.40; the three spent sets are 2,142 runs, about $4.40; a
  tuning round at one run per spent prompt is 714 runs, about $1.45 an iteration.
- **Stop if the estimated total spend passes $25.** That is the whole of this protocol: tuning and measurement
  together. The runner counts one measurement's spend (one set of descriptions); the tuning round passes its own
  `--cost-cap` so its iterations stay within $10 in all, and the measurement passes `--cost-cap` set to $25 less what
  tuning spent. Spend is recomputed from saved token counts during every run, failed runs included.

## Order and merge

The commits land in this order on one branch: this protocol, then the v3 prompts, then the tuning, then the saved runs
and results. The pull request is merged with a merge commit, not a squash, so the order stays on main. A review agent
checks before the pull request that no v3 prompt or result shaped any description, that the commits are in this
order, and that every skill's `never` list is unchanged.
