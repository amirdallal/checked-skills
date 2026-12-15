#!/usr/bin/env python3
"""Pre-scan Postgres migration files for statements that lock, rewrite or break a running app.

  python scripts/scan_migration.py path/to/migration.sql [more.sql ...] [--json]

Prints one line per candidate finding: file:line  RULE  message. Exit 0 when nothing is flagged, 1 when something
is, 2 on a usage error or when a string or comment never closes (nothing after it could be read). This is a first pass, not a verdict and not a parser: it reads text, not your database, so it
cannot know table sizes, the Postgres version or whether your runner wraps the file in a transaction. It reads the
statements inside DO blocks, but not SQL built at run time (EXECUTE of a string) or function bodies. The rule ids
match the patterns in references/patterns.md, where each one is explained with its fix. Standard library only.
"""
import argparse, json, re, sys
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the installed skill
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sql_lex import NAME, bare, clauses, lex, statements, unclosed  # noqa: E402

VOLATILE = re.compile(r"\bdefault\s*\(?\s*(?:\w+\.)?(gen_random_uuid|uuid_generate_v[14]|uuidv[47]|random|"
                      r"clock_timestamp|timeofday|nextval)\s*\(", re.I)
OUTSIDE_TX_ONLY = re.compile(r"^(create\s+(unique\s+)?index|drop\s+index|reindex)\b.*\bconcurrently\b"
                             r"|^alter\s+table\b.*\bdetach\s+partition\b.*\bconcurrently\b", re.I)
LOCKING = re.compile(r"^(alter\s+table|create\s+(unique\s+)?index(?!\s+concurrently)|drop\s+(table|index(?!\s+concurrently)"
                     r"|view|materialized\s+view|schema)|truncate|(create|alter|drop)\s+policy|vacuum\s+full|cluster|"
                     r"reindex(?!.*\bconcurrently\b)|lock\b|create\s+(or\s+replace\s+)?(constraint\s+)?trigger|"
                     r"refresh\s+materialized\s+view(?!\s+concurrently))", re.I | re.S)
TARGETS = [r"alter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?" + NAME,
           r"create\s+(?:unique\s+)?index\s+(?:concurrently\s+)?(?:if\s+not\s+exists\s+)?(?:\S+\s+)?on\s+(?:only\s+)?" + NAME,
           r"(?:create|alter|drop)\s+policy\s+(?:if\s+exists\s+)?\S+\s+on\s+" + NAME,
           r"create\s+(?:or\s+replace\s+)?(?:constraint\s+)?trigger\s+\S+\s+.*?\bon\s+" + NAME,
           r"lock\s+(?:table\s+)?(?:only\s+)?" + NAME]


def target(s):
    """The table a statement locks, when it is one we can name."""
    for p in TARGETS:
        m = re.match(p, s, re.I | re.S)
        if m:
            return bare(m.group(1))
    return None


def check_clause(n, c, t, indexes, validated, add):
    """Rules that apply to one action of an ALTER TABLE on an existing table.

    validated: tables on which an earlier statement ran VALIDATE CONSTRAINT, so SET NOT NULL may already be proven.
    """
    cl = c.lower()
    is_add_col = re.match(r"add\s+(column\s+)?(?!constraint\b|check\b|foreign\b|unique\b|primary\b|exclude\b)", cl)
    if re.match(r"alter\s+(column\s+)?\S+\s+set\s+not\s+null", cl) and t not in validated:
        add(n, "MS04", "SET NOT NULL scans the whole table under an ACCESS EXCLUSIVE lock; prove it first with a "
            "validated CHECK (col IS NOT NULL) constraint")
    if is_add_col and (VOLATILE.search(c) or re.search(r"\s(big|small)?serial\b|generated\s+always\s+as\s*\(.*\)\s*stored"
                                                       r"|generated\s+(always|by\s+default)\s+as\s+identity", cl)):
        add(n, "MS05", "adding a column with a volatile default, serial, identity or stored generated column rewrites "
            "the whole table")
    if (re.match(r"add\s+(constraint\s+\S+\s+)?(check|foreign\s+key)\b", cl)
            or (is_add_col and re.search(r"\breferences\b", cl))) and "not valid" not in cl:
        add(n, "MS06", "a CHECK or FOREIGN KEY added in place scans every row while it holds the lock (inline in ADD "
            "COLUMN, that lock is ACCESS EXCLUSIVE); add it NOT VALID, then VALIDATE CONSTRAINT later")
    if cl.startswith("add") and re.search(r"\b(unique|primary\s+key|exclude)\b", cl) and "using index" not in cl:
        add(n, "MS07", "adding a UNIQUE, PRIMARY KEY or EXCLUDE constraint builds an index under an ACCESS EXCLUSIVE "
            "lock; build a unique index CONCURRENTLY, then ADD CONSTRAINT ... USING INDEX")
    if re.match(r"alter\s+(column\s+)?(?!column\b)\S+\s+(set\s+data\s+)?type\b", cl):
        add(n, "MS08", "changing a column type usually rewrites the table and its indexes; widening varchar or moving "
            "to text does not")
    if re.match(r"rename\b", cl):
        add(n, "MS09", "a rename breaks every running app instance that still uses the old name")
    if re.match(r"drop\s+(column\b|(?!constraint\b)\w)", cl):
        add(n, "MS10", "drops a column: code that still reads or writes it breaks, and the data is gone")
    if re.match(r"(enable|disable|force|no\s+force)\s+row\s+level\s+security", cl):
        add(n, "MS12", "row-level security switched: takes an ACCESS EXCLUSIVE lock, and with no policy every "
            "non-owner role sees no rows")
    if re.match(r"set\s+(unlogged|logged|tablespace)\b", cl):
        add(n, "MS14", "rewrites or copies the whole table under an ACCESS EXCLUSIVE lock")
    if re.match(r"attach\s+partition\b", cl):
        add(n, "MS16", "ATTACH PARTITION scans the partition to check its bounds unless a valid CHECK constraint "
            "already proves them")
    if re.match(r"detach\s+partition\b(?!.*\bconcurrently\b)", cl):
        add(n, "MS16", "DETACH PARTITION without CONCURRENTLY (Postgres 14+) takes an ACCESS EXCLUSIVE lock on the "
            "parent table")
    fk = re.search(r"(?:add\s+(?:column\s+)?(?:if\s+not\s+exists\s+)?\"?(\w+)\"?\s+.*?\breferences"
                   r"|foreign\s+key\s*\(\s*\"?(\w+))", cl)
    if fk and (t, (fk.group(1) or fk.group(2)).lower()) not in indexes:
        add(n, "MS15", f"foreign key column {(fk.group(1) or fk.group(2)).lower()} has no index in this file; deletes "
            "and updates on the parent table will scan this table (confirm an index already exists)")


def scan(text):
    """Return a sorted list of (line, rule, message) for one file's text."""
    flat = [(n, " ".join(s.split())) for n, s in statements(lex(text))]
    created = {bare(m.group(1)) for _, s in flat
               for m in [re.match(r"create\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?" + NAME, s, re.I)] if m}
    indexes = {(bare(m.group(1)), m.group(2).lower()) for _, s in flat
               for m in [re.match(r"create\s+(?:unique\s+)?index\s+.*?\bon\s+(?:only\s+)?" + NAME
                                  + r"\s*(?:using\s+\w+\s*)?\(\s*\"?(\w+)", s, re.I)] if m}
    out, validated, in_tx, timeout_set, flagged_timeout = set(), set(), False, False, False

    def add(n, rule, msg):
        out.add((n, rule, msg))

    for n, s in flat:
        low, t = s.lower(), target(s)
        new_table = t in created
        if re.match(r"(begin|start\s+transaction)\b", low):
            in_tx = True
        elif re.match(r"(commit|end|rollback|abort)\b", low):
            in_tx = False
        m = re.match(r"set\s+(?:local\s+|session\s+)?lock_timeout\s*(?:=|to)\s*'?\s*(\w+)", low)
        if m:
            timeout_set = m.group(1) not in ("0", "default")
        if LOCKING.match(s) and not new_table and not timeout_set and not flagged_timeout:
            flagged_timeout = True
            add(n, "MS01", "takes a table lock with no lock_timeout set before it: one slow query ahead of it queues "
                "every later read and write on the table")
        if re.match(r"lock\s+(table\s+)?", low):
            add(n, "MS01", "explicit LOCK TABLE: say why, set lock_timeout, and keep the transaction short")
        if re.match(r"create\s+(unique\s+)?index\s+(?!concurrently)", low) and not new_table:
            add(n, "MS02", "CREATE INDEX without CONCURRENTLY blocks every write to the table while it builds")
        if in_tx and OUTSIDE_TX_ONLY.match(s):
            add(n, "MS03", "CONCURRENTLY cannot run inside a transaction block, and this file opens one here")
        if re.match(r"(drop\s+(table|view|materialized\s+view|schema|function|type)|truncate)\b", low):
            add(n, "MS10", "drops an object or its data; code that still uses it breaks, and it needs a deploy order and "
                "a recovery plan" + (" (CASCADE also drops everything that depends on it)" if " cascade" in low else ""))
        if re.match(r"drop\s+index\s+(?!concurrently)", low):
            add(n, "MS10", "DROP INDEX without CONCURRENTLY takes an ACCESS EXCLUSIVE lock on the table")
        if re.match(r"alter\s+type\s+\S+\s+add\s+value", low):
            add(n, "MS11", "ALTER TYPE ... ADD VALUE: the new value cannot be used in the same transaction, and before "
                "Postgres 12 the statement cannot run in a transaction block at all")
        if re.match(r"alter\s+(view|materialized\s+view)\s+\S+\s+rename\b", low):
            add(n, "MS09", "a rename breaks every running app instance that still uses the old name")
        if re.match(r"(create|alter|drop)\s+policy\b", low) and not new_table:
            add(n, "MS12", "row-level security change: takes an ACCESS EXCLUSIVE lock and changes which rows every query "
                "sees; review the policy logic as well")
        if re.match(r"(with\b.*\b)?(update|delete\s+from|insert\s+into\s+\S+.*\bselect)\b", low) and not new_table:
            whole = re.match(r"(update|delete)", low) and not re.search(r"\bwhere\b", low)
            add(n, "MS13", f"data change on {'every row' if whole else 'all matching rows'} in one statement: on a large "
                "table that means long row locks, a WAL spike and replica lag, and any lock taken earlier in the same "
                "transaction is held throughout; batch it outside the schema migration")
        if re.match(r"(vacuum\s+full|cluster)\b|reindex\b(?!.*\bconcurrently\b)|refresh\s+materialized\s+view\s+"
                    r"(?!concurrently)", low):
            add(n, "MS14", "heavy lock for the whole run: VACUUM FULL and CLUSTER block all access, a plain REINDEX "
                "blocks writes and most reads, REFRESH MATERIALIZED VIEW without CONCURRENTLY blocks reads of the view")
        if not new_table:
            for c in clauses(s):
                check_clause(n, c, t, indexes, validated, add)
                if re.match(r"validate\s+constraint\b", c, re.I):
                    validated.add(t)
    return sorted(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true", help="print findings as a JSON list")
    a = ap.parse_args(argv)
    found, unread = [], []
    for f in a.files:
        if not f.is_file():
            print(f"scan_migration: no such file: {f}", file=sys.stderr)
            return 2
        text = f.read_text(encoding="utf-8-sig")
        found += [{"file": f.as_posix(), "line": n, "rule": r, "message": m} for n, r, m in scan(text)]
        if (open_at := unclosed(text)):
            unread.append(f"{f.as_posix()}:{open_at[0]}: {open_at[1]} never closes, so nothing after this line "
                          "was scanned; Postgres would reject the file. Fix it and scan again.")
    if a.json:
        print(json.dumps(found, indent=2))
    else:
        for x in found:
            print(f"{x['file']}:{x['line']}  {x['rule']}  {x['message']}")
        print(f"scan_migration: {len(found)} candidate finding(s) in {len(a.files)} file(s)")
    for u in unread:
        print(f"scan_migration: {u}", file=sys.stderr)
    return 2 if unread else 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
