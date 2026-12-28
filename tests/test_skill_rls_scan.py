"""The multi-tenant-guardian scanner flags its worked example's policy mistakes, and stays quiet on a sound schema."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "multi-tenant-guardian"
SCAN = SKILL / "scripts" / "rls_scan.py"
# Someone who copies tools/ and tests/ into their own pack has no such skill; skip rather than fail there.
if not SCAN.exists():
    raise unittest.SkipTest("multi-tenant-guardian is not in this pack")

GOOD = """
CREATE TABLE docs (id bigint PRIMARY KEY, tenant_id uuid NOT NULL, body text);
ALTER TABLE docs ENABLE ROW LEVEL SECURITY;
CREATE POLICY docs_select ON docs FOR SELECT TO authenticated
  USING (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
CREATE POLICY docs_insert ON docs FOR INSERT TO authenticated
  WITH CHECK (tenant_id = (select (auth.jwt() -> 'app_metadata' ->> 'tenant_id')::uuid));
CREATE POLICY docs_update ON docs FOR UPDATE TO app_user
  USING (tenant_id = (select current_setting('app.tenant_id', true)::uuid))
  WITH CHECK (tenant_id = (select current_setting('app.tenant_id', true)::uuid));
CREATE VIEW doc_counts WITH (security_invoker = true) AS SELECT tenant_id, count(*) FROM docs GROUP BY tenant_id;
CREATE FUNCTION my_tenants() RETURNS SETOF uuid LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
  SELECT tenant_id FROM public.memberships WHERE user_id = auth.uid();  -- a policy-free body: not scanned
$$;
"""


def run(*args):
    r = subprocess.run([sys.executable, str(SCAN), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def rules(sql, *extra):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "s.sql"
        p.write_text(sql, encoding="utf-8", newline="\n")
        code, out = run(p, *extra)
    return code, {x.split()[1] for x in out.splitlines() if ".sql:" in x}


class RlsScan(unittest.TestCase):
    def test_worked_example_says_it_is_unsafe(self):
        first = (SKILL / "examples" / "projects-tenancy.sql").read_text(encoding="utf-8").splitlines()[0]
        self.assertIn("unsafe on purpose", first)

    def test_worked_example(self):
        code, out = run(SKILL / "examples" / "projects-tenancy.sql")
        got = {(int(x.split()[0].rsplit(":", 1)[1]), x.split()[1]) for x in out.splitlines() if ".sql:" in x}
        self.assertEqual(code, 1)
        self.assertEqual(got, {(12, "TG03"), (12, "TG06"), (12, "TG09"), (15, "TG08"), (19, "TG01"), (27, "TG10")})

    def test_sound_schema_is_quiet(self):
        self.assertEqual(rules(GOOD), (0, set()))

    def test_each_rule(self):
        t = "CREATE TABLE t (id int, tenant_id uuid);\nALTER TABLE t ENABLE ROW LEVEL SECURITY;\n"
        ok = "tenant_id = (select current_setting('app.t', true)::uuid)"
        pol = "CREATE POLICY p ON t FOR SELECT TO app USING ({});\n"
        cases = {
            "unlogged table": ("CREATE UNLOGGED TABLE t (id int, tenant_id uuid);\n", "TG01"),
            "copy with LIKE": (t + pol.format(ok) + "CREATE TABLE c (LIKE t INCLUDING ALL);\n", "TG01"),
            "copy with AS SELECT": (t + pol.format(ok) + "CREATE TABLE c AS SELECT * FROM t;\n", "TG01"),
            "partition": (t + pol.format(ok) + "CREATE TABLE c PARTITION OF t FOR VALUES IN (1);\n", "TG01"),
            "disabled later": (t + pol.format(ok) + "ALTER TABLE t DISABLE ROW LEVEL SECURITY;\n", "TG01"),
            "schemas kept apart": ("CREATE TABLE public.t (id int, tenant_id uuid);\nCREATE TABLE audit.t (id int, "
                                   "tenant_id uuid);\nALTER TABLE audit.t ENABLE ROW LEVEL SECURITY;\n", "TG01"),
            "after an E-string": ("INSERT INTO n VALUES (E'it\\'s');\nCREATE TABLE t (id int, tenant_id uuid);\n", "TG01"),
            "no policy": (t, "TG02"),
            "every policy dropped": (t + pol.format(ok) + "DROP POLICY p ON t;\n", "TG02"),
            "helper reads user_metadata": (t + "CREATE FUNCTION f() RETURNS uuid LANGUAGE sql AS $$ select (auth.jwt() "
                                           "-> 'user_metadata' ->> 'tenant_id')::uuid $$;\n" + pol.format(ok), "TG03"),
            "USING (true)": (t + pol.format("true"), "TG04"),
            "USING ((true))": (t + pol.format("(true)"), "TG04"),
            "x = x": (t + pol.format("tenant_id = tenant_id"), "TG04"),
            "IS NOT NULL": (t + pol.format("tenant_id IS NOT NULL"), "TG04"),
            "OR true": (t + pol.format(ok + " OR true"), "TG04"),
            "no tenant column": (t + pol.format("id > 0"), "TG05"),
            "name says to": (t + "CREATE POLICY \"open to all\" ON t FOR SELECT USING (" + ok + ");\n", "TG06"),
            "IS NULL OR": (t + pol.format("current_setting('app.t', true) IS NULL OR " + ok), "TG07"),
            "coalesce fallback": (t + pol.format("tenant_id = coalesce((select current_setting('app.t', true)::uuid), "
                                                 "tenant_id)"), "TG07"),
            "INSERT without check": (t + "CREATE POLICY p ON t FOR INSERT TO app;\n", "TG08"),
            "INSERT WITH CHECK (true)": (t + "CREATE POLICY p ON t FOR INSERT TO app WITH CHECK (true);\n", "TG08"),
            "loose UPDATE check": (t + "CREATE POLICY p ON t FOR UPDATE TO app USING (" + ok + ") WITH CHECK "
                                   "(tenant_id IS NOT NULL);\n", "TG08"),
            "per-row call": (t + pol.format("tenant_id = current_setting('app.t', true)::uuid"), "TG09"),
            "view over a view": (t + pol.format(ok) + "CREATE VIEW v1 WITH (security_invoker = true) AS SELECT * FROM t;"
                                 "\nCREATE VIEW v2 AS SELECT * FROM v1;\n", "TG10"),
            "invoker false": (t + pol.format(ok) + "CREATE VIEW v WITH (security_invoker = false) AS SELECT * FROM t;\n",
                              "TG10"),
            "definer without search_path": ("CREATE FUNCTION f() RETURNS int LANGUAGE sql SECURITY DEFINER AS $$ "
                                            "SELECT 1 $$;\n", "TG11"),
            "grant to anon": (t + pol.format(ok) + "GRANT SELECT ON t TO authenticated, anon;\n", "TG12"),
            "grant on schema": (t + pol.format(ok) + "GRANT ALL ON ALL TABLES IN SCHEMA public TO anon;\n", "TG12"),
        }
        for label, (sql, rule) in cases.items():
            with self.subTest(label):
                code, got = rules(sql)
                self.assertEqual(code, 1)
                self.assertIn(rule, got)

    def test_quiet_cases(self):
        t = "CREATE TABLE t (id int);\nALTER TABLE t ADD COLUMN tenant_id uuid, ENABLE ROW LEVEL SECURITY;\n"
        for label, sql in {
            "add column and enable in one statement": t + "CREATE POLICY p ON t FOR SELECT TO app USING (tenant_id = "
                                                          "(select current_setting('app.t', true)::uuid));\n",
            "wrapped nullif and IN (SELECT)": t + "CREATE POLICY p ON t FOR SELECT TO app USING (tenant_id = (SELECT "
                                              "nullif(current_setting('app.t', true), '')::uuid) AND tenant_id IN "
                                              "(SELECT m.tenant_id FROM memberships m WHERE m.user_id = auth.uid()));\n",
            "IS NULL on a column": t + "CREATE POLICY p ON t AS RESTRICTIVE FOR SELECT TO app USING (tenant_id = "
                                   "(select current_setting('app.t', true)::uuid));\nCREATE POLICY q ON t FOR SELECT "
                                   "TO app USING (tenant_id = (select current_setting('app.t', true)::uuid) AND "
                                   "(deleted_at IS NULL OR is_admin()));\n",
            "view naming the table only as a column": "CREATE TABLE t (id int, tenant_id uuid);\nALTER TABLE t ENABLE "
                                   "ROW LEVEL SECURITY;\nCREATE POLICY p ON t FOR SELECT TO app USING (tenant_id = "
                                   "(select current_setting('app.t', true)::uuid));\nCREATE VIEW v AS SELECT 1 AS t "
                                   "FROM other;\n",
        }.items():
            with self.subTest(label):
                self.assertEqual(rules(sql), (0, set()))

    def test_force_only_when_app_is_owner(self):
        sql = ("CREATE TABLE t (id int, tenant_id uuid);\nALTER TABLE t ENABLE ROW LEVEL SECURITY;\nCREATE POLICY p ON "
               "t FOR SELECT TO app USING (tenant_id = (select current_setting('app.t', true)::uuid));\n")
        self.assertEqual(rules(sql), (0, set()))
        self.assertIn("TG13", rules(sql, "--app-is-owner")[1])
        self.assertEqual(rules(sql + "ALTER TABLE t FORCE ROW LEVEL SECURITY;\n", "--app-is-owner"), (0, set()))

    def test_custom_tenant_column(self):
        sql = "CREATE TABLE t (id int, org_id uuid);\n"
        self.assertEqual(rules(sql)[1], set())
        self.assertIn("TG01", rules(sql, "--tenant-column", "org_id")[1])

    def test_policies_in_another_file_count(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.sql", Path(d) / "b.sql"
            a.write_text("CREATE TABLE t (id int, tenant_id uuid);\n", encoding="utf-8")
            b.write_text("ALTER TABLE t ENABLE ROW LEVEL SECURITY;\nCREATE POLICY p ON t FOR SELECT TO app USING "
                         "(tenant_id = (select current_setting('app.t', true))::uuid);\n", encoding="utf-8")
            self.assertEqual(run(a, b)[0], 0)

    def test_usage_errors(self):
        self.assertEqual(run("no-such.sql")[0], 2)
        self.assertEqual(run(SKILL / "examples" / "projects-tenancy.sql", "--tenant-column", "x;drop")[0], 2)

    def test_sql_that_was_never_read_is_not_reported_clean(self):
        # The lexer reads an unclosed literal to the end of the file, so the tenant table after it is never seen:
        # exit 2 and say where, in --json mode too, never a clean 0.
        table = "CREATE TABLE orders (id int, tenant_id int);\n"
        for label, head in {"block comment": "/* never ends\n", "string": "SELECT 'oops;\n",
                            "dollar quote": "SELECT $foo$ oops;\n", "inside a DO block": "DO $$ BEGIN SELECT 'x; END $$;\n"
                            }.items():
            for extra in ((), ("--json",)):
                with self.subTest(label, json=bool(extra)), tempfile.TemporaryDirectory() as d:
                    p = Path(d) / "s.sql"
                    p.write_text(head + table, encoding="utf-8", newline="\n")
                    code, out = run(p, *extra)
                    self.assertEqual(code, 2, out)
                    self.assertIn("s.sql:1: ", out)
                    self.assertIn("never closes", out)

    def test_running_the_scanner_leaves_no_pycache_beside_it(self):
        with tempfile.TemporaryDirectory() as d:
            scripts = shutil.copytree(SKILL / "scripts", Path(d) / "scripts")
            env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
            subprocess.run([sys.executable, str(scripts / "rls_scan.py"), "--help"], capture_output=True, env=env,
                           check=True)
            self.assertFalse((scripts / "__pycache__").exists())

    def test_a_dollar_inside_a_name_hides_nothing(self):
        self.assertEqual(rules("SELECT 1 AS a$tag$;\nCREATE TABLE orders (id int, tenant_id int);\nSELECT 2 AS b$tag$;\n"),
                         (1, {"TG01"}))


if __name__ == "__main__":
    unittest.main()
