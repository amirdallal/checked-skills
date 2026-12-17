#!/usr/bin/env python3
"""Pre-scan Postgres SQL (migrations, schema dumps) for row-level security gaps on tenant-scoped tables.

  python scripts/rls_scan.py schema.sql [more.sql ...] [--tenant-column tenant_id] [--app-is-owner] [--json]

A table is tenant-scoped when it has the tenant column (default: tenant_id; pass yours, e.g. org_id). Files are read
together and in order, so pass the whole schema when you can: a table created in one file may get its policies in
another. Prints one line per candidate finding: file:line  RULE  message. Exit 0 when nothing is flagged, 1 when
something is, 2 on a usage error or when a string, quoted name, comment or dollar quote never closes (nothing after
it could be read; said on stderr, in --json mode too). Text only: it cannot see live grants, roles, what the app connects as, or SQL built
at run time (EXECUTE of a string). A clean run is not a proof. Rule ids match references/postgres-rls.md.
Standard library only.
"""
import argparse, json, re, sys
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the installed skill
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sql_lex import NAME, clauses, fq, lex, paren, statements, unclosed  # noqa: E402

# The identity or tenant value itself tested for NULL: auth.uid() IS NULL, current_setting('x', true) IS NULL,
# (auth.jwt() ->> 'tenant_id') IS NULL, with optional casts and parentheses.
CLAIM_IS_NULL = (r"(auth\.(uid|jwt|role)\s*\(\s*\)(\s*->>?\s*'[^']*')*|current_setting\s*\([^()]*\))"
                 r"\s*\)?\s*(::\s*\w+\s*)?\)?\s*is\s+null\b")
WRITE_CMDS = ("all", "insert", "update")


def trivial(expr, col):
    """True when an expression admits every row: true, 1 = 1, x = x, col IS NOT NULL, ... OR true."""
    e = re.sub(r"\s+", " ", expr.strip())
    while e.startswith("(") and paren(e, 0) == e[1:-1]:
        e = e[1:-1].strip()
    return bool(re.fullmatch(r"true|1 ?= ?1|'?(\w+)'? ?= ?'?\1'?|\w+\.?\w* is not null", e)
                or re.search(r"\bor (true|1 ?= ?1)\b", e)
                or re.fullmatch(r"(\w+\.)?" + re.escape(col) + r" ?= ?(\w+\.)?" + re.escape(col), e))


def unwrapped_calls(expr):
    """Positions of claim calls not inside a (SELECT ...) subquery, so evaluated once per row."""
    out, stack = [], []
    for i, ch in enumerate(expr):
        if ch == "(":
            stack.append(bool(re.match(r"\(\s*select\b", expr[i:])))
        elif ch == ")" and stack:
            stack.pop()
        elif re.match(r"\b(auth\.(uid|jwt)|current_setting)\s*\(", expr[i:]) and (i == 0 or not re.match(r"[\w.]", expr[i - 1])):
            if not any(stack):
                out.append(i)
    return out


def parse_policy(s):
    """(name, table, command, permissive, roles text, using, check) of a CREATE POLICY, or None."""
    m = re.match(r"create\s+policy\s+(\"[^\"]+\"|\w+)\s+on\s+" + NAME + r"\s*(.*)", s, re.I | re.S)
    if not m:
        return None
    rest, low = m.group(3), m.group(3).lower()
    head = re.split(r"\b(using|with\s+check)\s*\(", low)[0]
    cmd = re.search(r"\bfor\s+(all|select|insert|update|delete)\b", head)
    roles = re.search(r"\bto\s+(.+)$", head)
    u, c = re.search(r"\busing\s*\(", low), re.search(r"\bwith\s+check\s*\(", low)
    return (m.group(1), fq(m.group(2)), cmd.group(1) if cmd else "all", "as restrictive" not in head,
            roles.group(1).strip() if roles else "", paren(low, u.start()) if u else None,
            paren(low, c.start()) if c else None)


def scan(files, col, app_is_owner=False):
    """files: list of (path, text), read in order. Returns sorted [(path, line, rule, message)]."""
    tenant, rls, forced, policies, views, out = {}, {}, set(), {}, set(), set()
    add = lambda p, n, r, msg: out.add((p, n, r, msg))
    has_col = lambda text: re.search(r"(^|[(,\s])\"?" + re.escape(col) + r"\"?\s+\w", text, re.I)
    for p, text in files:
        for m in re.finditer(r"create\s+(?:or\s+replace\s+)?function\b.*?(\$\w*\$)(.*?)\1", text, re.I | re.S):
            if re.search(r"user_metadata|raw_user_meta_data", m.group(2), re.I):
                add(p, text[:m.start()].count("\n") + 1, "TG03", "function reads user_metadata, which the signed-in "
                    "user can edit; if a policy calls it, anyone can claim any tenant")
        for n, raw in statements(lex(text)):
            s = " ".join(raw.split())
            low = s.lower()
            m = re.match(r"create\s+(?:(?:global\s+|local\s+)?(?:temp|temporary|unlogged)\s+)?table\s+(?:if\s+not\s+exists\s+)?"
                         + NAME + r"\s*(.*)", s, re.I | re.S)
            if m:
                name, body = fq(m.group(1)), m.group(2)
                like = re.search(r"\(\s*like\s+" + NAME, body, re.I) or re.match(r"partition\s+of\s+" + NAME, body, re.I)
                if has_col(paren(body, 0)) or (like and fq(like.group(1)) in tenant) or \
                        (re.match(r"as\b", body, re.I) and (re.search(r"\b" + re.escape(col) + r"\b", body, re.I) or any(
                            fq(x.group(2)) in tenant for x in re.finditer(r"\b(from|join)\s+" + NAME, body, re.I)))):
                    tenant[name] = (p, n)
            for c in clauses(s):
                t = fq(re.match(r"alter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?" + NAME, s, re.I).group(1))
                cl = c.lower()
                if re.match(r"add\s+(column\s+)?(if\s+not\s+exists\s+)?\"?" + re.escape(col.lower()) + r"\b", cl):
                    tenant.setdefault(t, (p, n))
                if re.match(r"enable\s+row\s+level\s+security", cl):
                    rls[t] = True
                elif re.match(r"disable\s+row\s+level\s+security", cl):
                    rls[t] = (p, n)
                elif re.match(r"force\s+row\s+level\s+security", cl):
                    forced.add(t)
            m = re.match(r"drop\s+policy\s+(?:if\s+exists\s+)?(\"[^\"]+\"|\w+)\s+on\s+" + NAME, s, re.I)
            if m:
                policies.get(fq(m.group(2)), {}).pop(m.group(1).lower(), None)
            pol = parse_policy(s)
            if pol:
                policies.setdefault(pol[1], {})[pol[0].lower()] = (p, n, pol)
            m = re.match(r"create\s+(or\s+replace\s+)?(materialized\s+)?view\s+" + NAME, s, re.I)
            if m:
                sources = {fq(x.group(2)) for x in re.finditer(r"\b(from|join)\s+" + NAME, s, re.I)}
                if sources & (set(tenant) | views):
                    views.add(fq(m.group(3)))
                    invoker = re.search(r"security_invoker\s*(=\s*(true|on|1)\b|[,)])", low)
                    if m.group(2) or not invoker:
                        add(p, n, "TG10", f"view {fq(m.group(3))} reads tenant data and runs as its owner, so it skips "
                            "the caller's row-level security (Postgres 15+: WITH (security_invoker = true); a "
                            "materialized view never applies it)")
            if re.match(r"create\s+(or\s+replace\s+)?function", low) and "security definer" in low and \
                    not re.search(r"set\s+search_path", low):
                add(p, n, "TG11", "SECURITY DEFINER function without SET search_path: it runs with its owner's rights, "
                    "and a caller who controls the search path can make it run their own objects")
            m = re.match(r"grant\s+.*?\bon\s+(.*?)\s+to\s+(.*)$", low)
            if m and re.search(r"\b(public|anon)\b", m.group(2)):
                on = m.group(1)
                sch = re.match(r"all\s+tables\s+in\s+schema\s+(.*)", on)
                hit = [t for t in tenant if sch and t.split(".")[0] in re.split(r"\s*,\s*", sch.group(1))] if sch else \
                    [fq(x) for x in re.split(r"\s*,\s*", re.sub(r"^table\s+", "", on)) if fq(x) in tenant]
                if hit:
                    add(p, n, "TG12", f"grant on tenant table(s) {', '.join(sorted(hit))} to PUBLIC or an anonymous "
                        "role: safe only if row-level security is on and its policies exclude that role")
    for t, (p, n) in tenant.items():
        if rls.get(t) is not True:
            how = f" (disabled at {rls[t][0]}:{rls[t][1]})" if isinstance(rls.get(t), tuple) else ""
            add(p, n, "TG01", f"table {t} has {col} but row-level security is not enabled{how}: every role with a grant "
                "reads and writes every tenant's rows (ignore only if isolation is enforced in the app; say where)")
        elif not policies.get(t):
            add(p, n, "TG02", f"table {t} has row-level security enabled but no policy: every non-owner role sees no "
                "rows (fine only if the policies live in a file not given)")
        elif app_is_owner and t not in forced:
            add(p, n, "TG13", f"table {t} has row-level security but not FORCE ROW LEVEL SECURITY, and the app connects "
                "as the table owner, who skips every policy")
    for t, named in policies.items():
        for p, n, (name, _, cmd, permissive, roles, using, check) in named.values():
            exprs = " ".join(x for x in (using, check) if x)
            if re.search(r"user_metadata|raw_user_meta_data", exprs):
                add(p, n, "TG03", "policy reads user_metadata, which the signed-in user can edit: anyone can claim any "
                    "tenant; use server-controlled claims (app_metadata) or a membership table")
            if permissive and using is not None and trivial(using, col):
                add(p, n, "TG04", f"permissive policy whose USING admits every row on {t}: permissive policies are OR-ed, "
                    f"so this opens {cmd.upper()} on every row to its roles, whatever the other policies say")
            if cmd in WRITE_CMDS and permissive and ((check is not None and trivial(check, col))
                                                     or (cmd == "insert" and check is None)):
                add(p, n, "TG08", "write check admits any row: a user can insert rows into any tenant (and, where no "
                    "SELECT policy re-checks the new row, move rows there); pin it to the tenant like USING")
            if t in tenant and exprs and col.lower() not in exprs and not trivial(exprs, col):
                add(p, n, "TG05", f"policy on tenant table {t} never mentions {col}: confirm how it scopes rows to one "
                    "tenant (a helper function or a join is fine; say which)")
            if not roles:
                add(p, n, "TG06", "policy has no TO clause, so it applies to PUBLIC: every role, including anonymous "
                    "ones where the platform has them; name the roles")
            if (re.search(CLAIM_IS_NULL, exprs) and re.search(r"\bor\b", exprs)) or re.search(r"coalesce\s*\([^;]*\b" + re.escape(col.lower()) + r"\b",
                                                                    exprs):
                add(p, n, "TG07", "policy falls back when the identity or tenant setting is missing (IS NULL ... OR, or "
                    "coalesce with the row's own value): an anonymous call or a job that never set it can match every row")
            if any(unwrapped_calls(x) for x in (using, check) if x):
                add(p, n, "TG09", "per-row function call in a policy: wrap it as (select auth.uid()) or "
                    "(select current_setting(...)) so Postgres evaluates it once per query, not once per row")
    return sorted(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--tenant-column", default="tenant_id", help="the column that holds the tenant (default tenant_id)")
    ap.add_argument("--app-is-owner", action="store_true", help="the app connects as the role that owns the tables")
    ap.add_argument("--json", action="store_true", help="print findings as a JSON list")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"\w+", a.tenant_column):
        print("rls_scan: --tenant-column must be a plain column name", file=sys.stderr)
        return 2
    texts = []
    for f in a.files:
        if not f.is_file():
            print(f"rls_scan: no such file: {f}", file=sys.stderr)
            return 2
        texts.append((f.as_posix(), f.read_text(encoding="utf-8-sig")))
    found = [{"file": p, "line": n, "rule": r, "message": m}
             for p, n, r, m in scan(texts, a.tenant_column, a.app_is_owner)]
    unread = [f"{p}:{at[0]}: {at[1]} never closes, so nothing after this line was scanned; Postgres would reject "
              "the file. Fix it and scan again." for p, text in texts if (at := unclosed(text))]
    if a.json:
        print(json.dumps(found, indent=2))
    else:
        for x in found:
            print(f"{x['file']}:{x['line']}  {x['rule']}  {x['message']}")
        print(f"rls_scan: {len(found)} candidate finding(s) in {len(a.files)} file(s)")
    for u in unread:
        print(f"rls_scan: {u}", file=sys.stderr)
    return 2 if unread else 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
