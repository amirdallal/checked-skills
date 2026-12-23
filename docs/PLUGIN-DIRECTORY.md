# Submitting the plugins to a plugin directory

A maintainer note. A plugin directory takes one plugin per submission: a GitHub repository, the path of a folder that
holds `.claude-plugin/plugin.json`, and a branch or tag. Each plugin below is such a folder, generated from `skills/`
by `python tools/build_catalog.py`. Never edit a folder by hand: change the skill, then rebuild.

| Plugin (marketplace name) | Name in `plugin.json` | Repository | Plugin path | Branch |
|---|---|---|---|---|
| `career` | `checked-skills-career` | `amirdallal/checked-skills` | `plugins/checked-skills-career` | `main` |
| `engineering` | `checked-skills-engineering` | `amirdallal/checked-skills` | `plugins/checked-skills-engineering` | `main` |
| `research` | `checked-skills-research` | `amirdallal/checked-skills` | `plugins/checked-skills-research` | `main` |
| `web` | `checked-skills-web` | `amirdallal/checked-skills` | `plugins/checked-skills-web` | `main` |
| `webaudit` | `checked-skills-webaudit` | `amirdallal/checked-skills` | `plugins/checked-skills-webaudit` | `main` |
| `writing` | `checked-skills-writing` | `amirdallal/checked-skills` | `plugins/checked-skills-writing` | `main` |

Before a submission, run the directory's own checks on each folder (Claude Code 2.1.328 or later):

```sh
claude plugin validate plugins/checked-skills-webaudit --profile directory
```

Every folder passes with no findings. Each carries the pack's icon at `.claude-plugin/icon.png` (a square PNG of 1024
px, about 9 KB; the directory takes 512 to 2048 px, under 2 MB). The directory takes the icon only the first time a
plugin is saved or submitted, so it was settled before any submission. The build owns everything under `plugins/` and
deletes files it did not write, so the icon comes through the build: `pack.json` names `assets/icon.png`, which
`python tools/draw_icon.py` draws, and `build_catalog.py` copies it into every folder. To change it, change
`tools/skillpack/icon.py`, run both tools and commit the result; a test fails if the committed icon differs from a
redraw. `python tools/draw_icon.py --sheet assets/icon-review.png` redraws the review sheet: the icon at 512 px and
at 32 px, on a light page and a dark one.

## Text the directory refuses

Career and Web audit are the two plugins submitted. After its security scan, the directory checks the words in every
file of a plugin, and it refuses install steps, download and shell commands, package manager names, `$VARIABLES`, and
the names of settings, credentials and agent files and of hooks. So a skill in these two plugins names the capability
("request only the response headers") and not the command, and a plugin's README points to this repository for how to
get it.

The word "install" alone gets a file refused, in any form and in plain prose: Web audit 1.0.2 was refused for it. Write
"present" or "add" instead, and keep a safety rule as strict as it was: the agent still asks before it adds or
downloads anything. Whether the directory accepts "download" in plain prose is not known yet.

Web audit 1.0.3 was refused for its last use, in the `description` of `skills/webaudit/SKILL.md` ("It runs the
installed webaudit audits"). Version 1.0.4 drops that word. The published load rates were measured with the earlier
description and not measured again, so the edit is recorded in
[`evals/description-edits.json`](../evals/description-edits.json), and the README, the skills map, the site and
[the evals README](../evals/README.md) say so.

`tests/test_directory_text.py` fails when such text comes back, with no exceptions. It is our own reading of the
directory's words, not the directory's scanner: a green test does not promise a pass. The other four plugins are not
submitted, and some of their skills need commands, so the test does not cover them. Before submitting one, add its
folder to the test.

## Versions

A new version reaches people who installed a plugin only when its `version` in `pack.json` rises. `python
tools/validate.py --base origin/main` fails a change that alters a plugin's skills without raising it.
