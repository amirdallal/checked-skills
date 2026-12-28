"""The README's install forms select exactly the skills the README promises.

Each `npx skills add amirdallal/checked-skills --skill ...` line in the README is read from the README itself, its
GitHub source swapped for this checkout (so a pull request tests its own tree, not the published one), and run with
the pinned skills CLI for the claude-code agent (`-a claude-code -y`, which the README leaves to the CLI's prompt) from
an empty project with HOME pointed at an empty folder. The arguments are split as a POSIX shell splits them. What
lands in `.claude/skills/` must be exactly what that form promises, file for file and byte for byte:

- one skill (`--skill migration-safety-review`, the Quick start): that skill;
- a suite (`--skill webaudit "webaudit-*"`): every skill whose skill.json names the webaudit suite;
- everything (`--skill "*"`): every folder under skills/.

The fetch from GitHub itself is proven once by hand after each release, not here. Needs Node 22.20 or later and the
network (npx fetches the CLI). Skipped when npx is missing or SKIP_CLI_TEST=1, unless REQUIRE_CLI_TEST=1 (set in CI),
which turns a missing npx into a failure so the proof cannot silently stop running.
"""
import json, os, re, shlex, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"

# The skills CLI (https://github.com/vercel-labs/skills), pinned so the test means the same thing every run.
SKILLS_CLI = "skills@1.11.0"
SOURCE = "amirdallal/checked-skills"
INSTALL_LINE = re.compile(rf"^npx skills add {re.escape(SOURCE)} (--skill .+)$", re.M)


def all_skills():
    return {d.name for d in SKILLS.iterdir() if d.is_dir()}


def suite_members(suite):
    members = set()
    for d in SKILLS.iterdir():
        meta = d / "skill.json"
        if meta.is_file() and json.loads(meta.read_text(encoding="utf-8")).get("suite") == suite:
            members.add(d.name)
    return members


def readme_forms():
    """Every install form the README gives, as the argument list after the source. `<name>` is a placeholder."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    forms = []
    for args in INSTALL_LINE.findall(text):
        argv = shlex.split(args)
        if argv not in forms and "<name>" not in argv:
            forms.append(argv)
    return forms


def promised(argv):
    """What the README says a form installs."""
    names = argv[1:]
    if names == ["*"]:
        return all_skills()
    if names == ["webaudit", "webaudit-*"]:
        return suite_members("webaudit")
    if len(names) == 1 and "*" not in names[0]:
        return set(names)
    raise AssertionError(f"the README gives an install form this test does not know: {argv}")


def tree(folder):
    """Every file under a folder, as {relative path: bytes}."""
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


class ReadmeFormsTest(unittest.TestCase):
    """Runs without Node: the README still gives the three forms this file tests."""

    def test_readme_gives_one_skill_a_suite_and_everything(self):
        forms = readme_forms()
        self.assertIn(["--skill", "migration-safety-review"], forms)
        self.assertIn(["--skill", "webaudit", "webaudit-*"], forms)
        self.assertIn(["--skill", "*"], forms)
        for argv in forms:
            with self.subTest(form=" ".join(argv)):
                self.assertLessEqual(promised(argv), all_skills(), "the README names a skill that does not exist")

    def test_commands_paste_into_every_common_shell(self):
        # cmd passes single quotes on as typed, so '*' matches no skill there. An interactive zsh (the macOS default)
        # passes a trailing comment on as arguments, and run_evals.py refuses them. Every shell reads < and > as redirects.
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        commands = [line for block in re.findall(r"^```sh\n(.*?)^```", text, re.M | re.S) for line in block.splitlines()]
        self.assertGreater(len(commands), 5)
        for line in commands:
            with self.subTest(command=line):
                self.assertNotIn("'", line, "use double quotes: cmd does not strip single ones")
                self.assertNotIn("#", line, "say it in the text: zsh does not drop a trailing comment")
                self.assertNotRegex(line, "[<>]", "give a real name, not a placeholder")

    def test_a_clone_comes_before_the_first_command_that_needs_one(self):
        steps = (ROOT / "README.md").read_text(encoding="utf-8").split("## Quick start", 1)[1]
        clone = steps.find(f"git clone https://github.com/{SOURCE}\n")
        self.assertGreaterEqual(clone, 0, "the README's Quick start has no git clone line for this repository")
        self.assertLess(clone, steps.index("python tools/"))

    def test_the_suite_has_its_master_and_members(self):
        members = suite_members("webaudit")
        self.assertIn("webaudit", members)
        self.assertEqual(members, {n for n in all_skills() if n == "webaudit" or n.startswith("webaudit-")},
                         "the README's 'webaudit-*' pattern must match exactly the suite's members")


REQUIRED = os.environ.get("REQUIRE_CLI_TEST") == "1"


@unittest.skipIf(os.environ.get("SKIP_CLI_TEST") == "1" and not REQUIRED, "SKIP_CLI_TEST=1")
@unittest.skipUnless(shutil.which("npx") or REQUIRED, "npx is not on PATH")
class ReadmeInstallTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(shutil.which("npx"), "REQUIRE_CLI_TEST=1 but npx is not on PATH")

    def install(self, argv):
        """Run one README form from an empty project and an empty home; return (project, home, CLI output)."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home, project = Path(tmp.name, "home"), Path(tmp.name, "project")
        home.mkdir()
        project.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CODEX", "CURSOR"))}
        env.update(HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                   XDG_STATE_HOME=str(home / ".local" / "state"), DISABLE_TELEMETRY="1", DO_NOT_TRACK="1",
                   NO_COLOR="1", npm_config_update_notifier="false")
        cmd = [shutil.which("npx"), "-y", SKILLS_CLI, "add", str(ROOT), *argv, "-a", "claude-code", "-y"]
        r = subprocess.run(cmd, cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        return project, home, out

    def test_each_readme_form_installs_exactly_what_it_promises(self):
        for argv in readme_forms():
            with self.subTest(form=" ".join(argv)):
                project, home, out = self.install(argv)
                want = promised(argv)
                installed = project / ".claude" / "skills"
                got = {p.name for p in installed.iterdir()} if installed.is_dir() else set()
                self.assertEqual(got, want, out)
                for name in sorted(want):
                    self.assertEqual(tree(installed / name), tree(SKILLS / name),
                                     f"the installed {name} differs from skills/{name}")
                lock = json.loads((project / "skills-lock.json").read_text(encoding="utf-8"))
                self.assertEqual(set(lock["skills"]), want)
                for leak in (home / ".claude", home / ".agents"):
                    self.assertFalse(leak.exists(), f"a project install must not write {leak.name} in the home folder")


if __name__ == "__main__":
    unittest.main()
