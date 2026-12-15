"""What keeps a registered measurement from being changed quietly, found by outside reviews of the first measured
version: the workspace, the held-out sets, the inputs contract and interpreter caches (validator side). Each mutation
here left validate.py green before. The registration record has its own file, test_eval_registration.py."""
import json, os, shutil, subprocess, sys

from helpers import TOOLS, PackCase
from test_run_evals import GOOD

sys.path.insert(0, str(TOOLS))
from skillpack import spend, workspace  # noqa: E402

SOIL = "skills/garden-check-soil"


class EvalLocks(PackCase):
    def setUp(self):
        super().setUp()
        for name, (yes, no) in GOOD.items():
            self.write(f"evals/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")

    def write_v2(self, name, yes, no):
        self.write(f"evals/heldout-v2/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")

    def full_v2(self):
        for name in GOOD:
            self.write_v2(name, [f"{name} would you check {w}" for w in ("one", "two", "three", "four", "five")],
                          [f"{name} not this {w}" for w in ("one", "two", "three", "four", "five")])

    def test_a_registered_workspace_cannot_disappear(self):
        self.assertValid()
        shutil.rmtree(self.path("evals/workspace"))
        self.assertRed("evals/workspace: is missing or empty, but evals/PROTOCOL.md registers workspace hash")

    def test_v2_has_exactly_five_distinct_prompts_a_side(self):
        self.full_v2()
        self.assertValid()
        yes = [f"note-tidy would you check {w}" for w in ("one", "two", "three", "four", "five")]
        no = [f"note-tidy not this {w}" for w in ("one", "two", "three", "four", "five")]
        self.write_v2("note-tidy", yes[:3], no)  # shrunk to three, which the generic minimum allows
        self.assertRed("evals/heldout-v2/note-tidy.json: should_trigger needs exactly 5 different prompts")
        self.write_v2("note-tidy", yes[:3] + [yes[0]] * 2, no)  # the reviewer's mutation: the last two copy the first
        self.assertRed("should_trigger lists 'note-tidy would you check one' more than once")
        self.write_v2("note-tidy", yes, [yes[0]] + no[1:])
        self.assertRed("'note-tidy would you check one' is both a should-trigger and a should-not-trigger prompt")

    def test_a_set_the_protocol_names_cannot_vanish(self):
        self.full_v2()
        self.replace("evals/PROTOCOL.md", "Call limit: 8.", "Call limit: 8.\n\nHeadline: `evals/heldout-v2/`.")
        self.assertValid()
        shutil.rmtree(self.path("evals/heldout-v2"))
        self.assertRed("evals/heldout-v2/: is missing, but evals/PROTOCOL.md names it")
        self.replace("evals/PROTOCOL.md", "`evals/heldout-v2/`", "`evals/heldout-v9/`")
        self.assertRed("evals/PROTOCOL.md: names evals/heldout-v9/, which is not a registered held-out set")

    def test_an_unregistered_heldout_folder_is_refused(self):
        self.write("evals/heldout-v9/note-tidy.json", "{}\n")
        self.assertRed("evals/heldout-v9/: is not a registered held-out set")
        shutil.rmtree(self.path("evals/heldout-v9"))
        self.write("evals/held-out-3/note-tidy.json", "{}\n")  # any other name too
        self.assertRed("evals/held-out-3/: is not a registered held-out set")

    def test_held_out_sets_need_the_protocol(self):
        self.full_v2()
        self.assertValid()
        shutil.rmtree(self.path("evals/workspace"))  # with the workspace gone, nothing else asked for the protocol
        os.remove(self.path("evals/PROTOCOL.md"))
        self.assertRed("evals/PROTOCOL.md: file is missing: evals/heldout-v2 needs the pre-registered protocol")

    def test_a_blank_or_non_text_prompt_is_refused(self):
        self.full_v2()
        yes = [f"note-tidy would you check {w}" for w in ("one", "two", "three", "four", "five")]
        no = [f"note-tidy not this {w}" for w in ("one", "two", "three", "four", "five")]
        self.write_v2("note-tidy", yes + ["  "], no + [7])
        self.assertRed("evals/heldout-v2/note-tidy.json: should_trigger entry 6 is not a prompt")
        self.assertRed("evals/heldout-v2/note-tidy.json: should_not_trigger entry 6 is not a prompt")

    def test_whitespace_and_case_do_not_make_a_new_prompt(self):
        self.full_v2()
        yes = ["Load:Note-Tidy   1"] + [f"note-tidy would you check {w}" for w in ("two", "three", "four", "five")]
        self.write_v2("note-tidy", yes, [f"note-tidy not this {w}" for w in ("one", "two", "three", "four", "five")])
        self.assertRed("evals/heldout-v2/note-tidy.json: 'load:note-tidy 1' is also an authored prompt")

    def test_a_near_copy_is_reported_but_not_failed(self):
        self.full_v2()
        yes = ["load:note-tidy number 4"] + [f"note-tidy would you check {w}" for w in ("two", "three", "four", "five")]
        self.write_v2("note-tidy", yes, [f"note-tidy not this {w}" for w in ("one", "two", "three", "four", "five")])
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn("warning: evals/heldout-v2/note-tidy.json: 'load:note-tidy number 4' is 0.", out)
        self.assertIn("similar to 'load:note-tidy 4' in evals/", out)


class ProtocolV2(PackCase):
    """A later protocol is a new file, evals/PROTOCOL-v<n>.md. The highest one is in force: the locks and the
    cost cap read it, and the older file stays as history that no check reads."""
    write_v2, full_v2 = EvalLocks.write_v2, EvalLocks.full_v2

    def setUp(self):
        super().setUp()
        for name, (yes, no) in GOOD.items():
            self.write(f"evals/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")

    def write_v3(self, name, yes, no):
        self.write(f"evals/heldout-v3/{name}.json", json.dumps({"should_trigger": yes, "should_not_trigger": no}) + "\n")

    def full_v3(self):
        for name in GOOD:
            self.write_v3(name, [f"{name} v3 please look at {w}" for w in ("red", "blue", "green", "gold", "grey")],
                          [f"{name} v3 not that {w}" for w in ("red", "blue", "green", "gold", "grey")])

    def register_v2(self, text):
        self.write("evals/PROTOCOL-v2.md", self.read("evals/PROTOCOL.md").replace(
            "Stop if the estimated total spend passes $5.", "Stop if the estimated total spend passes $25.") + text)

    def test_the_highest_protocol_is_the_one_in_force(self):
        self.full_v2()
        self.assertEqual(workspace.current_protocol(self.root), "evals/PROTOCOL.md")
        self.register_v2("\nHeadline: `evals/heldout-v3/`.\n")
        self.assertEqual(workspace.current_protocol(self.root), "evals/PROTOCOL-v2.md")
        self.assertEqual(spend.protocol_cap(self.root), 25.0)  # v1's $5 is history now
        self.assertRed("evals/heldout-v3/: is missing, but evals/PROTOCOL-v2.md names it")
        self.full_v3()
        self.assertValid()
        self.replace("evals/PROTOCOL-v2.md", "Call limit: 8", "Call limit: 4")  # the locks read v2, not v1
        self.assertRed("evals/PROTOCOL-v2.md: states call limit 4")
        self.write("evals/PROTOCOL-v10.md", self.read("evals/PROTOCOL.md"))  # numeric, not text, order
        self.assertEqual(workspace.current_protocol(self.root), "evals/PROTOCOL-v10.md")

    def test_the_protocol_that_registered_v3_cannot_vanish(self):
        """Found in review of protocol v2: deleting PROTOCOL-v2.md made v1 the protocol in force (its $20 cap, no lock on
        v3) and validate.py stayed green."""
        self.full_v2()
        self.register_v2("\nHeadline: `evals/heldout-v3/`.\n")
        self.full_v3()
        self.assertValid()
        os.remove(self.path("evals/PROTOCOL-v2.md"))
        self.assertRed("evals/PROTOCOL-v2.md: file is missing: evals/heldout-v3/ was registered by it")

    def test_v3_has_five_a_side_and_refuses_a_near_copy(self):
        self.full_v2()
        self.register_v2("\nHeadline: `evals/heldout-v3/`.\n")
        self.full_v3()
        self.assertValid()
        no = [f"note-tidy v3 not that {w}" for w in ("red", "blue", "green", "gold", "grey")]
        yes = [f"note-tidy v3 please look at {w}" for w in ("red", "blue", "green", "gold", "grey")]
        self.write_v3("note-tidy", yes[:4], no)
        self.assertRed("evals/heldout-v3/note-tidy.json: should_trigger needs exactly 5 different prompts")
        self.write_v3("note-tidy", ["note-tidy would you check one"] + yes[1:], no)  # copied from v2
        self.assertRed("'note-tidy would you check one' is also a held-out prompt in evals/heldout-v2/")
        self.write_v3("note-tidy", ["note-tidy would you check one!"] + yes[1:], no)  # a near copy of v2's
        self.assertRed("evals/heldout-v3/note-tidy.json: 'note-tidy would you check one!' is 0.",
                       "a near copy, which evals/PROTOCOL-v2.md refuses in this set")
        code, out = self.validate()
        self.assertNotIn("warning: evals/heldout-v3/", out)  # a problem there, not also a warning


class InputsContract(PackCase):
    def test_empty_inputs_while_skill_md_lists_needs_is_refused(self):
        self.edit_json(f"{SOIL}/skill.json", lambda m: m.update(inputs=[]))
        self.build()
        self.assertRed(f"{SOIL}/skill.json: inputs is empty, but '## What it needs' in SKILL.md lists needs")

    def test_a_skill_that_needs_nothing_says_so(self):
        self.edit_json(f"{SOIL}/skill.json", lambda m: m.update(inputs=[]))
        self.replace(f"{SOIL}/SKILL.md", "- A description of the soil: colour, feel when wet, how fast water drains.",
                     "Nothing beyond the conversation.")
        code, out = self.build()
        self.assertEqual(code, 0, out)
        self.assertValid()
        self.edit_json(f"{SOIL}/skill.json", lambda m: m.update(inputs=[
            {"name": "soil", "kind": "text", "required": True, "description": "A description of the soil."}]))
        self.assertRed(f"{SOIL}/skill.json: inputs lists 1 input(s), but '## What it needs' in SKILL.md says")


class InterpreterCaches(PackCase):
    def git(self, *args):
        r = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args], cwd=self.root,
                           capture_output=True, text=True,
                           env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_cache_in_the_working_tree_is_ignored_but_a_committed_one_is_refused(self):
        cache = self.path("skills/note-tidy/scripts/__pycache__/helper.cpython-312.pyc")
        cache.parent.mkdir(parents=True)
        cache.write_bytes(b"\x00\x01")  # what running a script that imports a sibling leaves behind
        self.assertValid()
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("add", "-f", str(cache))
        self.git("commit", "-q", "-m", "fixture")
        self.assertRed("skills/note-tidy/scripts/__pycache__/helper.cpython-312.pyc: is a Python bytecode cache "
                       "committed to git")
