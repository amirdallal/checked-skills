# Research behind the design

Read on 2026-12-14. Every fact below names its source and, where it has one, the version or commit read. The design
choices these facts drive are in [DESIGN.md](DESIGN.md).

## 1. The Agent Skills format

Source: the specification at <https://agentskills.io/specification> (spec repo `agentskills/agentskills` at
`83021e2`, 2026-11-04), and its reference validator `skills-ref` 0.1.1
(<https://github.com/agentskills/agentskills/blob/main/skills-ref/src/skills_ref/validator.py>).

- `SKILL.md` starts with YAML frontmatter. Required: `name` and `description`. Optional: `license`, `compatibility`,
  `metadata`, `allowed-tools` (experimental). The specification defines nothing else.
- `name`: 1 to 64 characters, lowercase letters, digits and `-`; no leading, trailing or doubled `-`; must match the
  parent folder's name.
- `description`: 1 to 1024 characters. `compatibility`: at most 500. `metadata`: a map from string keys to string
  values.
- `skills-ref validate` rejects any key outside those six. Claude Code's skills page says the same holds for claude.ai
  uploads and the Skills API: other keys are a hard error on upload.
- Size: keep the main `SKILL.md` under 500 lines; the body under about 5,000 tokens.
- Progressive disclosure: only `name` and `description` are loaded up front. The body loads when the skill is chosen.
  Files in `references/`, `scripts/` and `assets/` load only when the body points at them. References use relative
  paths from the skill root and stay one level deep.

## 2. Claude Code's reading of the format

Source: <https://code.claude.com/docs/en/skills> (read 2026-12-14).

- Claude Code also reads keys the specification does not have (`when_to_use`, `argument-hint`,
  `disable-model-invocation`, `allowed-tools` as a list, `model`, `context`, and others). Unknown keys are ignored.
- `description` and `when_to_use` together are cut at 1,536 characters in the skill listing.
- Claude Code finds skills at `~/.claude/skills/<name>/SKILL.md`, `.claude/skills/<name>/SKILL.md` and, inside a
  plugin, `skills/<name>/SKILL.md`. Every documented location is one level deep. A `skills/<group>/<name>/` layout is
  not documented as found.

## 3. The `skills` command-line installer

Source: npm package `skills` 1.11.0 (published 2026-12-14), repo <https://github.com/vercel-labs/skills> at
`5a66678`: `src/skills/discovery.ts`, `src/skills/plugin-manifest.ts`, `src/agents/definitions.ts`,
`src/agents/installer.ts`, `docs/commands.md`. Needs Node 22.20 or later.

- Discovery order: a `SKILL.md` at the root (then it stops, unless `--full-depth`); then `skills/`, `skills/.curated`,
  `skills/.experimental`, `skills/.system` and the agent folders, walked up to three levels; then paths named in
  `.claude-plugin/marketplace.json` (`plugins[].skills`, local `./` paths only) and `.claude-plugin/plugin.json`.
- A `SKILL.md` found higher up hides anything nested below it.
- A skill with an empty `name` or `description` is skipped with a warning. Duplicate names: the first one wins.
- `metadata.internal: "true"` hides a skill unless `INSTALL_INTERNAL_SKILLS=1`.
- Flags used here: `-l/--list`, `-s/--skill <names>` (`'*'` for all), `-a/--agent claude-code`, `-g/--global`,
  `-y/--yes`, `--copy`.
- A local folder works as a source: `npx skills add ./path`.
- Install target: a canonical copy in `.agents/skills/<name>` (global: `~/.agents/skills/<name>`), linked into the
  agent's folder. For Claude Code that is `.claude/skills` in a project, or `$CLAUDE_CONFIG_DIR/skills`, else
  `~/.claude/skills`, globally. The home folder is Node's `os.homedir()`.
- **It installs one skill folder at a time.** Nothing outside the skill's own folder travels with it.

## 4. Claude Code plugins and marketplaces

Sources: <https://code.claude.com/docs/en/plugins-reference>,
<https://code.claude.com/docs/en/plugin-marketplaces> (read 2026-12-14); `anthropics/skills` at `c82f95b`
(`.claude-plugin/marketplace.json`). Checked locally with Claude Code 2.1.328 (`claude plugin validate`).

- `.claude-plugin/marketplace.json` requires `name`, `owner.name` and `plugins[]`. Each plugin entry requires `name`
  and `source`; it may carry `description`, `version`, `category`, `tags`, `strict` and any `plugin.json` field.
- An entry with `"source": "./"`, `"strict": false` and a `skills` list of `./skills/<name>` paths loads only those
  skills as one plugin. `anthropics/skills` publishes five plugins from one tree this way, with no root `plugin.json`.
  A root `plugin.json` that also declares components conflicts with `strict: false`.
- Plugin skills are namespaced `plugin-name:skill-name`.
- Plugin names starting with `claude-`, `anthropic-` or `cc-plugin-` are errors; `claude` as a word is a warning.
  Marketplace names `agent-skills` and `anthropic-agent-skills` are reserved.
- `claude plugin validate <dir>` reports passed, passed with warnings, or failed; `--strict` turns warnings into
  failures. A marketplace can be added from a local folder: `claude plugin marketplace add ./path`.

## 5. What the best-known public collections do

Read from GitHub on 2026-12-14.

| Collection | Good | Weak |
|---|---|---|
| `anthropics/skills` | Flat `skills/<name>/`, a starter template, several plugins carved from one tree | No CI workflow, so nothing proves a skill is valid; no repo-level licence file detected |
| `obra/superpowers` | Size test (fails a `SKILL.md` of 20,000 bytes or more), a test that dev files stay out of skills, install notes per agent, release notes | The tests are not run by any GitHub workflow |
| `vercel-labs/agent-skills` | CI builds a discovery index; groupings for display | A skill whose `name` differs from its folder, which the specification forbids |
| `ComposioHQ/awesome-claude-skills` | Large, findable | Skills mixed with copies of other people's skills at the root; no validation in CI |
| `travisvn/awesome-claude-skills` | A readable list | A list, not installable |
| `anthropics/claude-plugins-community` | Strong CI: manifest validation, pinned SHAs, security scan | Marked deprecated, to be archived |

The common gap: none of them runs a contract check on every pull request that fails when a skill is malformed, a
referenced file is missing, or the listing has drifted from the skills. That gap is what this pack's frame closes.

## What could not be checked

- Whether Claude Code finds a nested `skills/<group>/<name>/SKILL.md` inside a plugin. The docs are silent; this pack
  does not rely on it.
- Which listing cut is current for an invoked skill after compaction: 5,000 tokens (Claude Code docs) or 20,000
  characters (the `obra/superpowers` test). The validator's size budget sits under both.
- Any install from GitHub: this repository is private, so `npx skills add amirdallal/checked-skills` and
  `claude plugin marketplace add amirdallal/checked-skills` were run only against a local checkout.
