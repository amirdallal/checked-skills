"""The two plugins submitted to a plugin directory hold none of the text it refuses.

The directory's policy check matches words in every file: any form of "install", download and shell commands, package
manager names, $VARIABLES, and the names of settings, credentials and agent files and of hooks. The rules below are our
own reading of what it says, not its scanner: green here does not promise a pass there.

The scan reads plugins/, which build_catalog.py --check keeps equal to its sources. To fix a red line, name the
capability instead of the command in skills/, shared/ or tools/skillpack/plugin_dirs.py, then rebuild. If a reader would
lose something, keep the words and add them to KEPT with the reason. The other plugins are not submitted, so not scanned.
"""
import re, unittest

from helpers import REPO

SUBMITTED = ("plugins/checked-skills-career", "plugins/checked-skills-webaudit")
BINARY = {".png"}

# (what it is, pattern, flags). Tool names match in any case, because the directory matches words, not commands.
RULES = [(what, re.compile(pattern, flags)) for what, pattern, flags in (
    # Any form of the word, in any sentence: the directory refused a file for "installed" in plain prose.
    ("install", r"\w*install\w*", re.I),
    ("plugin command", r"/plugin\b|\bplugin marketplace\b|\bmarketplace add\b|\bskills add\b", re.I),
    ("package manager", r"\b(?:npm|npx|pnpm|yarn|bunx?|pip3?|pipx|pip-audit|uvx?|poetry|brew|homebrew|apt|apt-get|winget"
                        r"|choco|cargo|rubygems|composer)\b|\b(?:gem|bundle) (?:install|audit|exec|add)\b", re.I),
    ("download or shell command", r"\b(?:curl|wget|git|gh|rg|ripgrep|grep|xargs|openssl|ssh|sudo|chmod|bash|zsh|powershell"
                                  r"|docker|tsc)\b|\b(?:python3?|node|sh) (?:-[a-z]|(?!\d)[\w./-]+\.\w+\b)"
                                  r"|\bclaude (?:-[a-z-]|mcp\b|plugin (?:install|marketplace|validate|eval)\b)"
                                  r"|(?-i:\| *(?:sort|head|tail|sh|wc)\b)", re.I),
    ("command option", r"(?<![\w(-])--[a-z][a-z-]+", 0),
    ("variable", r"\$\{?[A-Za-z_]|%[A-Z_]{2,}%|\b[A-Z][A-Z_]{2,}=\w", 0),
    ("settings or credentials file", r"(?<!\w)\.(?:env|mcp\.json|npmrc|netrc|pypirc|aws/|ssh/|claude/)|\bpackage\.json\b|\b(?:settings|credentials|hooks)"
                                     r"(?:\.local)?\.json\b|\b[\w-]*config\.(?:json|js|ts|php|ya?ml|toml)\b", re.I),
    ("agent file or start of another agent", r"\b(?:CLAUDE|AGENTS|GEMINI)(?:\.local)?\.md\b|\.cursorrules\b|\bsub-?agents?\b",
     re.I),
    ("hook name", r"\b(?:Session(?:Start|End)|(?:Pre|Post)ToolUse|UserPromptSubmit|Subagent(?:Start|Stop)|PreCompact)\b", 0),
    ("character code", r"&#x?\w+;|&(?:amp|lt|gt|quot|apos|nbsp);", re.I),
    ("code that looks like an address", r"\b(?:window|document|location)\.\w+|\b\w+\.\w+\.id\b", 0),
    ("link that is not [text](target)", r"\]\[|<https?:", 0),
)]

# Text kept on purpose: (path, the exact words, reason). An entry quiets this test, not the directory, so use one only
# where a reader would lose something. It covers those words once, in that file: any other refused text still fails,
# even on the same line, and so does an entry that matches nothing.
KEPT = [
    ("plugins/checked-skills-webaudit/skills/webaudit/SKILL.md",
     "Load this skill first, before reading the code, running commands or answering. It runs the installed webaudit "
     "audits (security, performance,",
     "the published load rates in evals/RESULTS.md were measured with exactly this description"),
]


def scan(text):
    """[(line number, what, the matched text)] for every refused text."""
    return [(n, what, m.group(0)) for n, line in enumerate(text.splitlines(), 1) for what, rx in RULES
            for m in rx.finditer(line)]


def without_kept(rel, text):
    """The text with each kept passage of this file taken out once. The words hold no line break, so lines keep
    their numbers."""
    for path, words, _ in KEPT:
        if path == rel:
            text = text.replace(words, "", 1)
    return text


class SubmittedPlugins(unittest.TestCase):
    def test_no_file_holds_refused_text(self):
        problems = []
        for folder in SUBMITTED:
            files = [p for p in sorted((REPO / folder).rglob("*")) if p.is_file() and p.suffix not in BINARY]
            self.assertGreater(len(files), 5, f"{folder} is missing or almost empty: nothing was checked")
            for p in files:
                rel = p.relative_to(REPO).as_posix()
                problems += [f"{rel}:{n}: {what}: {found!r}"
                             for n, what, found in scan(without_kept(rel, p.read_text(encoding="utf-8")))]
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_each_kept_passage_is_needed_and_covers_one_place(self):
        for rel, words, reason in KEPT:
            with self.subTest(path=rel):
                text = (REPO / rel).read_text(encoding="utf-8")
                self.assertTrue(reason)
                self.assertEqual(text.count(words), 1, "the kept words are gone or repeated: fix the entry")
                self.assertTrue(scan(words), "nothing in the kept words is refused: remove the entry")
                lines = text.splitlines()
                at = next(i for i, line in enumerate(lines) if words in line)
                again = [lines[:at] + [lines[at] + " installed"] + lines[at + 1:],  # the same line
                         lines + ["the audits it finds installed"], lines + [words]]
                for changed in again:
                    self.assertEqual([hit[1] for hit in scan(without_kept(rel, "\n".join(changed)))], ["install"])
                self.assertNotEqual(scan(without_kept("plugins/other/SKILL.md", words)), [], "kept in one file only")


class Rules(unittest.TestCase):
    """Each rule catches what it is for, and leaves the wording the skills use instead."""

    REFUSED = {
        "install": ["## Install", "give the install command", "Ask before installing anything.", "if it is already installed",
                    "Installs a tool", "the installation", "uninstall it", "the runner's no-install mode"],
        "plugin command": ["/plugin add career", "claude plugin marketplace add a/b", "skills add a/b"],
        "package manager": ["npx skills add a/b", "| npm test | 0 |", "`pip-audit`", "`bundle audit`", "`uvx`"],
        "download or shell command": ["`curl -sI <url>`", "`git log -p`", "`rg -n x`", "python tools/build_catalog.py",
                                      "`openssl s_client`", "claude mcp list", "files | sort -rn"],
        "command option": ["`lint --fix`"],
        "variable": ["send $TOKEN", "${user_config.name}", "`ANALYZE=true` builds"],
        "settings or credentials file": ["read .mcp.json", "the .env file", "`tsconfig.json`", "`wp-config.php`",
                                         "settings.local.json"],
        "agent file or start of another agent": ["CLAUDE.md", "run it in a subagent"],
        "hook name": ["on SessionStart"],
        "character code": ["it&#39;s"],
        "code that looks like an address": ["window.top", "findById(req.params.id)"],
        "link that is not [text](target)": ["[page][1]", "<https://example.com>"],
    }
    FINE = ["Ask before adding or downloading any tool.", "Request only the response headers of a hashed static asset.",
            "the project's own type checker, if it is already present", "<!-- GENERATED from pack.json. -->",
            "Example env files contain placeholders only.", "the payment webhook trusts any caller",
            "[the pack's page](https://github.com/amirdallal/checked-skills)", "bundles, variants and a digital product",
            "| Head of Marketing | 2019 |", "Python 3.12 and Node 20.11", "a Claude plugin", "`var(--brand-color)`",
            "a browser the agent can drive", "`app/**/route.ts`", "| P0 | Critical |", "`NEXT_PUBLIC_*`"]

    def test_each_rule_catches_its_samples(self):
        self.assertEqual(set(self.REFUSED), {what for what, _ in RULES}, "every rule needs a sample")
        for what, samples in self.REFUSED.items():
            for s in samples:
                with self.subTest(rule=what, sample=s):
                    self.assertIn(what, {hit[1] for hit in scan(s)})

    def test_capability_wording_passes(self):
        for s in self.FINE:
            with self.subTest(sample=s):
                self.assertEqual(scan(s), [])


if __name__ == "__main__":
    unittest.main()
