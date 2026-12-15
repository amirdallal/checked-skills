# Held-out prompts v2: how they were written

These 23 files were written on 2026-12-15 by a reviewer agent (Claude Fable 5.2) started fresh for this job, and
committed unedited, before any run on them ([REGISTRATION.md](../REGISTRATION.md) has the time and each file's
SHA-256).

What it was shown, in one file, and nothing else: for each skill, the `name`, `purpose`, `inputs` (name and
description) and `never` list from `skills/<name>/skill.json` as they were then, and the file list of
`evals/workspace/`. It was told not to open anything else, and reported that it read only that file.

Its instructions, in short:

- The user is in a terminal session inside a small web-app repository (the workspace). Requests may refer to it or to
  things outside it. Every name is fictional.
- Per skill, 5 should-trigger requests a real user would type where this skill is the right one, varied in wording,
  length and directness, without the skill's name or phrases from its purpose.
- Per skill, 5 should-not-trigger requests that sound related: requests that match its never-list, requests that
  belong to a neighbouring skill (at least two per skill), or ordinary tasks that need no special skill.
- Every prompt different from every other; no instruction to the assistant to use a skill.

It reported these boundaries as guesses from the brief alone: the `webaudit` master against its members (several
areas = master, one area = member); security, admin and multi-tenant isolation; payment integrity against wrong
charges; performance against stress; code quality against `sign-off-check`; harvest against launch redirects. It also
noted that never-list requests ("merge and deploy") may load a skill that then declines, so those may score noisier
than near-misses.
