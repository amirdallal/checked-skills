"""The migration-safety-review pre-scan flags the patterns its worked example documents, and stays quiet on safe SQL."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "migration-safety-review"
SCAN = SKILL / "scripts" / "scan_migration.py"
T = "SET lock_timeout = '3s';\n"
# Someone who copies tools/ and tests/ into their own pack has no such skill; skip rather than fail there.
if not SCAN.exists():
    raise unittest.SkipTest("migration-safety-review is not in this pack")


def run(*args):
    r = subprocess.run([sys.executable, str(SCAN), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def found(sql, bom=False):
    """Run the scanner on sql; return (exit code, [(line, rule)])."""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "m.sql"
        p.write_text(sql, encoding="utf-8-sig" if bom else "utf-8", newline="\n")
        code, out = run(p)
    return code, [(int(x.split()[0].rsplit(":", 1)[1]), x.split()[1]) for x in out.splitlines() if ".sql:" in x]


def rules(sql, **kw):
    return {r for _, r in found(sql, **kw)[1]}


class WorkedExample(unittest.TestCase):
    def test_findings_match_the_review(self):
        code, out = run(SKILL / "examples" / "add-order-status.sql")
        self.assertEqual(code, 1)
        got = {(int(x.split()[0].rsplit(":", 1)[1]), x.split()[1]) for x in out.splitlines() if ".sql:" in x}
        self.assertEqual(got, {(5, "MS01"), (6, "MS13"), (7, "MS04"), (9, "MS05"), (11, "MS06"), (11, "MS15"),
                               (12, "MS02"), (14, "MS09"), (15, "MS10")})

    def test_missing_file_is_a_usage_error(self):
        self.assertEqual(run("no-such-file.sql")[0], 2)


class Quiet(unittest.TestCase):
    """Safe SQL produces nothing: a scanner that cries wolf gets uninstalled."""

    def assertQuiet(self, sql):
        self.assertEqual(found(sql), (0, []))

    def test_safe_migration(self):
        self.assertQuiet(T + "ALTER TABLE orders ADD COLUMN note text DEFAULT 'none';\n"
                         "ALTER TABLE orders ADD CONSTRAINT orders_note_nn CHECK (note IS NOT NULL) NOT VALID;\n"
                         "ALTER TABLE orders ALTER COLUMN public_id SET DEFAULT gen_random_uuid();\n"
                         "CREATE INDEX CONCURRENTLY orders_note_idx ON orders (note);\n")

    def test_new_table_with_index_rls_and_policy(self):
        self.assertQuiet("CREATE TABLE public.notes (id bigint PRIMARY KEY, owner_id bigint NOT NULL);\n"
                         "CREATE INDEX notes_owner_idx ON notes (owner_id);\n"
                         "ALTER TABLE notes ENABLE ROW LEVEL SECURITY;\n"
                         "CREATE POLICY p ON notes FOR SELECT TO app USING (owner_id = 1);\n")

    def test_comments_and_strings(self):
        self.assertQuiet(T + "-- CREATE INDEX i ON t (c);\nINSERT INTO notes (body) VALUES ('DROP TABLE users;');\n")

    def test_concurrently_after_commit_and_refresh_in_transaction(self):
        self.assertQuiet("BEGIN;\n" + T + "ALTER TABLE t ADD COLUMN x int;\nCOMMIT;\n"
                         "CREATE INDEX CONCURRENTLY i ON t (x);\n"
                         "BEGIN;\nREFRESH MATERIALIZED VIEW CONCURRENTLY mv;\nCOMMIT;\n")

    def test_set_default_beside_add_column(self):
        self.assertQuiet(T + "ALTER TABLE t ADD COLUMN x int, ALTER COLUMN y SET DEFAULT gen_random_uuid();\n")

    def test_index_rename_and_not_null_after_validate(self):
        self.assertQuiet(T + "ALTER INDEX old_idx RENAME TO new_idx;\n"
                         "ALTER TABLE orders VALIDATE CONSTRAINT orders_status_nn;\n"
                         "ALTER TABLE orders ALTER COLUMN status SET NOT NULL;\n")


class Flags(unittest.TestCase):
    def test_each_rule(self):
        cases = {
            "lock_timeout set after, or to 0": ("ALTER TABLE t ADD COLUMN x int;\nSET lock_timeout = 0;\n", "MS01"),
            "lock_timeout switched off": ("SET lock_timeout = 0;\nALTER TABLE t ADD COLUMN x int;\n", "MS01"),
            "CONCURRENTLY in a transaction": ("BEGIN;\n" + T + "CREATE INDEX CONCURRENTLY i ON t (c);\nCOMMIT;\n", "MS03"),
            "SET NOT NULL without COLUMN": (T + "ALTER TABLE t ALTER c SET NOT NULL;\n", "MS04"),
            "schema-qualified volatile default": (T + "ALTER TABLE t ADD COLUMN u uuid DEFAULT "
                                                  "extensions.uuid_generate_v4();\n", "MS05"),
            "parenthesised volatile default": (T + "ALTER TABLE t ADD COLUMN u uuid DEFAULT (gen_random_uuid());\n",
                                               "MS05"),
            "stored generated column": (T + "ALTER TABLE t ADD COLUMN d int GENERATED ALWAYS AS (a*2) STORED;\n",
                                        "MS05"),
            "unvalidated FK": (T + "ALTER TABLE t ADD CONSTRAINT f FOREIGN KEY (p_id) REFERENCES p (id);\n"
                               "CREATE INDEX CONCURRENTLY t_p ON t (p_id);\n", "MS06"),
            "inline FK on a new column": (T + "ALTER TABLE t ADD COLUMN p_id bigint REFERENCES p (id);\n", "MS06"),
            "second clause not NOT VALID": (T + "ALTER TABLE t ADD CONSTRAINT a CHECK (x>0) NOT VALID, "
                                            "ADD CONSTRAINT b CHECK (y>0);\n", "MS06"),
            "unique in place": (T + "ALTER TABLE t ADD CONSTRAINT u UNIQUE (c);\n", "MS07"),
            "inline unique column": (T + "ALTER TABLE users ADD COLUMN email text UNIQUE;\n", "MS07"),
            "type change without COLUMN": (T + "ALTER TABLE t ALTER c TYPE bigint;\n", "MS08"),
            "column rename": (T + "ALTER TABLE t RENAME COLUMN a TO b;\n", "MS09"),
            "drop after a string with --": (T + "UPDATE t SET note = 'a -- b' WHERE id = 1; ALTER TABLE t DROP "
                                            "COLUMN c;\n", "MS10"),
            "drop after a comment with $$": ("-- cost is $$ per row\n" + T + "ALTER TABLE t DROP COLUMN c;\n"
                                             "-- another $$ note\n", "MS10"),
            "enum value": ("ALTER TYPE mood ADD VALUE 'meh';\n", "MS11"),
            "rls on an existing table": (T + "ALTER TABLE t ENABLE ROW LEVEL SECURITY;\n", "MS12"),
            "whole-table delete": ("DELETE FROM sessions;\n", "MS13"),
            "insert from select": ("INSERT INTO archive SELECT * FROM orders;\n", "MS13"),
            "vacuum full": ("VACUUM FULL t;\n", "MS14"),
            "set tablespace": (T + "ALTER TABLE t SET TABLESPACE fast;\n", "MS14"),
            "attach partition": (T + "ALTER TABLE p ATTACH PARTITION c FOR VALUES IN (1);\n", "MS16"),
            "fk index on another table": (T + "ALTER TABLE orders ADD CONSTRAINT f FOREIGN KEY (w) REFERENCES "
                                          "warehouses (id) NOT VALID;\nCREATE INDEX CONCURRENTLY i ON other (w);\n",
                                          "MS15"),
        }
        for label, (sql, rule) in cases.items():
            with self.subTest(label):
                self.assertIn(rule, rules(sql))

    def test_do_block_statements_are_read(self):
        got = found("DO $$\nBEGIN\n  ALTER TABLE orders ALTER COLUMN status SET NOT NULL;\n"
                    "  DROP TABLE customers;\nEND $$;\n")[1]
        self.assertIn((3, "MS04"), got)
        self.assertIn((4, "MS10"), got)
        self.assertNotIn("MS03", {r for _, r in got})

    def test_statement_after_an_escape_string_is_read(self):
        # In E'...' a backslash escapes the quote, so E'it\'s' is one string. Read as a plain string, the quote
        # after the backslash closes it, and the rest of the file is swallowed into a string that never ends.
        got = found(T + "INSERT INTO notes (body) VALUES (E'it\\'s');\nALTER TABLE t DROP COLUMN c;\n")[1]
        self.assertIn((3, "MS10"), got)

    def test_nested_block_comment_stays_a_comment(self):
        # Postgres block comments nest: the first */ closes only the inner comment.
        self.assertQuiet(T + "/* old plan /* step one */ DROP TABLE users; */\nALTER TABLE t ADD COLUMN x int;\n")

    def test_escape_string_edge_cases(self):
        drop = "ALTER TABLE t DROP COLUMN c;\n"
        for label, lit in {"lower-case e": "e'it\\'s'", "ends in a backslash": "E'C:\\\\'",
                           "doubled quote": "E'it''s'", "comment opener inside": "E'/* no'",
                           "plain string with a comment opener": "'/* no'"}.items():
            with self.subTest(label):
                self.assertIn((3, "MS10"), found(T + f"INSERT INTO n (b) VALUES ({lit});\n" + drop)[1])
        # an identifier ending in e is not an E prefix; a multi-line E string keeps later line numbers right
        self.assertIn((3, "MS10"), found(T + "SELECT note'x';\n" + drop)[1])
        self.assertIn((5, "MS10"), found(T + "INSERT INTO n (b) VALUES (E'one\\\ntwo\nthree');\n" + drop)[1])

    def test_quoted_name_with_a_quote_inside(self):
        got = found(T + 'ALTER TABLE t RENAME COLUMN "it\'s" TO its;\nALTER TABLE t DROP COLUMN c;\n')[1]
        self.assertIn((2, "MS09"), got)
        self.assertIn((3, "MS10"), got)

    def test_escape_string_lock_timeout_is_read(self):
        self.assertNotIn("MS01", rules("SET lock_timeout = E'3s';\nALTER TABLE t ADD COLUMN x int;\n"))

    def test_unclosed_literal_is_not_reported_clean(self):
        # Each of these runs to the end of the file, so the DROP after it is never seen: exit 2, never a clean 0.
        for label, head in {"comment opener in a comment": "/* files/*.sql */\n",
                            "escape string": "INSERT INTO n VALUES (E'oops\\');\n",
                            "plain string": "INSERT INTO n VALUES ('oops);\n",
                            "dollar quote": "SELECT $$ oops;\n", "quoted name": 'SELECT "oops;\n'}.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as d:
                p = Path(d) / "m.sql"
                p.write_text(T + head + "ALTER TABLE t DROP COLUMN c;\n", encoding="utf-8", newline="\n")
                code, out = run(p)
                self.assertEqual(code, 2, out)
                self.assertIn("m.sql:2: ", out)
                self.assertIn("never closes", out)

    def test_a_dollar_inside_a_name_is_not_a_dollar_quote(self):
        # Postgres allows $ in a name after its first letter: a$tag$ is a name, so the ALTER between two such names
        # is read. Read as a dollar quote, $tag$ ... $tag$ swallowed it and the file came back clean.
        got = found("SELECT 1 AS a$tag$;\nALTER TABLE orders ALTER COLUMN id SET NOT NULL;\nSELECT 2 AS b$tag$;\n")
        self.assertEqual(got[0], 1)
        self.assertIn((2, "MS04"), got[1])

    def test_a_do_block_written_as_a_string_is_read(self):
        got = found(T + "DO LANGUAGE plpgsql '\nBEGIN\n  ALTER TABLE t ALTER COLUMN c SET DEFAULT ''x'';\n"
                    "  ALTER TABLE orders ALTER COLUMN status SET NOT NULL;\nEND';\nALTER TABLE t DROP COLUMN c;\n")[1]
        self.assertIn((5, "MS04"), got)
        self.assertIn((7, "MS10"), got)  # line numbers after the string body still match the file
        self.assertIn((3, "MS01"), found("SET x = 1;\nSELECT 1;\nDO ' BEGIN ALTER TABLE products ADD COLUMN price "
                                         "integer NOT NULL; END ';\n")[1])
        self.assertIn((2, "MS04"), found(T + "DO E'BEGIN ALTER TABLE x ALTER COLUMN id SET NOT NULL; "
                                             "RAISE NOTICE \\'it\\'\\'s\\'; END';\n")[1])

    def test_a_do_block_in_another_language_is_not_read_as_sql(self):
        # A plv8 or plpython body is not SQL: its quotes must not read as an unclosed string, and what follows is read.
        for lang_before, lang_after in (("", " LANGUAGE plv8"), (" LANGUAGE plpython3u", "")):
            with self.subTest(lang_before or lang_after):
                got = found(T + f"DO{lang_before} $$\n// don't worry\nplv8.execute('x');\n$${lang_after};\n"
                            "ALTER TABLE t DROP COLUMN c;\n")
                self.assertEqual(got, (1, [(6, "MS10")]))

    def test_an_unclosed_literal_inside_a_do_block_is_not_reported_clean(self):
        for label, sql in {"dollar body": "DO $$\nBEGIN\n  SELECT 'oops;\nEND $$;\n",
                           "string body": "DO '\nBEGIN\n  SELECT ''oops;\nEND';\n"}.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as d:
                p = Path(d) / "m.sql"
                p.write_text(T + sql, encoding="utf-8", newline="\n")
                code, out = run(p)
                self.assertEqual(code, 2, out)
                self.assertIn("m.sql:4: string inside a DO block never closes", out)

    def assertQuiet(self, sql):
        self.assertEqual(found(sql), (0, []))

    def test_byte_order_mark(self):
        self.assertNotIn("MS01", rules(T + "ALTER TABLE t ADD COLUMN c int;\n", bom=True))
        self.assertIn("MS01", rules("ALTER TABLE t ADD COLUMN c int;\n", bom=True))


class NoBytecode(unittest.TestCase):
    def test_running_the_scanner_leaves_no_pycache_beside_it(self):
        # The validator refuses an unreferenced __pycache__ in a skill: running the README example must not make one.
        with tempfile.TemporaryDirectory() as d:
            scripts = shutil.copytree(SKILL / "scripts", Path(d) / "scripts")
            env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
            subprocess.run([sys.executable, str(scripts / "scan_migration.py"), "--help"], capture_output=True,
                           env=env, check=True)
            self.assertFalse((scripts / "__pycache__").exists())


class SharedLexer(unittest.TestCase):
    """multi-tenant-guardian ships the same lexer; the two copies must not drift apart again."""

    def test_copies_match(self):
        other = SKILL.parent / "multi-tenant-guardian" / "scripts" / "sql_lex.py"
        if not other.exists():
            self.skipTest("multi-tenant-guardian is not in this pack")
        self.assertEqual((SKILL / "scripts" / "sql_lex.py").read_bytes(), other.read_bytes(),
                         "edit both copies of scripts/sql_lex.py together")


if __name__ == "__main__":
    unittest.main()
