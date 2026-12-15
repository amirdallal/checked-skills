# Worked example (fictional)

A 30-day run for a developer who works in three repositories. All names and numbers are made up.

## Input

> what do I keep repeating? last 30 days. My repos are ~/code/api and ~/code/web.

The skill ran `extract.py --days 30` (212 sessions active in the window, 41 seconds), then
`digest.py <rows> --repo ~/code/api --repo ~/code/web`.

## One scored row, worked

The digest showed, in section B, `inline:python:openpyxl` in 14 sessions, 3.1 calls per session, err 1.4; in section
E, `chore(report):` 13 times in `web`; and one lesson note, `feedback-weekly-report.md`, matched.

- Runs: 14 sessions in 30 days (the 13 commits are the same task, counted once).
- Minutes per run: 3.1 calls of a script written by hand, about 6 minutes each: **18 est.**
- Error-proneness: 1.4 / 2 = 0.7, +0.2 for the matching note, +0.2 for one rerun = **1.1**.
- Value: 14 x 18 x (1 + 1.1) = **529**.

## The table shown to the user

| # | Candidate (proposed skill) | Evidence | Steps it would encode | Coverage | runs x min x (1 + err) = value | Where it belongs |
|---|---|---|---|---|---|---|
| 1 | `weekly-report`: build the weekly metrics workbook | B: `inline:python:openpyxl` 14 sessions; E: `chore(report):` 13; note matched; e.g. "11-03 weekly numbers", "11-24 report again" | query, fill the template, check totals, commit | none | 14 x 18 est. x 2.1 = 529 | personal, ships its script |
| 2 | `release`: bump, changelog, tag, notes | A: api · typed, 6 sessions, median 35 min, err 1.6; E: `chore(release):` 6 | bump version, write changelog, tag, draft notes | covered, unused: a `release` skill exists but never ran (its description never says "cut a release") | 6 x 35 x 1.8 = 378 | fix the existing skill's description |
| 3 | `flaky-test-triage` | C3: 5 prompts "test failing again", median 22 min, err 2.4 -> 1.2 | rerun, bisect, quarantine, open issue | partial: a written rule, no script | 5 x 22 x 2.2 = 242 | this project |
| - | CI cache warm-up | B: `gh run rerun` 9 sessions | - | - | - | not a skill: fix the CI cache key |

**Unused skills:** remove 2 (superseded by `release`); improve 1 (`release`, see row 2); keep 3 (rare by nature:
incident write-up, yearly licence check, migration review).

**Not checked:** time spent outside these transcripts; what the openpyxl scripts did beyond their imports.

## The question

1. Build first: **`weekly-report` (recommended)** / fix `release`'s description / `flaky-test-triage` / none this run.
2. Where: **personal (recommended)** / this project.
3. Unused skills: archive now / **list only, decide later (recommended)** / keep all.
