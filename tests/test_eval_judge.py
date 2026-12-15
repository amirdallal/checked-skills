"""The shell judge (tools/skillpack/shell_judge.py) and the run cache key: every example from the outside reviews of
the first measured version is here, so a later change to the judge has to keep them right."""
import re, sys, unittest

from helpers import TOOLS

sys.path.insert(0, str(TOOLS))
from skillpack import shell_judge, triggers  # noqa: E402


def verdict(command):
    j = triggers.Judge(["a"])
    j.feed({"type": "system", "subtype": "init", "skills": ["a"]})
    for name, inp in (("Bash", {"command": command}), ("Skill", {"skill": "a"})):
        v = j.feed({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}})
        if v:
            return v


# Each writes a file or runs another program, so it is acting, never looking.
ACTING = [
    "sort -oout in",                              # -o glued to its file name
    'sort -o"out;echo z" a.txt',                  # and a quote hiding a separator in it
    'sort -o"x;y" a.txt',
    "sort -ro out.txt a", "sort --out=out.txt a", "sort --compress-program=gzip a", 'sort "-o" out.txt a',
    "sort \\-o out.txt a", "sort -o* a",
    "file --compile -m magic", "file -C -m magic", "file -bC -m magic", "file --comp -m magic",
    "rg --pre ./pre.sh hello n.txt", "rg --pre=./pre.sh hello", "rg --pre-glob '*.gz' hello",
    "find . -fls out.txt", "find . -okdir rm {} ;", "find . -execdir rm {} +", "find . -fprint0 out",
    'find . "-exec" rm x', "find . -delete",
    "tree -o out.txt", "tree -R -H .",
    "git diff --out=patch.txt", "git log --ext=x", "git -c core.pager=sh log", "git diff --textconv",
    'echo "a;rm -rf x"', "ls 'a|b'", "cat 'x & y'", 'ls "unclosed', "ls -{o,}", "gci | where { $_ }",
    "ls ${HOME}", "ls $'\\x2do'",
    # Found by the review before the PR: an escaped quote hides an option, a parenthesis runs a command.
    'find . -not -name \\" -delete -not -name \\"', 'sort -t \\" -o out in -t \\"',
    "echo (New-Item proof.txt)", "ls (Remove-Item -Recurse src)", "echo @(Remove-Item x)", "ls $(rm x)",
    "rg --hostname-bin ./x.sh foo", "rg --hostname=./x.sh foo",
    # A review listed these as already acting: they must stay so.
    "tee out.txt", "ls >| out.txt", "dd if=a of=b", "sed -i s/a/b/ f", "python -c 'print(1)'", "ls | xargs rm",
    "env ls", "command ls", "sort -o out.txt a", "find . -exec rm {} ;", "git diff --output=patch.txt",
]
# Each only reads, so it is looking.
LOOKING = [
    "grep -o test file",                          # grep -o prints only the match; it writes nothing
    "grep -rn TODO src", "rg -o 'id' src", "rg --pretty hello", "sort -k2 -t, data.csv", "sort -u a | head",
    "file -b README.md", "find . -name '*.sql' -type f", "tree -L 2 -I node_modules", "git diff --exit-code",
    "git log --oneline -5", "git diff --no-ext-diff --stat", "ls -o", "cat a.txt | wc -l",
    'ls -la "C:/x" 2>/dev/null | head -80', "Get-ChildItem -Recurse | Select-Object -First 5",
    # A glob in an option's value, a brace bash leaves alone, and an exact name that is a prefix of an acting one.
    'grep -r --include="*.js" foo .', "grep --include=*.js -r foo .", "rg --glob=*.rs foo", "git show HEAD@{1}",
    "git diff --text",
    "git log -g HEAD@{2.days.ago}",
]


class ShellJudge(unittest.TestCase):
    def test_writes_and_programs_are_acting(self):
        for command in ACTING:
            with self.subTest(command):
                self.assertFalse(shell_judge.only_looks(command))
                self.assertEqual(verdict(command), {"outcome": "tool", "tool": "Bash"})

    def test_reads_are_looking(self):
        for command in LOOKING:
            with self.subTest(command):
                self.assertTrue(shell_judge.only_looks(command))
                self.assertEqual(verdict(command), {"outcome": "skill", "skill": "a", "after": ["Bash"]})


class CacheKey(unittest.TestCase):
    """A change to anything that can change a verdict changes the run key, so old runs go stale."""

    def key(self):
        return triggers.run_key("p", "m", "1.0", "c", 0, "w")

    def assertKeyMoves(self, module, name, value):
        before, old = self.key(), getattr(module, name)
        setattr(module, name, value)
        try:
            self.assertNotEqual(self.key(), before, f"{name} is not in the run key")
        finally:
            setattr(module, name, old)
        self.assertEqual(self.key(), before)

    def test_every_judging_input_is_in_the_key(self):
        j = shell_judge
        self.assertKeyMoves(j, "SHELLS", j.SHELLS - {"Bash"})
        self.assertKeyMoves(j, "LOOK_COMMANDS", j.LOOK_COMMANDS | {"tee"})
        self.assertKeyMoves(j, "LOOK_GIT", j.LOOK_GIT | {"commit"})
        self.assertKeyMoves(j, "ACTING_OPTIONS", {**j.ACTING_OPTIONS, "sort": {"long": ["output"]}})
        self.assertKeyMoves(j, "DISCARD", re.compile(j.DISCARD.pattern + "|x"))
        self.assertKeyMoves(j, "ACTS", re.compile(r">|`"))
        self.assertKeyMoves(j, "SEPARATORS", ["&&", ";"])
        self.assertKeyMoves(j, "QUOTED_ACTS", ";")
        self.assertKeyMoves(j, "UNQUOTED_ACTS", "")
        self.assertKeyMoves(j, "GLOB", "")
        self.assertKeyMoves(triggers, "INERT", triggers.INERT | {"Bash"})
        self.assertKeyMoves(triggers, "MAX_CALLS", 9)
        self.assertKeyMoves(triggers, "JUDGE_VERSION", 99)

    def test_the_shell_tools_change_the_verdict_and_the_key_together(self):
        # A review's case: without Bash among the shells, ls is a tool call, not a look.
        self.assertEqual(verdict("ls")["outcome"], "skill")
        before, old = self.key(), shell_judge.SHELLS
        shell_judge.SHELLS = {"PowerShell"}
        try:
            self.assertEqual(verdict("ls"), {"outcome": "tool", "tool": "Bash"})
            self.assertNotEqual(self.key(), before)
        finally:
            shell_judge.SHELLS = old


if __name__ == "__main__":
    unittest.main()
