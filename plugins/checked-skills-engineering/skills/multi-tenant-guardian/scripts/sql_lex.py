"""Just enough SQL lexing for the pre-scan: comments, strings, dollar quotes, DO blocks, statements. Stdlib only."""
import re

NAME = r"((?:\"[^\"]+\"|\w+)(?:\.(?:\"[^\"]+\"|\w+))?)"


def _blank(s):
    return re.sub(r"[^\n]", " ", s if isinstance(s, str) else s.group(0))


def unclosed(sql):
    """(line, what) for the first string, quoted name, comment or dollar quote that never closes; None if all close.

    lex() reads such a file to its end as one literal, so nothing after that line is seen: a scanner must say so
    rather than report the file clean.
    """
    problems = []
    lex(sql, problems)
    return problems[0] if problems else None


def _do_keyword(out, after):
    """The `DO [LANGUAGE x]` that opens the statement out ends in, as a match on out; None when it is not a DO, or
    when the block is in a language other than PL/pgSQL (`after` is the SQL after the body, where LANGUAGE x may
    also be written): a plv8 or plpython body is not SQL, so it is blanked like any other quoted body."""
    tail = out.rsplit(";", 1)[-1]
    do = re.search(r"\bdo(\s+language\s+'?(\w+)'?)?\s*$", tail, re.I)
    if not do or tail[:do.start()].strip():
        return None
    lang = do.group(2) or (m.group(1) if (m := re.match(r"\s*language\s+'?(\w+)", after, re.I)) else "plpgsql")
    return do if lang.lower() == "plpgsql" else None


def _do_body(body, problems, line):
    """A DO body lexed as SQL, its PL/pgSQL BEGIN and END blanked. A literal that never closes inside it is
    appended to problems at its line in the file (the body starts on line `line`)."""
    inner = [] if problems is not None else None
    body = re.sub(r"^\s*(declare\b.*?)?\bbegin\b", _blank, lex(body, inner), count=1, flags=re.I | re.S)
    body = re.sub(r"\bend\s*;?\s*$", _blank, body, flags=re.I)
    for n, what in inner or ():
        problems.append((line + n - 1, f"{what} inside a DO block"))
    return body


def lex(sql, problems=None):
    """Blank out comments and string literals, keep DO-block bodies as SQL, blank other dollar-quoted bodies.

    Newlines are kept so line numbers survive. One left-to-right pass, so a $$ inside a comment or a -- inside a
    string is read correctly. PL/pgSQL control words around a DO body are blanked; the statements inside stay, both
    for DO $$ ... $$, DO '...' and DO E'...' (a string body, unescaped first); a DO in another language (plv8,
    plpython) is blanked, since its body is not SQL. A $ inside a name (a$b) is
    part of the name, as in Postgres, never the start of a dollar quote. Quoted names ("it's") are kept as written.
    If problems is a list, each literal that never closes, here or inside a DO body, is appended as (line, what).
    """
    out, i, n = "", 0, len(sql)

    def open_to_end(what):
        if problems is not None:
            problems.append((sql.count("\n", 0, i) + 1, what))

    while i < n:
        two = sql[i:i + 2]
        if two == "--":
            j = sql.find("\n", i)
            j = n if j < 0 else j
            out += _blank(sql[i:j]); i = j
        elif two == "/*":  # block comments nest in Postgres
            j, depth = i + 2, 1
            while j < n and depth:
                depth += (sql[j:j + 2] == "/*") - (sql[j:j + 2] == "*/")
                j += 2 if sql[j:j + 2] in ("/*", "*/") else 1
            if depth:
                open_to_end("block comment")
            out += _blank(sql[i:j]); i = j
        elif sql[i] == '"':  # quoted name: kept as written, so a ' inside it does not open a string
            j = i + 1
            while j < n and not (sql[j] == '"' and sql[j + 1:j + 2] != '"'):
                j += 2 if sql[j:j + 2] == '""' else 1
            if j >= n:
                open_to_end("quoted name")
            out += sql[i:j + 1]; i = j + 1
        elif sql[i] in "eE" and sql[i + 1:i + 2] == "'" and not re.match(r"\w", sql[i - 1:i] or " "):
            j = i + 2  # E'...' escape string: a backslash escapes the next character
            while j < n:
                if sql[j] == "\\" or sql[j:j + 2] == "''":
                    j += 2
                elif sql[j] == "'":
                    break
                else:
                    j += 1
            if j >= n:
                open_to_end("E'...' string")
            lit = sql[i + 2:j]
            if j < n and (do := _do_keyword(out, sql[j + 1:])):  # DO E'...': unescape it, then read it as the body
                out = out[:len(out) - len(do.group(0))] + _blank(do.group(0))
                raw = re.sub(r"\\(.)|''", lambda m: "'" if m.group(1) is None else m.group(1), lit, flags=re.S)
                body = _do_body(raw, problems, sql.count("\n", 0, i) + 1)
                out += "  " + body + ";" + " " * (len(lit) - len(body))
            else:
                out += " '" + (lit if re.fullmatch(r"[\w.:-]{0,20}", lit) else _blank(lit)) + "'"
            i = j + 1
        elif sql[i] == "'":
            j = i + 1
            while j < n and not (sql[j] == "'" and sql[j + 1:j + 2] != "'"):
                j += 2 if sql[j:j + 2] == "''" else 1
            if j >= n:
                open_to_end("string")
            lit = sql[i + 1:j]  # short setting values ('3s', '0', '15min') stay readable; anything else is blanked
            if j < n and (do := _do_keyword(out, sql[j + 1:])):  # DO '...': the string is the block's body, its '' a quote
                out = out[:len(out) - len(do.group(0))] + _blank(do.group(0))
                body = _do_body(lit.replace("''", "'"), problems, sql.count("\n", 0, i) + 1)
                out += " " + body + ";" + " " * (len(lit) - len(body))  # same length, so offsets survive
            else:
                out += "'" + (lit if re.fullmatch(r"[\w.:-]{0,20}", lit) else _blank(lit)) + "'"
            i = j + 1
        elif sql[i] == "$" and not re.match(r"[\w$]", sql[i - 1:i]) and (m := re.match(r"\$([A-Za-z_]\w*)?\$",
                                                                                         sql[i:])):
            tag = m.group(0)
            j = sql.find(tag, i + len(tag))
            if j < 0:
                open_to_end("dollar-quoted body")
            j = n if j < 0 else j
            body, end = sql[i + len(tag):j], min(n, j + len(tag))
            if do := _do_keyword(out, sql[end:]):
                out = out[:len(out) - len(do.group(0))] + _blank(do.group(0))
                body = _do_body(body, problems, sql.count("\n", 0, i + len(tag)) + 1)
                out += " " * len(tag) + body + ";" + " " * (len(tag) - 1)
            else:
                out += _blank(sql[i:end])
            i = end
        else:
            out += sql[i]; i += 1
    return out


def statements(sql):
    """Yield (line number, statement text) for each ;-terminated statement of already-lexed SQL."""
    line, start, buf = 1, 1, []
    for ch in sql:
        if not buf and ch.isspace():
            line += ch == "\n"
            continue
        if not buf:
            start = line
        if ch == ";":
            if "".join(buf).strip():
                yield start, "".join(buf)
            buf = []
        else:
            buf.append(ch)
        line += ch == "\n"
    if "".join(buf).strip():
        yield start, "".join(buf)


def bare(name):
    """Table name without schema or quotes, lower case."""
    return name.replace('"', "").split(".")[-1].lower() if name else None


def fq(name, schema="public"):
    """schema.table, lower case, unquoted; an unqualified name is taken to be in the default schema."""
    parts = name.replace('"', "").lower().split(".")
    return ".".join(parts) if len(parts) > 1 else f"{schema}.{parts[0]}"


def paren(s, start):
    """The text inside the balanced parentheses that open at or after s[start]; '' if there are none."""
    i = s.find("(", start)
    if i < 0:
        return ""
    depth = 0
    for j in range(i, len(s)):
        depth += (s[j] == "(") - (s[j] == ")")
        if depth == 0:
            return s[i + 1:j]
    return s[i + 1:]


def clauses(s):
    """Split the actions of an ALTER TABLE at top-level commas; [] for any other statement."""
    m = re.match(r"alter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?" + NAME + r"\s*(.*)", s, re.I | re.S)
    if not m:
        return []
    parts, depth, buf = [], 0, []
    for ch in m.group(2):
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append("".join(buf).strip()); buf = []
        else:
            buf.append(ch)
    return parts + ["".join(buf).strip()]
