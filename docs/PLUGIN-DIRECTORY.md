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

## Text kept out of the submitted plugins

Career and Web audit are the two plugins submitted. After its security scan, the directory runs a policy check on a
plugin's files. It names the file it refuses and a short label, not the text it means. To be careful, these two plugins
hold no install steps, download or shell commands, package manager names, `$VARIABLES`, or names of settings,
credentials and agent files or of hooks. A skill names the capability ("request only the response headers") and not the
command, and a plugin's README points to this repository for how to get it.

What we know as of 2026-12-23. Web audit 1.0.2, 1.0.3 and 1.0.4 were each refused with the label "(install)" for one
file, `skills/webaudit/SKILL.md`. We first took the label for the word "install":

- In 1.0.2 the word was in 30 of the plugin's files, and only this one was named.
- 1.0.3 kept the word in one place, that file's `description` ("It runs the installed webaudit audits").
- 1.0.4 held no form of the word anywhere, and was refused the same way.
- 1.0.5 changed one thing in that file: step 4, about chosen audits that are missing, no longer says where to get one.
  It was accepted.

So the label very likely meant that step, not the word. The directory has not confirmed it. The lesson: a skill does not
tell a reader where to get a missing skill or plugin. It names what is missing and carries on with the rest.

1.0.4 had also dropped the word "installed" from the description. The published load rates were measured with the
earlier description, so 1.0.6, the version after the accepted one, puts it back exactly as it was measured. 1.0.6 passed
the security scan and was then refused as an update to a live plugin ("Text changed in a plugin with commands"), a rule
that refuses any text change while the plugin holds web addresses, "download" and similar text; it named
`example-report.md` and `report-format.md` files, not the description. So 1.0.5 stays live, and the refusal says nothing
about the word.

`tests/test_directory_text.py` fails when any of the text listed above comes back, with no exceptions. It looks for
install steps and commands, not for the word in a plain sentence, and it cannot see a sentence that says where to get a
skill: check that by reading. The test is our own caution, not the directory's scanner: a green test does not promise a
pass, and 1.0.4 was refused with it green. The other four plugins are not submitted, and some of their skills need
commands, so the test does not cover them. Before submitting one, add its folder to the test.

## Versions

A new version reaches people who installed a plugin only when its `version` in `pack.json` rises. `python
tools/validate.py --base origin/main` fails a change that alters a plugin's skills without raising it.
