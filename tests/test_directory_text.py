"""The two plugins submitted to a plugin directory hold none of the text we keep out of them as a caution.

That is install steps, download and shell commands, package manager names, $VARIABLES, and the names of settings,
credentials and agent files and of hooks. The directory names the file it refuses and a short label, not the text, so
these rules are our own guess at what to avoid, not its scanner: webaudit 1.0.4 passed them all and was still refused.

The lesson from that, which no rule here can check: a skill must not tell a reader where to get a missing skill or
plugin. webaudit 1.0.5 was accepted once its step about missing members stopped doing so (docs/PLUGIN-DIRECTORY.md).

The scan reads plugins/, which build_catalog.py --check keeps equal to its sources. To fix a red line, name the
capability instead of the command in skills/, shared/ or tools/skillpack/plugin_dirs.py, then rebuild. There are no
exceptions. The other plugins are not submitted, so not scanned.
"""
import re, unittest

from helpers import REPO

SUBMITTED = ("plugins/checked-skills-career", "plugins/checked-skills-webaudit")
BINARY = {".png"}

# (what it is, pattern, flags). Tool names match in any case and in plain prose, to be on the careful side.
RULES = [(what, re.compile(pattern, flags)) for what, pattern, flags in (
    # Steps and commands, not the word in a plain sentence: removing the word did not get webaudit accepted.
    ("install step", r"^#+ .*\binstall(?:ation|ing)?\b|\binstall(?:ation)? (?:commands?|steps?|instructions)\b"
                     r"|\bplugin install\b|^\s*(?:(?:\d+[.)]|[-*])\s+)?\**(?:re)?install\b|\bto (?:re)?install\b", re.I),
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


def scan(text):
    """[(line number, what, the matched text)] for every refused text."""
    return [(n, what, m.group(0)) for n, line in enumerate(text.splitlines(), 1) for what, rx in RULES
            for m in rx.finditer(line)]


class SubmittedPlugins(unittest.TestCase):
    def test_no_file_holds_refused_text(self):
        problems = []
        for folder in SUBMITTED:
            files = [p for p in sorted((REPO / folder).rglob("*")) if p.is_file() and p.suffix not in BINARY]
            self.assertGreater(len(files), 5, f"{folder} is missing or almost empty: nothing was checked")
            for p in files:
                rel = p.relative_to(REPO).as_posix()
                problems += [f"{rel}:{n}: {what}: {found!r}"
                             for n, what, found in scan(p.read_text(encoding="utf-8"))]
        self.assertEqual(problems, [], "\n" + "\n".join(problems))


class Rules(unittest.TestCase):
    """Each rule catches what it is for, and leaves the wording the skills use instead."""

    REFUSED = {
        "install step": ["## Install", "### Installation", "## How to install it", "give the install command",
                         "Install steps:", "the installation instructions", "claude plugin install career",
                         "1. Install the plugin", "- Reinstall the audit", "**Install**", "To install it, run:"],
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
    FINE = ["Ask before adding or downloading any tool.", "It runs the installed webaudit audits (security, load).",
            "Ask before installing anything.", "Request only the response headers of a hashed static asset.",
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
