"""More of the contract, one rule per case: each mutation of the fixture pack must turn validate.py red with the given
message, never with a traceback. A few cases check the opposite: valid writing that must not be refused."""
import subprocess, unittest

from helpers import PackCase, tool

TIDY = "skills/note-tidy"
SOIL = "skills/garden-check-soil"
DESC = 'description: "Turns rough meeting notes'


def desc_line(case, new):
    old = case.read(f"{TIDY}/SKILL.md").split("\n")[2]
    case.replace(f"{TIDY}/SKILL.md", old, f'description: "{new}"')


def set_meta(**kw):
    return lambda c: c.edit_json(f"{TIDY}/skill.json", lambda m: m.update(**kw))


RED = {
    # links and files
    "absolute link": (lambda c: c.replace(f"{TIDY}/SKILL.md", "(references/style.md)", "(/etc/passwd)"),
                      "/etc/passwd is an absolute path"),
    "reference-style link outside": (lambda c: c.write(f"{TIDY}/references/style.md", c.read(f"{TIDY}/references/style.md")
                                     + "\n[scale]: ../../garden-check/SKILL.md\n"), "points outside the skill folder"),
    "html link outside": (lambda c: c.replace(f"{TIDY}/SKILL.md", "## Output", '<img src="../garden-check/x.png" alt="x">\n\n## Output'),
                          "points outside the skill folder"),
    "link from a reference file outside": (lambda c: c.write(f"{TIDY}/references/style.md", "[s](../../garden-check-soil/SKILL.md)\n"),
                                           f"{TIDY}/references/style.md:1: ../../garden-check-soil/SKILL.md points outside"),
    "missing file named in a reference": (lambda c: c.write(f"{TIDY}/references/style.md", "See [more](more.md).\n"),
                                          "more.md is referenced but does not exist"),
    "non-Python script": (lambda c: (c.write(f"{TIDY}/scripts/run.sh", "pip install requests\n"),
                                     c.replace(f"{TIDY}/SKILL.md", "## Output", "Run `scripts/run.sh`.\n\n## Output")),
                          "scripts are Python files"),
    "unreferenced script under a _shared folder": (lambda c: c.write(f"{TIDY}/scripts/_shared/x.py", "print(1)\n"),
                                                   "is never referenced from SKILL.md"),
    "script that does not parse": (lambda c: c.write(f"{TIDY}/scripts/count_words.py", "def (:\n"), "Python does not parse"),
    "non-UTF-8 reference": (lambda c: c.path(f"{TIDY}/references/style.md").write_bytes(b"caf\xe9\n"), "not UTF-8 text"),
    "folder over 2 MB": (lambda c: c.path(f"{TIDY}/assets/big.bin").write_bytes(b"0" * 2_100_000), "the budget is 2000000"),
    "SKILL.md over 20,000 bytes": (lambda c: c.replace(f"{TIDY}/SKILL.md", "## Output", "## Output\n" + "x" * 20_100),
                                   "and 20000 bytes"),
    "profile template outside assets": (lambda c: c.edit_json(f"{TIDY}/skill.json", lambda m: m["inputs"][1].update(
        template="assets/../../../pack.json")), "a profile input needs a template file under assets/"),
    "byte-order mark": (lambda c: c.path(f"{TIDY}/SKILL.md").write_bytes(b"\xef\xbb\xbf" + c.path(f"{TIDY}/SKILL.md").read_bytes()),
                        "byte-order mark"),
    "drive path": (lambda c: c.replace(f"{TIDY}/references/style.md", "Dates as", "Write to " + "D" + ":\\data\\out. Dates as"),
                   "absolute local path"),
    "heading only inside a code fence": (lambda c: c.replace(f"{TIDY}/SKILL.md", "## What it needs", "```\n## What it needs\n```"),
                                         "needs a '## What it needs' section"),
    "empty never section": (lambda c: c.replace(f"{TIDY}/SKILL.md", "- Sends the result anywhere.\n- Invents an owner for an "
                                                "action that has none: it writes \"owner: not named\".\n", ""),
                            "the '## What it never does' section is empty"),
    # frontmatter
    "angle bracket in description": (lambda c: desc_line(c, "Turns notes into <actions>. Use when someone pastes meeting notes in."),
                                     "must not contain '<' or '>'"),
    "description over 1024": (lambda c: desc_line(c, "Turns notes into actions. Use when asked. " + "x" * 1000), "it must be 60-1024"),
    "bad name": (lambda c: c.replace(f"{TIDY}/SKILL.md", "name: note-tidy", "name: note--tidy"), "must be 1-64 lowercase"),
    "reserved word inside a name": (lambda c: c.replace(f"{TIDY}/SKILL.md", "name: note-tidy", "name: claudenotes"), "reserved word"),
    "compatibility over 500": (lambda c: c.replace(f"{TIDY}/SKILL.md", "license: MIT", "license: MIT\ncompatibility: " + "y" * 501),
                               "compatibility must be text of at most 500"),
    "missing needs section": (lambda c: c.replace(f"{TIDY}/SKILL.md", "## What it needs", "## Inputs"),
                              "needs a '## What it needs' section"),
    # skill.json
    "purpose too long": (set_meta(purpose="x" * 121), "purpose must be one line of 10-120"),
    "input without a shape": (set_meta(inputs=[{"name": "x"}]), "needs name, kind"),
    "input not named in SKILL.md": (lambda c: c.edit_json(f"{TIDY}/skill.json", lambda m: m["inputs"].append(
        {"name": "glossary", "kind": "file", "required": False, "description": "Terms."})), "'glossary' must also be named"),
    "never item not in SKILL.md": (set_meta(never=["Deletes the notes."]), "must also appear under '## What it never does'"),
    "role without a suite": (set_meta(role="member"), "role is only for skills in a suite"),
    "master misnamed": (set_meta(suite="garden-check", role="master"), "the master of suite 'garden-check' must be named"),
    "duplicate changelog version": (lambda c: c.edit_json(f"{TIDY}/skill.json", lambda m: m["changelog"].append(
        dict(m["changelog"][1]))), "changelog has version 1.0.0 twice"),
    "changelog oldest first": (lambda c: c.edit_json(f"{TIDY}/skill.json", lambda m: (m["changelog"].reverse(),
                                                                                   m.update(version="1.0.0"))),
                               "changelog entries must be newest first"),
    "version not semver": (set_meta(version="1.1"), "version must be MAJOR.MINOR.PATCH"),
    "provenance without evidence": (set_meta(provenance={"status": "WROTE"}), "provenance needs evidence"),
    "invalid JSON": (lambda c: c.write(f"{TIDY}/skill.json", "{not json"), "not valid JSON"),
    # pack.json and suites
    "suite not in pack.json": (set_meta(suite="nope", role="member"), "a member of suite 'nope' must be named"),
    "category and suite clash": (lambda c: c.edit_json("pack.json", lambda p: p["categories"].update(
        {"garden-check": {"title": "X", "description": "Y"}})), "is both a category and a suite"),
    "pack.json missing a key": (lambda c: c.edit_json("pack.json", lambda p: p.pop("license")), "pack.json: needs 'license'"),
    "pack.json unknown key": (lambda c: c.edit_json("pack.json", lambda p: p.update(stars=1)), "pack.json: unknown key 'stars'"),
    "shared file that is not text": (lambda c: c.write("shared/garden-check/scale.csv", "a,b\n"), "shared files are .md or .txt"),
}

NO_TRACEBACK = {
    "suite as a list": set_meta(suite=["x"]),
    "category as a list": set_meta(category=["writing"]),
    "provenance as text": set_meta(provenance="WROTE"),
    "inputs as a number": set_meta(inputs=5),
    "never as a number": set_meta(never=5),
    "changelog as a number": set_meta(changelog=5),
    "input kind as a list": lambda c: c.edit_json(f"{TIDY}/skill.json", lambda m: m["inputs"][0].update(kind=["text"])),
    "suites as a list": lambda c: c.edit_json("pack.json", lambda p: p.update(suites=[])),
    "category as text": lambda c: c.edit_json("pack.json", lambda p: p["categories"].update(writing="x")),
    "empty description in a suite": lambda c: c.replace(f"{SOIL}/SKILL.md", c.read(f"{SOIL}/SKILL.md").split("\n")[2], "description:"),
    "non-UTF-8 shared file": lambda c: c.path("shared/garden-check/scale.md").write_bytes(b"caf\xe9\n"),
}

VALID = {
    "a user's words quoted in the description": lambda c: desc_line(
        c, "Turns rough meeting notes into decisions and actions. Use when someone says 'tidy my notes' or 'what did we decide?'."),
    "I/O in the description": lambda c: desc_line(c, "Turns rough meeting notes into decisions and actions, with no I/O. Use when "
                                                     "someone pastes notes."),
    "a script named inside a command": lambda c: c.replace(f"{TIDY}/SKILL.md", "run `scripts/count_words.py`",
                                                           "run `python scripts/count_words.py result.txt`"),
    "an example link inside a code fence": lambda c: c.replace(f"{TIDY}/SKILL.md", "## Output",
                                                               "```md\n[title](path/to/page.md)\n```\n\n## Output"),
}


class Rules(PackCase):
    def test_each_rule_turns_red(self):
        for label, (mutate, needle) in RED.items():
            with self.subTest(label):
                self.tearDown()
                self.setUp()
                mutate(self)
                out = self.assertRed(needle)
                self.assertNotIn("Traceback", out)

    def test_wrong_types_are_reported_not_crashed_on(self):
        for label, mutate in NO_TRACEBACK.items():
            with self.subTest(label):
                self.tearDown()
                self.setUp()
                mutate(self)
                code, out = self.validate()
                self.assertEqual(code, 1, out)
                self.assertNotIn("Traceback", out)
                code, out = self.build()
                self.assertNotIn("Traceback", out)

    def test_valid_writing_is_not_refused(self):
        for label, mutate in VALID.items():
            with self.subTest(label):
                self.tearDown()
                self.setUp()
                mutate(self)
                self.build()
                self.assertValid()


class Bumps(PackCase):
    def setUp(self):
        super().setUp()
        for args in (["init"], ["add", "."], ["commit", "-m", "base"]):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "init.defaultBranch=main",
                            "-c", "core.autocrlf=false", "-C", str(self.root), *args], check=True, capture_output=True)

    def test_downgrade_is_refused(self):
        self.replace(f"{TIDY}/references/style.md", "One line", "Exactly one line")
        self.edit_json(f"{TIDY}/skill.json", lambda m: (m.update(version="1.0.1"), m["changelog"].insert(
            0, {"version": "1.0.1", "date": "2026-12-15", "notes": "Older number."})))
        code, out = self.validate("--base", "main")
        self.assertEqual(code, 1, out)
        self.assertIn("its version must go above 1.1.0", out)

    def test_non_ascii_file_name_counts_as_a_change(self):
        self.write(f"{TIDY}/assets/café.md", "# Menu\n")
        code, out = self.validate("--base", "main")
        self.assertEqual(code, 1, out)
        self.assertIn("its version must go above 1.1.0", out)

    def test_a_file_moved_between_plugins_bumps_both(self):
        src = self.read(f"{TIDY}/references/style.md")
        self.path(f"{TIDY}/references/style.md").unlink()
        self.write("skills/garden-check-soil/references/style.md", src)
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True)  # staged: a rename
        code, out = self.validate("--base", "main")
        # The source skill lost a file: with rename detection on, git would list only the destination path.
        self.assertIn("skills/note-tidy/skill.json: the skill changed since main", out)
        self.assertIn("plugin 'writing' changed since main: its version must go above 1.0.0", out)
        self.assertIn("plugin 'garden-check' changed since main: its version must go above 1.0.0", out)

    def test_a_new_plugin_title_needs_a_plugin_bump(self):
        self.edit_json("pack.json", lambda p: p["categories"]["writing"].update(title="Words"))
        code, out = self.validate("--base", "main")
        self.assertIn("plugin 'writing' changed since main: its version must go above 1.0.0", out)
        self.assertNotIn("plugin 'garden-check'", out)

    def test_a_base_without_plugin_versions_asks_for_none(self):
        def drop(p):
            for entry in p["categories"].values():
                entry.pop("version")
        self.edit_json("pack.json", drop)
        for args in (["commit", "-qam", "older base"],):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-C", str(self.root), *args],
                           check=True, capture_output=True)
        self.edit_json("pack.json", lambda p: [e.update(version="1.0.0") for e in p["categories"].values()])
        self.replace(f"{TIDY}/references/style.md", "One line", "Exactly one line")
        self.edit_json(f"{TIDY}/skill.json", lambda m: (m.update(version="1.1.1"), m["changelog"].insert(
            0, {"version": "1.1.1", "date": "2026-12-17", "notes": "Clearer."})))
        code, out = self.validate("--base", "main")
        self.assertNotIn("plugin 'writing'", out)

    def test_evals_only_change_needs_no_bump(self):
        self.edit_json("evals/note-tidy.json", lambda e: e["should_trigger"].append("Summarise the actions"))
        code, out = self.validate("--base", "main")
        self.assertEqual(code, 0, out)


class NewSkillInputs(PackCase):
    def setUp(self):
        super().setUp()
        import shutil
        from helpers import REPO
        shutil.copytree(REPO / "templates", self.root / "templates")

    def new(self, *args):
        return tool("new_skill", *args, "--root", self.root)

    def test_quotes_in_the_purpose_are_kept(self):
        code, out = self.new("plant-list", "--category", "garden", "--purpose", 'Says "hi" to every plant.')
        self.assertEqual(code, 0, out)
        self.assertIn('Says \\"hi\\" to every plant.', self.read("skills/plant-list/skill.json"))

    def test_bad_requests_create_nothing(self):
        for args in (["garden-check-x", "--category", "garden", "--purpose", "Ten chars or more.", "--suite", "garden-check",
                      "--role", "master"],
                     ["a" * 65, "--category", "garden", "--purpose", "Ten chars or more."],
                     ["note-tidy", "--category", "garden", "--purpose", "Ten chars or more."]):
            with self.subTest(args[0][:20]):
                code, out = self.new(*args)
                self.assertEqual(code, 2, out)
        self.assertFalse(self.path("skills/garden-check-x").exists())


if __name__ == "__main__":
    unittest.main()
