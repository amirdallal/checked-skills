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

Every folder passes. The one warning is `ICON_MISSING`: no plugin has an icon. The directory takes the icon only the
first time a plugin is saved or submitted, so add one before the first save if the listing should have it: a square
PNG of 512 to 2048 px, under 2 MB, at `.claude-plugin/icon.png` in the folder. The build owns everything under
`plugins/` and deletes files it did not write, so the icon has to come through the build (a source image it copies
into each folder), not be dropped into a folder by hand.

A new version reaches people who installed a plugin only when its `version` in `pack.json` rises. `python
tools/validate.py --base origin/main` fails a change that alters a plugin's skills without raising it.
