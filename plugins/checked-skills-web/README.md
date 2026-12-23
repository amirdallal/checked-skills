# checked-skills: Web delivery

<!-- GENERATED from pack.json and each skill's skill.json. Do not edit by hand. -->

Move a client website safely: capture the old site, then cut over the new one. This plugin is part of checked-skills, a pack of agent skills that each pass one contract checked in CI: what the skill needs, what it never does, where it came from, and evals that test when it loads.

## Skills (2)

- **site-harvest**: Capture an old website read-only: page inventory, verbatim copy, full-size images, every old URL and a redirect map.
- **site-launch**: Run a website's go-live as gated steps: indexing, redirects, a DNS table the user enters, read-only proof, rollback.

## Where to find more

[The checked-skills repository](https://github.com/amirdallal/checked-skills) says how to get this plugin and the others. It also holds the source, the tests and the evals.

Each skill loads when a request matches its description. What each one needs and what it never does are on [its page](https://github.com/amirdallal/checked-skills/tree/main/docs/skills).

Licence: MIT (see LICENSE).
