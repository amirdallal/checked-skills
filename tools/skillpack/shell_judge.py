"""Is a shell command only looking at the project? triggers.Judge lets such a call through before it decides.

Conservative by design. A command counts as looking only when every part of it is a listing or reading command from
LOOK_COMMANDS, used without an option that writes a file or runs another program (ACTING_OPTIONS, per command, since
the same flag means different things to different programs). Anything the parser cannot read with certainty counts
as acting: a separator inside quotes, an unclosed quote, a substitution, a brace, a writing redirection, or an
option word that a glob could expand. Every table and pattern that decides a verdict is data in this file, and
rules() returns all of it for the run cache key, so a change to any of them makes old runs stale.
"""
import re, shlex

SHELLS = {"Bash", "PowerShell"}
# A part of a command looks when its first word is one of these (ls -la && find . -name x | head).
LOOK_COMMANDS = {"ls", "dir", "pwd", "find", "tree", "cat", "head", "tail", "wc", "file", "stat", "echo", "type",
                 "get-childitem", "gci", "get-content", "get-location", "test-path", "select-object", "sort", "grep",
                 "rg", "where", "which", "cd"}
# git subcommands that only read the repository (git status 2>&1 | head is looking for the repo, not acting).
LOOK_GIT = {"status", "log", "diff", "show", "rev-parse", "ls-files"}
# Options that make a look command write a file or run a program. "short": letters that act anywhere in a cluster of
# short options (-o, -ro, -oFILE). "long": option names that act, matched by any prefix, because getopt_long and git
# accept an unambiguous abbreviation (--out=f is --output=f). "words": single-dash words, matched by prefix (find's
# -exec also covers -execdir; -fprint covers -fprint0 and -fprintf).
ACTING_OPTIONS = {
    "sort": {"short": "o", "long": ["compress-program", "output"]},
    "file": {"short": "C", "long": ["compile"]},
    "rg": {"long": ["hostname-bin", "pre", "pre-glob"]},  # --hostname-bin runs a program (ripgrep 14+)
    "tree": {"short": "Ro", "long": ["output"]},  # -o FILE writes; -R (with -H) writes an index page in every folder
    "find": {"words": ["-delete", "-exec", "-fls", "-fprint", "-ok"]},
    # "exact": read-only options that are also a prefix of an acting one; an exact name wins over an abbreviation.
    "git": {"long": ["exec", "ext-diff", "output", "textconv"], "exact": ["text"]},
}
# Redirections that discard output or merge stderr into stdout write no file: 2>/dev/null, 2>&1, &>/dev/null and
# PowerShell's 2>$null. Each must end the word, so '> /dev/null.bak' still writes. ('>nul' is a real file off Windows.)
DISCARD = re.compile(r"(?:[12]|&)?>\s*(?:/dev/null|\$null|&[12])(?=\s|$|[|;&)])", re.I)
# Anywhere in what is left, quoted or not: a redirection that writes, process or command substitution, backticks
# (PowerShell's escape too), ${...} and $'...' expansion, which can turn into an option or a separator, and a
# backslash before a quote, which bash reads as a plain character (find . -name \" -delete \" deletes).
ACTS = re.compile(r">|<\(|`|\$\(|\$\{|\$'|\\['\"]")
# What splits a command into parts, outside quotes; two-character separators first.
SEPARATORS = ["&&", "||", ";", "|", "&", "\n"]
# Inside quotes, a separator character hides a part from the split: the command is ambiguous, so it acts.
QUOTED_ACTS = ";|&\n"
# Outside quotes: a brace is brace expansion (-{o,} is -o) or a PowerShell script block, and a parenthesis is a
# subshell or a PowerShell subexpression (echo (Remove-Item x)): ambiguous, so it acts. LITERAL_BRACE is the
# exception, a brace bash leaves as it is because it holds no comma, no '..' and no space (git show HEAD@{1}).
UNQUOTED_ACTS = "{}()"
LITERAL_BRACE = re.compile(r"\{(?![^}]*\.\.)[^{}\s,]*\}")
# An option name (before any '=') holding one of these may expand, as a glob, to a file named like an acting option of
# a program that has one.
GLOB = "*?["


def rules():
    """Everything above, for triggers.run_key."""
    return [sorted(SHELLS), sorted(LOOK_COMMANDS), sorted(LOOK_GIT),
            sorted((k, sorted((o, sorted(v) if isinstance(v, list) else v) for o, v in r.items()))
                   for k, r in ACTING_OPTIONS.items()),
            DISCARD.pattern, ACTS.pattern, SEPARATORS, QUOTED_ACTS, UNQUOTED_ACTS, LITERAL_BRACE.pattern, GLOB]


def parts(command):
    """Split on separators outside quotes. None when the split is uncertain (see QUOTED_ACTS, UNQUOTED_ACTS) or a
    quote never closes. A backslash is not taken as an escape: bash and PowerShell disagree on it. Reading it
    literally can make a separator count where the shell would not, which errs toward acting; a backslash before a
    quote, which would hide words from this split, has already made the command act (see ACTS)."""
    out, cur, quote, i = [], [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            if c == quote:
                quote = None
            elif c in QUOTED_ACTS:
                return None
            cur.append(c)
            i += 1
            continue
        if c in "'\"":
            quote = c
        elif c == "{" and (m := LITERAL_BRACE.match(command, i)):
            cur.append(m.group())
            i = m.end()
            continue
        elif c in UNQUOTED_ACTS:
            return None
        sep = next((s for s in SEPARATORS if command.startswith(s, i)), None)
        if sep:
            out.append("".join(cur))
            cur, i = [], i + len(sep)
            continue
        cur.append(c)
        i += 1
    if quote:
        return None
    out.append("".join(cur))
    return [p.strip() for p in out if p.strip()]


def words(part):
    """The words the program receives, quotes removed (sort "-o" x is sort -o x). None when they cannot be read."""
    lex = shlex.shlex(part, posix=True)
    lex.whitespace_split, lex.escape, lex.commenters = True, "", ""
    try:
        return [w.replace("\\", "") for w in lex]  # bash drops the backslash in \-o: so does the check
    except ValueError:
        return None


def acts(program, word):
    """True when this word, an argument of a look command, makes it write a file or run a program."""
    rule = ACTING_OPTIONS.get(program)
    if not rule or not word.startswith("-") or word == "-":
        return False
    if any(ch in word.split("=", 1)[0] for ch in GLOB):
        return True
    if word.startswith("--"):
        name = word[2:].split("=", 1)[0]
        if name in rule.get("exact", ()):
            return False
        return bool(name) and any(full.startswith(name) for full in rule.get("long", ()))
    if any(word.startswith(w) for w in rule.get("words", ())):
        return True
    return any(ch in word[1:] for ch in rule.get("short", ""))


def looks(part):
    w = words(part)
    if not w:
        return False
    first = w[0].lower()
    if first == "git":
        if len(w) < 2 or w[1].lower() not in LOOK_GIT:
            return False
        args = w[2:]
    elif first in LOOK_COMMANDS:
        args = w[1:]
    else:
        return False
    return not any(acts(first, a) for a in args)


def only_looks(command):
    """True when a shell command only lists or reads files: that is looking at the project, not acting."""
    command = DISCARD.sub(" ", command or "")
    if ACTS.search(command):
        return False
    split = parts(command)
    return bool(split) and all(looks(p) for p in split)
