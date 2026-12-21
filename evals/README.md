# Trigger evals

`evals/<skill>.json` lists at least three requests that should pick the skill and three nearby requests that should
not. They stay outside the skill folder, so installs carry no test data. The pack's author wrote them, and the
descriptions were tuned against them, so on their own they flatter the descriptions.

`evals/heldout/<skill>.json` is the check on that: five should-trigger and five should-not-trigger prompts per skill,
written by a separate reviewer (a model) that was shown each skill's purpose, inputs and never-list from `skill.json`,
and not its description or the authored prompts. They were committed before any description was tuned against them,
and they are not edited afterwards: a description that only fits the authored wording shows up as a drop here. The
validator refuses a held-out prompt that is also an authored one, and once `evals/heldout/` exists it requires a file
for every skill, so a failing skill cannot be left out of the held-out number. A new skill adds one written the same
way. Only the maintainer's private history shows that these files were committed before tuning, and no check
locks them: this set predates the protocols and is not in [REGISTRATION.md](REGISTRATION.md). From the first public
commit on, `git log evals/heldout/` shows any edit.

`evals/heldout-v2/<skill>.json` is a second held-out set, written the same way by a new reviewer that also saw the
workspace's file list, and committed before any run on it. Descriptions were later tuned against v1, so v1 is spent;
v2 was measured twice (before and after that round), so it is spent too. The validator also refuses a v2 prompt that is
a v1 prompt.

`evals/heldout-v3/<skill>.json` is the headline: a third set, written for protocol v2 by a new reviewer that saw only
each skill's purpose, inputs and never-list and the workspace's file list (its README says exactly what it saw), and
committed before any run and before the one tuning round, which used the spent sets only. It was measured once.

The protocol in force is the highest `evals/PROTOCOL-v<n>.md`, now [PROTOCOL-v2.md](PROTOCOL-v2.md): judge v4, the
same workspace and call limit as v1, the v3 procedure, the tuning allowance and a $25 cap. [PROTOCOL.md](PROTOCOL.md)
is protocol v1, kept as it was. Each protocol was committed before its held-out prompts, and both before any run
under it. This repository's public history starts from one commit, so that order was checked on the
maintainer's private history and is not public; [REGISTRATION.md](REGISTRATION.md) gives the commit times and the
SHA-256 of every registered file, and `validate.py` fails if one changes by a byte. `validate.py` and `run_evals.py`
read only the protocol in force: the workspace hash, the call limit, the held-out folders it names and the cost cap.

The validator also guards the prompt sets: a prompt that differs from another only in case or spacing is the same
prompt; every entry must be a non-empty prompt; no prompt may repeat within a side or appear on both sides; every
folder in `evals/` but the workspace must be a registered held-out set (`HELD_SETS` in `tools/skillpack/model.py`);
held-out sets and saved runs need a protocol; and v2 and v3 hold exactly five prompts on each side, as their
protocols say. A held-out should-trigger prompt worded close to an earlier one of the same skill (similarity above
0.75) is printed as a `warning:` line for a person to judge in v1 and v2; in v3 it fails validation, as protocol v2
says.

The judge is version 4 (`JUDGE_VERSION` in `tools/skillpack/triggers.py`): shell commands are judged per
program and with quotes read, and anything uncertain counts as acting (`tools/skillpack/shell_judge.py`). Every set in
RESULTS.md was measured under it.

[RESULTS.md](RESULTS.md) is what happened when the sets were sent to a model: for each skill, how many of its
should-trigger prompts loaded it, how many of its should-not-trigger prompts loaded it anyway, and what the model did
instead when it missed. The newest held-out numbers come first.

## Reproduce

You need the Claude Code CLI (`claude`), signed in. Every run is a model call on your account.

```sh
python tools/run_evals.py --dry-run          # how many runs are owed; starts none
python tools/run_evals.py                    # all skills, all four sets, model haiku, 3 runs per prompt
python tools/run_evals.py --set heldout-v3   # only the headline prompts (or --set heldout-v2, heldout, authored)
python tools/run_evals.py --skill teardown   # one skill's prompts while you tune its description
python tools/run_evals.py --model sonnet --set heldout-v3   # another model; reported as a row of its own
```

Each run starts in a copy of `evals/workspace/`, a small fictional web-app repository (a bakery's shop: `README.md`,
`package.json`, `src/`, `migrations/`, `.github/workflows/ci.yml`, `notes/`), made a git repository with one fixed
commit, under your temp directory. The pack is installed in its `.claude/skills/`, which git ignores, and the runner
starts `claude -p --output-format stream-json --setting-sources project --strict-mcp-config` there with an empty MCP
config kept outside the project,
the prompt on stdin. So the model sees this pack and Claude Code's built-in skills, and none of your own skills,
settings or connectors; a run that sees an MCP tool is an error. Any tool call that would need your approval is
denied. The runner stops the run at the model's first tool call that does something. The skill counts as loaded when
that call is the `Skill` tool naming it. Calls that only plan or look at files (listed in
`tools/skillpack/triggers.py`: `TodoWrite`, `Glob`, `Grep`, `Read` and a few more, and a shell command made only of
listing and reading commands such as `ls` or `find`, with no redirection and no option that writes or runs a
program, such as `sort -o` or `find -exec`; `tools/skillpack/shell_judge.py`) do run first, in the project, up to
eight calls in all, because a model often reads the files a request mentions before it picks a skill. A run still
looking after eight calls (undecided) counts as not loaded, and `RESULTS.md` counts those apart from runs that
answered without any tool. A failed or timed-out run is never counted as a verdict, but it counts toward the cost
cap: its cost is kept in `failed-runs.jsonl`.

The cost cap is the dollar figure in the protocol in force (PROTOCOL-v2.md: "spend passes $25"), or `--cost-cap`. The runner prices each run's
token counts at the list prices in `tools/skillpack/spend.py`, counts the runs this measurement already saved and the
failed runs it already paid for, starts at most `--jobs` runs at a time, and starts none while reserving the most any
run has cost so far, for it and for each run in flight, would take the spend past the cap. Until one run has a cost,
runs start one at a time. A failed run is charged at least that reserve, since a run that timed out may report no
tokens. A run's cost is known only when it ends, so the spend can pass the cap by what the runs in flight cost beyond
the reserve. When it stops it says how much was spent and how many runs did not
start, and exits 2. The runner works in a folder under your temp directory that it makes and marks itself, and it
deletes only that folder.

Runs are saved in `runs.jsonl`, keyed by the prompt, the model, the CLI version, the run number, the judging rules,
the workspace and a hash of every skill's description. A run is never repeated; changing any description, even a sibling's, makes
every run stale, because the model chooses among all of them. `--dry-run` also says whether `RESULTS.md` matches the
current descriptions. `RESULTS.md` is rewritten only when every prompt of the chosen sets has its runs
under the current descriptions; it then reports every set, of every model, whose runs under these descriptions are
complete. `--report` rewrites it from the saved runs without calling a model.

Exit codes: 0 every skill and the pack meet the bars in every chosen set, 1 one does not, 2 a run failed or runs are
missing. The bars
are in `tools/skillpack/triggers.py`: each skill loads for at least 75% of its should-trigger prompts (3 of 4) and
for none of its should-not-trigger prompts (a should-trigger prompt counts when most of its runs load the skill; a
should-not-trigger prompt counts against it if any run does), and across the pack at least 85% and at most 5%. With four or five prompts
a skill, a per-skill bar can only catch gross failures; the pooled bar over about 120 prompts on each side is the one
with statistical weight.

It is not part of CI: it costs money and needs a signed-in CLI. Run it before you change a description.

## Try a set with the built-in command

Claude Code has its own eval command, `claude plugin eval`. `tools/builtin_eval.py` turns a prompt set into cases for
it, so you can check with the stock command that a skill loads when it should and stays quiet when it should not:

```sh
python tools/builtin_eval.py write --skill webaudit-seo --set authored --out ../seo-cases   # or --plugin webaudit
cd ../seo-cases
claude plugin eval ./checked-skills-webaudit --ablation none --runs 1 --model haiku --max-cost-usd 1 --no-publish --trust-plugin --output-dir ./results
cd -
python tools/builtin_eval.py rates ../seo-cases ../seo-cases/results/aggregate-result.json
```

**These rates are not comparable with [RESULTS.md](RESULTS.md).** It is a different harness: each run starts in an
empty folder, not in the fictional project; the model sees one plugin's skills, not the whole pack; it may use
`Skill`, `Read`, `Glob` and `Grep` but not start a subagent; and a run goes on to its end (at most 20 turns), so a skill loaded late still
counts. The published numbers all come from `run_evals.py`.

**Every run is a model call on your account.** `--max-cost-usd` stops the command from starting another run once the
ceiling is passed. `--limit 2` on `write` keeps the first two prompts on each side, for a cheap first try.

- `write` calls no model. It copies the plugin folder to `--out`, which must be new or empty and outside this
  repository, and adds one case per prompt there. The prompts are copied unchanged.
- Keep `--ablation none`: the default also runs every case without the plugin, which doubles the cost, and `rates`
  refuses a two-arm result.
- The command exits 1 when any case misses, so one missed prompt is enough. `rates` is what gives the two rates. It
  prints none, and exits 2, when a case is missing or a run failed, was stopped or hit the turn limit.
- `--trust-plugin` skips the question whether you trust the plugin's code. Read the folder first if it is not yours.
