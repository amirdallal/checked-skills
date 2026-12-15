"""The skill-scout scripts, run on a small synthetic transcripts folder written by the test."""
import datetime as dt, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "skill-scout" / "scripts"
SECRET = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2"


def script(name, *args):
    r = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout, r.stderr


def ts(minutes_ago):
    t = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=minutes_ago)
    return t.isoformat().replace("+00:00", "Z")


def session(start, prompt, commands, edits=(), skill=None, gap_minutes=1):
    """One transcript as JSONL lines: a user prompt, then one tool call per command, gap_minutes apart."""
    lines, t = [], start
    lines.append({"type": "user", "timestamp": ts(t), "cwd": "/work/api", "gitBranch": "main",
                  "message": {"role": "user", "content": prompt}})
    calls = [("Bash", {"command": c}) for c in commands] + [("Edit", {"file_path": f"/work/api/{f}"}) for f in edits]
    if skill:
        calls.append(("Skill", {"skill": skill}))
    for name, inp in calls:
        t -= gap_minutes
        lines.append({"type": "assistant", "timestamp": ts(t),
                      "message": {"role": "assistant", "content": [{"type": "tool_use", "name": name, "input": inp}]}})
    return "\n".join(json.dumps(x) for x in lines) + "\n"


class SkillScoutScripts(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.root = base / "projects"
        proj = self.root / "-work-api"
        proj.mkdir(parents=True)
        for n in range(5):
            (proj / f"s{n}.jsonl").write_text(session(
                600 - n * 60, f"merge the release PR {n} and update the changelog, key {SECRET}, mail a@example.com",
                ["gh pr merge 12 --squash", "python3 -c 'import openpyxl'", "git status"],
                edits=["CHANGELOG.md"], skill="release" if n == 0 else None), encoding="utf-8")
        (proj / "idle.jsonl").write_text(session(300, "one long pause", ["ls"], gap_minutes=120), encoding="utf-8")
        (proj / "old.jsonl").write_text(session(60 * 24 * 90, "ninety days ago", ["ls"]), encoding="utf-8")
        old = (dt.datetime.now() - dt.timedelta(days=90)).timestamp()
        os.utime(proj / "old.jsonl", (old, old))
        self.skills = base / "skills"
        for s in ("release", "never-used"):
            (self.skills / s).mkdir(parents=True)
            (self.skills / s / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
        self.rows = base / "rows.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def extract(self):
        code, out, err = script("extract.py", "--days", "30", "--root", self.root, "--out", self.rows)
        self.assertEqual(code, 0, err)
        return [json.loads(l) for l in self.rows.read_text(encoding="utf-8").splitlines()]

    def test_rows_count_actions_and_skip_old_sessions(self):
        rows = self.extract()
        self.assertEqual(len(rows), 6)
        r = next(r for r in rows if r["id"] == "s0")
        self.assertEqual(r["cmds"].get("gh pr merge"), 1)
        self.assertEqual(r["cmds"].get("inline:python:openpyxl"), 1)
        self.assertEqual(r["bookkeeping"], {"CHANGELOG.md": 1})
        self.assertEqual(r["skills"], ["release"])
        self.assertEqual(r["project"], "work/api")

    def test_idle_gaps_do_not_count_as_work(self):
        r = next(r for r in self.extract() if r["id"] == "idle")
        self.assertLessEqual(r["activeMin"], 5)

    def test_secrets_and_emails_are_redacted_and_never_printed(self):
        code, out, err = script("extract.py", "--days", "30", "--root", self.root, "--out", self.rows)
        text = self.rows.read_text(encoding="utf-8")
        self.assertNotIn(SECRET, text)
        self.assertNotIn("a@example.com", text)
        self.assertIn("[REDACTED]", text)
        self.assertNotIn("merge the release", out + err, "the extractor must print counts only")

    def test_digest_ranks_repeated_actions_and_unused_skills(self):
        self.extract()
        out_file = self.rows.with_name("digest.md")
        code, out, err = script("digest.py", self.rows, "--out", out_file, "--skills", self.skills)
        self.assertEqual(code, 0, err)
        digest = out_file.read_text(encoding="utf-8")
        self.assertIn("| gh pr merge | 5 |", digest)
        self.assertNotIn("| git status |", digest, "basic git commands are omitted")
        self.assertIn("CHANGELOG.md: 5 sessions", digest)
        self.assertIn("installed and not seen in these 6 sessions: never-used", digest)
        self.assertIn("too few typed sessions to cluster", digest)
        self.assertNotIn("merge the release", digest, "prompt excerpts are opt-in")

    def test_sample_prints_titles_not_prompts(self):
        self.extract()
        code, out, err = script("digest.py", self.rows, "--sample", "gh pr merge")
        self.assertEqual(code, 0, err)
        self.assertIn("'gh pr merge': 5 sessions", out)
        self.assertNotIn("merge the release", out)

    def test_redaction_happens_before_the_cut_and_covers_common_secrets(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            import extract
        finally:
            sys.path.remove(str(SCRIPTS))
        cases = ['"password": "correct horse battery"', "postgres://admin:hunter" "2@db.example.com/app",
                 "Authorization: Bear" "er abcdef1234567890", "deadbeef" * 4, "call +1 (555) 555-0123",
                 "host 10.0.0.12", "https://hooks.slack.com/services/T000/B000/XXXX", "password: my long phrase"]
        for c in cases:
            red = extract.redact(c)
            for secret in ("correct horse", "hunter2", "abcdef1234567890", "deadbeef", "555-0123", "10.0.0.12",
                           "T000/B000", "my long phrase"):
                self.assertNotIn(secret, red, f"{c!r} -> {red!r}")
        row = {"firstPrompt": None, "spawned": False, "userTurns": 0, "slash": [], "interrupts": 0}
        extract.on_user(row, {"message": {"content": "x" * 390 + " " + SECRET}})
        self.assertNotIn("sk-A1b", row["firstPrompt"], "redact first, then cut")

    def test_compaction_summaries_heredocs_and_subagent_skills(self):
        proj = self.root / "-work-api"
        lines = [{"type": "user", "timestamp": ts(10), "isCompactSummary": True,
                  "message": {"content": "This session is being continued: private summary"}},
                 {"type": "user", "timestamp": ts(9), "message": {"content": "tag the release"}},
                 {"type": "assistant", "timestamp": ts(8), "message": {"content": [{"type": "tool_use", "name": "Bash",
                  "input": {"command": "git commit -F - <<'EOF'\nmake the docs nicer\ngo ahead\nEOF"}}]}},
                 {"type": "assistant", "timestamp": ts(7), "message": {"content": [{"type": "tool_use", "name": "Bash",
                  "input": {"command": "python3 - <<'PY'\nimport openpyxl\nPY"}}]}}]
        (proj / "s9.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
        sub = proj / "s9" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-1.jsonl").write_text(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": "never-used"}}]}}) + "\n", encoding="utf-8")
        (proj / "broken.jsonl").write_text('{"type": "user", "timestamp": "' + ts(5) + '", "message": "odd"}\n',
                                           encoding="utf-8")
        r = next(r for r in self.extract() if r["id"] == "s9")
        self.assertEqual(r["firstPrompt"], "tag the release")
        self.assertNotIn("make the", " ".join(r["cmds"]))
        self.assertEqual(r["cmds"].get("inline:python:openpyxl"), 1)
        self.assertIn("never-used", r["skills"])

    def test_commit_prefixes_count_only_the_author(self):
        repo = Path(self._tmp.name) / "repo"
        repo.mkdir()
        git = ["git", "-C", str(repo)]
        subprocess.run(git + ["init", "-q"], check=True)
        for who, msg in (("me@example.com", "chore(release): 1"), ("me@example.com", "chore(release): 2"),
                         ("other@example.com", "feat: theirs")):
            subprocess.run(git + ["-c", f"user.email={who}", "-c", "user.name=x", "commit", "-q", "--allow-empty",
                                  "-m", msg], check=True)
        self.extract()
        out_file = self.rows.with_name("digest.md")
        code, out, err = script("digest.py", self.rows, "--out", out_file, "--skills", self.skills, "--repo", repo,
                                "--author", "me@example.com")
        self.assertEqual(code, 0, err)
        digest = out_file.read_text(encoding="utf-8")
        self.assertIn("2 commits by me@example.com: chore(release): 2", digest)

    def test_missing_root_is_a_clear_error(self):
        code, out, err = script("extract.py", "--root", Path(self._tmp.name) / "nope")
        self.assertEqual(code, 2)
        self.assertIn("pass --root", err)


if __name__ == "__main__":
    unittest.main()
