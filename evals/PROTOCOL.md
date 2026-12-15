# Trigger eval protocol (pre-registered)

This file was committed on its own, before any run on the setup it describes. It fixes how the trigger evals are run
and judged, and what counts as a pass, so the result cannot shape the method. Nothing below changes after the first
measurement. A later change is a new protocol: it gets a new file, a new held-out set and a new measurement, and the
old results stay reported as they were.

`python tools/validate.py` checks two lines of this file against the code: the workspace hash and the call limit. If
either the fixture or the limit changes without this file changing too, the pack fails validation; if this file
changes, git history shows it.

## Why a new protocol

Until now each run started in an empty folder that held only the pack, and the judge gave up after 4 tool calls. Many
should-trigger prompts say "my repo", "our site" or "this migration", and in an empty folder the model spent its calls
looking for that project and ran out. Real users run the pack inside a project, with no call limit. The measurement
should match that, without making it easier in any way that real use would not.

## Setup

- **Workspace.** Each run starts in a copy of `evals/workspace/`: a small fictional web-app repository (Acme
  Bakery's shop; every name is fictional and every address is at example.com). It holds a `README.md`, a
  `package.json`, `src/server.js` and two pages in `src/pages/`, one SQL file in `migrations/`,
  `.github/workflows/ci.yml` and `notes/client-notes.txt`. The copy is made a git repository on branch `main` with one
  commit (fixed author and date, so it is the same everywhere), and the pack is installed in `.claude/skills/`,
  which git ignores. There is no `CLAUDE.md` and no settings file. The copy lives at one fixed path per checkout so the
  prompt cache holds. The MCP config the runner passes lives outside it.
- Workspace hash `532aabf75674e6a0` (`tools/skillpack/workspace.py`: every file's path and text, line endings
  normalised).
- **Isolation, unchanged.** `claude -p --output-format stream-json --setting-sources project --strict-mcp-config` with
  an empty MCP config and `--permission-prompts none`: the model sees this pack and Claude Code's built-in skills, and
  none of the runner's own skills, settings or connectors.
- **Call limit: 8.** Reason, set before any run: a careful engineer new to a repository lists the root, reads the
  README and the manifest, opens the one to three files the request names and runs a search, six to eight looks,
  before choosing how to work. Eight is that, and twice the old limit. A real session has no limit at all; the limit
  exists only to bound cost and to end runs that never decide. It was not chosen by looking at any result on this
  workspace.
- **Judging rules, unchanged except the limit.** The run stops at the model's first tool call that does something.
  The skill fired if that call is the `Skill` tool naming it. Calls that only plan or look (`Glob`, `Grep`, `Read`,
  `LS`, `ToolSearch`, `TodoWrite`, the task tools, and a shell command made only of listing and reading commands) are
  let through, up to the limit. Any write or other action ends the run as "acted". `JUDGE_VERSION` goes to 3, so every
  earlier run is stale.
- **Undecided runs are misses.** A run still only looking after 8 calls counts as not loaded, exactly as before.
  `RESULTS.md` reports it apart from runs that answered directly, used another tool or loaded another skill.
- **Errors are not verdicts.** A run that errors or times out (180 s) is never counted; the runner is started again to
  fill it, at most three times. A prompt still missing runs after that is reported as incomplete, and the pack is
  then not a pass.

## Prompt sets

- **Held-out v2 (`evals/heldout-v2/`), the headline.** Written for this protocol by a new reviewer agent (Fable) that
  saw only each skill's `purpose`, `inputs` and `never` from `skill.json` and the workspace's file list: no
  description, no `SKILL.md`, no authored prompt and no v1 held-out prompt. Five should-trigger and five
  should-not-trigger prompts per skill. They are committed before any run on them. The validator refuses a v2 prompt
  that is also an authored or a v1 prompt, and requires a file for every skill.
- **Held-out v1 (`evals/heldout/`), secondary.** Kept as written in OSS-3e. One revert decision was based on it, so it
  is partly spent.
- **Authored (`evals/<skill>.json`), secondary.** Descriptions were tuned against these.

## Measurement

- Model `haiku` (Claude Haiku 5.5), the Claude Code CLI installed on the runner's machine (2.1.328 at registration),
  default effort, 3 runs per prompt. All three sets are run once, in one pass.
- A should-trigger prompt counts when at least 2 of its 3 runs load the skill. A should-not-trigger prompt counts
  against the skill when any run loads it.
- **Bars, unchanged:** each skill loads for at least 75% of its should-trigger prompts and for none of its
  should-not-trigger prompts; across the pack, at least 85% and at most 5%.
- **The verdict is the held-out v2 pack line:** PASS only when the pack bar holds and every skill meets its own bar.
  Otherwise FAIL, with a diagnosis per failing skill from the miss lists. v1 and authored are reported beside it and
  never replace it.
- **No tuning.** No skill description, `SKILL.md`, prompt or judging rule is edited between the v2 commit and the
  report, nor after the report in the same change.

## Cost cap

- Estimate before the run, from the last measured runs (690 runs, empty folder, 4 calls: 7.29M cache-write, 36.4M
  cache-read, 5.6k output tokens, about $1.28 at Haiku 5.5 list prices of $0.10 input, $0.125 cache write, $0.01
  cache read and $0.50 output per million tokens): about 2,142 runs, at up to three times the old cost per run for a
  real workspace and twice the calls, is about $12.
- **Stop if the estimated total spend passes $20.** The runner saves token counts with every run; spend is
  recomputed from them during the run, and the run is stopped and reported if it would pass $20.
- **Optional Sonnet 5.5 row on held-out v2,** only if its estimate is under $10: Haiku's measured held-out v2 tokens
  priced at Sonnet 5.5 list prices ($2 input, $2.50 cache write, $0.10 cache read, $10 output per million tokens).
  Otherwise it is not run, and `RESULTS.md` and the README say so with the estimate.
