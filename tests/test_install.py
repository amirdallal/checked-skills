"""Install the fixture pack the way users do, into a throwaway home. Off by default: these need the `claude` CLI or
Node and the network. Run them with SKILLPACK_INSTALL_TESTS=1 python -m unittest test_install
"""
import os, shutil, subprocess, unittest

from helpers import PackCase

ON = os.environ.get("SKILLPACK_INSTALL_TESTS") == "1"


def run(cmd, env, cwd):
    exe = shutil.which(cmd[0])
    r = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, encoding="utf-8", env=env, cwd=cwd, timeout=300)
    return r.returncode, r.stdout + r.stderr


@unittest.skipUnless(ON and shutil.which("claude"), "set SKILLPACK_INSTALL_TESTS=1 and put the claude CLI on PATH")
class PluginInstall(PackCase):
    def test_marketplace_validates_and_each_plugin_installs(self):
        cfg = self.root.parent / "claude-config"
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(cfg)}
        code, out = run(["claude", "plugin", "validate", "."], env, self.root)
        self.assertEqual(code, 0, out)
        self.assertIn("Validation passed", out)
        code, out = run(["claude", "plugin", "marketplace", "add", "./"], env, self.root)
        self.assertEqual(code, 0, out)
        for plugin in ("garden-check", "writing"):
            code, out = run(["claude", "plugin", "install", f"{plugin}@fixture-pack"], env, self.root)
            self.assertEqual(code, 0, out)
        cached = {p.parent.name for p in (cfg / "plugins").rglob("SKILL.md")}
        self.assertEqual(cached, {"garden-check", "garden-check-soil", "note-tidy"})


@unittest.skipUnless(ON and shutil.which("npx"), "set SKILLPACK_INSTALL_TESTS=1 and put Node 22.20+ on PATH")
class SkillsCliInstall(PackCase):
    """Uses the `skills` CLI pinned to the version read in docs/RESEARCH.md. Fixture skills are internal, so they are
    named explicitly; INSTALL_INTERNAL_SKILLS lets the list show them."""

    CLI = ["npx", "-y", "skills@1.11.0"]

    def env(self):
        home = self.root.parent / "home"
        home.mkdir(exist_ok=True)
        return {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "INSTALL_INTERNAL_SKILLS": "1",
                "CLAUDE_CONFIG_DIR": str(home / ".claude")}, home

    def test_list_one_skill_and_a_suite(self):
        env, home = self.env()
        code, out = run(self.CLI + ["add", "./", "--list"], env, self.root)
        self.assertEqual(code, 0, out)
        for name in ("note-tidy", "garden-check", "garden-check-soil"):
            self.assertIn(name, out)
        code, out = run(self.CLI + ["add", "./", "-g", "-a", "claude-code", "-y", "--copy", "--skill", "note-tidy"],
                        env, self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue((home / ".claude" / "skills" / "note-tidy" / "SKILL.md").is_file(), out)
        code, out = run(self.CLI + ["add", "./", "-g", "-a", "claude-code", "-y", "--copy", "--skill",
                                    "garden-check", "garden-check-soil"], env, self.root)
        self.assertEqual(code, 0, out)
        self.assertTrue((home / ".claude" / "skills" / "garden-check-soil" / "references" / "_shared" / "scale.md").is_file())

    def test_the_readme_suite_wildcard_installs_the_suite_and_nothing_else(self):
        # README: npx skills add amirdallal/checked-skills --skill webaudit 'webaudit-*'. The quotes keep the shell
        # from expanding the star, so the CLI receives it as written: the same argument list as here.
        env, home = self.env()
        code, out = run(self.CLI + ["add", "./", "-g", "-a", "claude-code", "-y", "--copy", "--skill", "garden-check",
                                    "garden-check-*"], env, self.root)
        self.assertEqual(code, 0, out)
        installed = {p.parent.name for p in (home / ".claude" / "skills").glob("*/SKILL.md")}
        self.assertEqual(installed, {"garden-check", "garden-check-soil"}, out)  # note-tidy is not a suite member


if __name__ == "__main__":
    unittest.main()
