# checked-skills: Engineering

<!-- GENERATED from pack.json and each skill's skill.json. Do not edit by hand. -->

Review database, tenancy and CI changes before they reach production, and recover when tooling breaks. This plugin is part of checked-skills, a pack of agent skills that each pass one contract checked in CI: what the skill needs, what it never does, where it came from, and evals that test when it loads.

## Skills (4)

- **migration-safety-review**: Reviews a Postgres migration for locks, rewrites and deploy-order breaks before it reaches production.
- **multi-tenant-guardian**: Reviews code and schema that cross a tenant boundary, in any stack, and names the tests that prove it.
- **self-hosted-runners**: Moves a private repo's GitHub Actions onto your own Linux or WSL machine as systemd runner services.
- **worktree-windows-rescue**: Recovers stuck git worktrees on Windows: locked files, failed removes and prunes, junction-safe deletes.

## Where to find more

[The checked-skills repository](https://github.com/amirdallal/checked-skills) says how to get this plugin and the others. It also holds the source, the tests and the evals.

Each skill loads when a request matches its description. What each one needs and what it never does are on [its page](https://github.com/amirdallal/checked-skills/tree/main/docs/skills).

Licence: MIT (see LICENSE).
