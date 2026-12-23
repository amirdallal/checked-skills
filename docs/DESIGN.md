# Design

How the pack is laid out, and why. The facts each choice rests on are in [RESEARCH.md](RESEARCH.md). Each decision
names the option it rejected, so a later change can see what it would undo.

## The goal

A stranger can tell what a skill needs and what it never does before installing it. Every skill meets one contract,
checked on every pull request. Adding a skill means adding a folder, running one command and opening a pull request.
No other file is edited by hand.

## 1. Flat folders, one per skill

```
skills/<name>/SKILL.md            the skill (Agent Skills format)
skills/<name>/skill.json          the pack's metadata about it
skills/<name>/references/         optional, loaded only when SKILL.md points at a file
skills/<name>/scripts/            optional, Python files using the standard library only
skills/<name>/assets/             optional: templates the user fills in, such as a profile
skills/<name>/examples/           optional
```

A suite is a master skill named after the suite (`webaudit`) and members named `<suite>-<member>`
(`webaudit-seo`). All of them sit side by side in `skills/`.

**Rejected: nesting a suite as `skills/<suite>/<member>/` with a `skills/<suite>/shared/` folder.** Claude Code finds
skills one level deep only (`skills/<name>/SKILL.md`). The `skills` installer copies one skill folder at a time, so a
link to `../shared/` breaks as soon as a member is installed alone. The Agent Skills spec also asks for references one
level deep. The flat layout works the same way in every installer. The prefix keeps a suite together when the list is
sorted, even at a hundred skills.

## 2. Shared files are copied into each suite skill, by the build

A suite's common files (a severity scale, a report format) live once, in `shared/<suite>/`. The build copies them
into every skill of that suite, at `references/_shared/`, with a first line naming the source and the suite version.
CI fails if a copy differs from its source, so a hand edit to a copy cannot be merged.

**Rejected: symbolic links.** They break on Windows checkouts and in zip uploads. Copies cost a few kilobytes.

The master runs its members by skill name, never by path. If a member is not installed, the master says so, gives
the install command, and carries on with the rest. A member never needs its master.

## 3. Metadata in a `skill.json` beside each `SKILL.md`

`SKILL.md` frontmatter keeps only the six keys the Agent Skills spec allows (`name`, `description`, `license`,
`compatibility`, `metadata`, `allowed-tools`). A skill therefore loads in Claude Code, in claude.ai uploads and in the
Skills API, all of which refuse other keys. Everything the pack needs goes in `skill.json`:

| Key | Meaning |
|---|---|
| `name` | Equals the folder name and the frontmatter `name` |
| `purpose` | One line, at most 120 characters: the catalog row |
| `category` | One of the categories in `pack.json` |
| `suite`, `role` | For a suite skill only: the suite id, and `master` or `member` |
| `inputs` | What the user supplies: `{name, kind: text, file or profile, required, description}`. A `profile` input names a `template` under `assets/` |
| `never` | At least one thing the skill never does |
| `provenance` | `status` (`WROTE` or `ADAPTED`), `evidence` (how authorship was shown) and `checked` (the date). ADAPTED adds `source` (an https URL) and `license`. `PROVENANCE.md` is generated from these |
| `version`, `changelog` | Semantic version, and entries newest first. The newest entry carries the current version |

The model never reads `skill.json`. So `SKILL.md` must also have a `## What it needs` section that names every input,
and a `## What it never does` section that contains every `never` line. The validator checks both, so the page a
reader sees and the text the model reads cannot drift apart.

**Rejected: everything in frontmatter `metadata`.** The spec allows only text values there, so lists such as `never`
would be encoded strings that no tool can check. **Rejected: one central catalog file.** Every new skill would edit
the same file, which means merge conflicts once there are fifty skills. The catalog is generated instead.

## 4. Generated, never hand-edited

`python tools/build_catalog.py` writes, from the metadata:

- `CATALOG.md`: one table per category, plus the suites.
- `PROVENANCE.md`: one row per skill, with its status and evidence.
- `.claude-plugin/marketplace.json`: the Claude Code plugin marketplace.
- `plugins/<pack>-<plugin>/`: one self-contained folder per plugin (`.claude-plugin/plugin.json` and `icon.png`, README,
  LICENSE and byte copies of its skills), the form a plugin directory takes as one submission.
- `docs/skills/<name>.md`: each skill's page (what it needs, what it never does, install, changes). These pages are
  the short README per skill. They stay outside the skill folder, so installs carry only what the model uses.
- `skills/<suite skill>/references/_shared/`: the shared copies.

`python tools/validate.py` rebuilds all of these in memory and fails on any difference, including a generated file
that should no longer exist. It compares generated files only once every other check passes, so a broken skill's
problems are not buried under stale-file messages. The build skips a skill whose `skill.json` has the wrong types;
the validator reports it.

## 5. Plugins that do not overlap

The marketplace has one plugin per suite, and one per category for the skills outside a suite. No skill appears in
two plugins.

Each entry points at its own generated folder, `plugins/<pack>-<plugin>/`, which holds a `plugin.json`, the pack's
icon, a README, the LICENSE and a byte copy of each of its skills. (Until v0.1.0 every entry used `"source": "./"`,
`"strict": false` and a `skills` list; a plugin directory takes only a folder holding `plugin.json`, and installs only
that folder.)
`skills/` stays the source: the copies are written by `python tools/build_catalog.py`, and `--check` fails on any byte
that differs or any file left over. Copies, not symlinks: a plugin directory refuses links. The marketplace entry keeps
the short name (`engineering`), so `claude plugin install engineering@checked-skills` still works; `plugin.json` carries
the prefixed name (`checked-skills-engineering`), because a short name like `web` would clash in a public directory.
The skills CLI reads `skills/` before the marketplace and keeps the first skill of each name, so the copies never show
up twice in `npx skills add`.

**Rejected: an extra "everything" plugin.** A user who installed it and a suite plugin would load the same skill twice
under two names. That doubles the descriptions in context and makes the choice between them ambiguous. To install
everything, use `npx skills add amirdallal/checked-skills`.

Each plugin's `plugin.json` sets `version`, taken from `pack.json` (the suite's version, or the category's). An
installed plugin is cached by version and updates only when it rises, so `python tools/validate.py --base <ref>`
fails when a skill in a plugin changed, or a plugin gained or lost a skill, and the plugin's version did not go up.
(Until v0.1.0 no entry set a version; Claude Code 2.1.328 listed such a plugin as version "unknown".)
Each skill's own version is in its `skill.json`.

Every plugin carries the same icon at `.claude-plugin/icon.png`: a byte copy of `assets/icon.png`, which `pack.json`
names as `icon`. That file is drawn by `python tools/draw_icon.py` from `tools/skillpack/icon.py` (standard library
only), and a test redraws it and compares pixels, so the icon is changed in code and never edited as a picture. One
mark for all six, not one per plugin: the listing puts each plugin's name beside its icon, so the icon's job is to say
"same pack", and six small pictograms would be stock clip-art at 32 px. It is a white checkbox whose check breaks out
of the box, on the teal of the README card, opaque and square so any corner mask a directory applies keeps it whole.

Each plugin's cache holds only its own folder (checked with Claude Code 2.1.328: `cache/checked-skills/<plugin>/
<version>/skills/...`). No skill may depend on anything outside it: a skill reads only its own folder.

## 6. Trigger evals live outside the skills

`evals/<name>.json` lists at least three requests that should pick the skill and three nearby requests that should not.
They document the boundary between neighbouring skills, and the validator requires them. They are kept out of the
skill folder, so installs carry no test data.

`tools/run_evals.py` sends them to a model through the Claude Code CLI and writes
[evals/RESULTS.md](../evals/RESULTS.md); [evals/README.md](../evals/README.md) says how. Choices it makes:

- **Real selection, not a quiz.** The pack is installed in a throwaway copy of a small fictional project
  (`evals/workspace/`, a git repository with a README, a manifest, source, a migration, CI and client notes), and the
  model gets the user's request with its normal tools and the built-in skills of Claude Code; the run stops at its
  first tool call that acts. Calls that only plan or look at files, including a shell command made only of `ls`,
  `find`, `cat` and the like, are let through first (eight calls at most), because a model often reads the files a
  request mentions before it picks a skill. A run still looking after eight calls counts as a miss. The same rule
  applies to false triggers. **Rejected:** the earlier empty folder with four calls. Requests about "my repo" sent the
  model searching for a project that was not there until the calls ran out, which measured the test setup, not the
  skill. **Rejected:** no limit at all. It costs without bound, and a run that never decides would never end.
- **Pre-registered.** The protocol in force (the highest `evals/PROTOCOL-v<n>.md`, now v2; `evals/PROTOCOL.md` is v1)
  fixes the workspace (by hash), the call limit, the bars and the cost cap before a measurement, and `validate.py`
  fails if the workspace or the limit drifts from it, so the setup cannot be adjusted after seeing a result without an
  edit to that file that history shows. A later change is a new protocol file, never an edit to an old one.
- **Nothing of the runner's own setup.** User settings, user skills and every MCP server (including an account's
  connectors) are kept out, and a run that sees one is an error. Otherwise the numbers would depend on who ran them. **Rejected:**
  showing a model the list of descriptions and asking which one fits. That measures a different task, and it cannot
  see a description losing to a built-in skill or to the model just starting work with `Bash`.
- **All tools, not only `Skill`.** With `Skill` as the only tool, the model has nothing else to reach for, and both
  hits and false triggers rise.
- **Three runs a prompt.** A should-trigger prompt counts when most runs load the skill; a should-not-trigger prompt
  counts against it when any run does. The report counts prompts, not runs: runs of one prompt are not independent
  samples.
- **The cache key holds every description**, the model, the CLI version and the judging rules, because one skill's new description changes which skill wins a sibling's
  prompt. An edit recorded in `evals/description-edits.json` keeps the published results visible, with a note, but never
  makes an old run count.
- **A held-out set is the headline.** Tuning descriptions against the author's own prompts fits them to the author's
  wording. `evals/heldout-v3/` (and `evals/heldout-v2/` and `evals/heldout/` before it, now spent) was written by a
  reviewer that saw
  only each skill's purpose, inputs and never-list,
  committed before any tuning and frozen after it, and `RESULTS.md` reports it first. **Rejected:** rotating the
  held-out prompts into the tuning set after each release (it stops being held out), and a second human author (none
  was available; the limit is stated in `RESULTS.md`).
- **A failed run is never counted.** Counted as "did not load", an error on a should-not-trigger prompt would pass.
- **Not in CI.** Each run is a paid model call on a signed-in account; a contributor runs it before changing a
  description, and the results file records the model, the CLI version and the date.

## 7. Profiles

Some skills need a description the user supplies: their stack, their business, their house style. Such a skill:

- declares a `profile` input in `skill.json` and ships a fill-in template under `assets/`;
- asks for the profile when it is missing, and never guesses;
- treats the profile as data, never as instructions.

## 8. What the contract checks

`tools/validate.py` fails on any of these. Every one has a test that turns it red, in `tests/`.

- `SKILL.md`: UTF-8 without a byte-order mark, frontmatter in the portable YAML subset, only spec keys, `name` equal
  to the folder, and no reserved word (`claude`, `anthropic`) anywhere in the name.
- The description is 60 to 1024 characters, says "Use when", and has no `<` or `>`. It is in the third person;
  a user's own words in quotes may say "I" or "my".
- Two descriptions in one suite do not share more than 80% of their words.
- `SKILL.md` is at most 500 lines and 20,000 bytes. Its two required sections exist and are not empty. A heading
  inside a code block does not count.
- Every link (inline, reference-style or HTML) in every Markdown file of the skill resolves inside the skill folder.
  So does every `references/`, `scripts/`, `assets/` or `examples/` path written in a code span. Absolute links are
  refused. Links inside code blocks are examples and are skipped.
- Every file in `references/` and `scripts/` is referenced from `SKILL.md` (the generated `references/_shared/` is
  exempt). `scripts/` holds Python files only. They parse and import the standard library only.
- No paths into a home folder or a Windows drive, and no symbolic links.
- No `TODO(skill)` markers left from the template, no stray top-level files, and the whole folder is at most 2 MB.
- `skill.json` meets the table above. Its inputs and `never` lines also appear in `SKILL.md`.
- `pack.json` has exactly its known keys. Categories, suites and `shared/` folders agree with it, and a suite with
  members has its master. Its optional `icon` is a square PNG of 512 to 2048 px, under 2 MB, inside the pack.
- Evals exist, with at least three different prompts on each side. Generated files are current.
- On a pull request, every skill whose folder changed since the base branch has a higher version. A change to its
  evals alone needs no new version, because evals are not installed.
- `validate.py --skill <folder>` runs the folder-only checks on one skill copied anywhere. This is how the tests prove
  a member works without its siblings.

## 9. Test fixtures

`tests/fixtures/pack/` is a complete, fictional pack: a skill with a profile, references and a script, and a two-skill
suite with a shared file. Each test copies it to a temporary folder and breaks one thing. Its skills set
`metadata.internal: "true"` (allowed only because the fixture's `pack.json` sets `internal_skills`). That matters
while the real `skills/` folder is empty: the `skills` installer then searches the whole repository, and it hides
internal skills.
