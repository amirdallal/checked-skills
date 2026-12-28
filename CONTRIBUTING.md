# Contributing

Thank you for wanting to help. Issues and pull requests are welcome.

## Before you start

- For anything larger than a small fix, open an issue first so we can agree on the approach.
- Keep a pull request to one change. Small pull requests are reviewed faster.
- Run the check in the README's Quick start, and the project tests (`cd tests`, then `python -m unittest`), before you
  open the pull request.

## Adding a skill

1. Open a "Propose a skill" issue, so the name and the scope are agreed first.
2. Start it from the template:
   `python tools/new_skill.py <name> --category <category> --purpose "One line of what it does"`.
   For a suite member, add `--suite <suite> --role member` and name it `<suite>-<member>`.
3. Replace every `TODO(skill)` in `skills/<name>/` and `evals/<name>.json`, including how authorship was shown
   (`provenance.evidence` in `skill.json`). Keep `SKILL.md` under 500 lines. Put detail in `references/` and link each
   file from `SKILL.md`.
4. Run `python tools/build_catalog.py`, then `python tools/validate.py`. Both must be clean.
   If you have the Claude Code CLI, also run `python tools/run_evals.py --skill <name>` to see whether the description
   loads the skill for its prompts and not for its siblings'. It calls a model, so CI does not run it; a maintainer
   runs the whole pack and updates [evals/RESULTS.md](evals/RESULTS.md) before a release. Ask someone who has not
   read your description to write `evals/heldout-v3/<name>.json`, `evals/heldout-v2/<name>.json` and
   `evals/heldout/<name>.json` (five prompts each
   way, all different) from `skill.json` and the file list of `evals/workspace/` alone, and commit them before you
   tune the description; never edit them afterwards. The validator requires all three files and refuses a held-out prompt
   that is also in `evals/<name>.json` or in an older held-out set.
5. Open a pull request with one skill in it. CI runs the same checks. To change a skill later, bump its `version`
   and add a changelog entry in `skill.json`.

[docs/DESIGN.md](docs/DESIGN.md) explains the contract, and why each rule exists.

## AI-assisted contributions

AI tools are welcome here. This project was built with them too, and its README says how. The rules are the same
for every line, however it was written:

1. **Disclose it.** Say in the pull request which parts an AI tool generated or changed, and which tool you used.
2. **Understand every line you submit.** You should be able to explain any line in review without asking the tool.
   If you cannot, do not submit it.
3. **Own it.** You are responsible for the change: its correctness, its tests, and its licence. Do not submit code
   or text that an AI tool reproduced from a source you cannot license under this project's licence.
4. **Test it.** Every behaviour the change adds or alters is covered by a test or a demo in the pull request.

Pull requests that look generated and unreviewed (unrelated churn, invented APIs, tests that do not run) are closed
without detailed review.

## Reporting security problems

Do not open a public issue for a vulnerability. Follow [SECURITY.md](SECURITY.md).

## Licence

By contributing, you agree that your contribution is licensed under this repository's licence (see `LICENSE`).
