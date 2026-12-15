"""evals/REGISTRATION.md: the SHA-256 of every protocol and prompt file as committed at registration. The public
history starts from one commit, so these hashes, not git log, are what shows the files were not changed afterwards."""
import hashlib, shutil, sys, tempfile
from pathlib import Path
from types import SimpleNamespace

from helpers import REPO, TOOLS, PackCase

sys.path.insert(0, str(TOOLS))
from skillpack import checks_evals  # noqa: E402

RECORD = "evals/REGISTRATION.md"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class RegistrationRecord(PackCase):
    def register(self, *rels):
        self.write(RECORD, "# Registration\n\n```text\n" +
                   "".join(f"{sha(self.path(r))}  {r}\n" for r in rels) + "```\n")

    def test_no_record_no_check(self):
        self.assertFalse(self.path(RECORD).exists())
        self.assertValid()

    def test_a_registered_file_must_keep_its_bytes(self):
        self.register("evals/PROTOCOL.md")
        self.assertValid()
        self.replace("evals/PROTOCOL.md", "Call limit: 8.", "Call limit: 8. ")  # one byte, every lock still holds
        self.assertRed("evals/PROTOCOL.md: SHA-256 is",
                       "but evals/REGISTRATION.md registered", "the file changed after it was registered")

    def test_a_registered_file_cannot_vanish(self):
        self.write("evals/heldout-v2/note-tidy.json", "{}\n")
        self.register("evals/PROTOCOL.md", "evals/heldout-v2/note-tidy.json")
        self.path("evals/heldout-v2/note-tidy.json").unlink()
        self.assertRed("evals/heldout-v2/note-tidy.json: is missing, but evals/REGISTRATION.md registers it")

    def test_every_protocol_must_be_registered(self):
        self.register("evals/PROTOCOL.md")
        self.write("evals/PROTOCOL-v2.md", self.read("evals/PROTOCOL.md"))
        self.assertRed("evals/PROTOCOL-v2.md: is a protocol, but evals/REGISTRATION.md does not register it")

    def test_every_prompt_file_of_a_registered_folder_is_listed(self):
        for n in ("note-tidy", "garden-check"):
            self.write(f"evals/heldout-v2/{n}.json", "{}\n")
        self.register("evals/PROTOCOL.md", "evals/heldout-v2/note-tidy.json")  # a line left out
        self.assertRed("evals/heldout-v2/garden-check.json: is a held-out prompt file, but evals/REGISTRATION.md "
                       "does not register it")

    def test_a_set_a_protocol_registered_must_be_listed(self):
        self.write("evals/heldout-v3/note-tidy.json", "{}\n")  # REGISTERED_BY: v3 belongs to PROTOCOL-v2.md
        self.write("evals/PROTOCOL-v2.md", self.read("evals/PROTOCOL.md"))
        self.register("evals/PROTOCOL.md", "evals/PROTOCOL-v2.md")  # the protocols, but none of v3's files
        self.assertRed("evals/heldout-v3/note-tidy.json: is a held-out prompt file, but evals/REGISTRATION.md")

    def test_a_line_it_cannot_read_is_refused(self):
        self.register("evals/PROTOCOL.md")
        h = sha(self.path("evals/PROTOCOL.md"))
        self.write(RECORD, self.read(RECORD) + f"\n{h.upper()} *evals/heldout-v2/x.json\n")
        self.assertRed("evals/REGISTRATION.md: cannot read")

    def test_an_empty_record_is_refused(self):
        self.write(RECORD, "# Registration\n\nNothing yet.\n")
        self.assertRed("evals/REGISTRATION.md: registers no file")


class ThisPacksRecord(PackCase):
    """The real pack: both protocols, every v2 and v3 prompt file and the v3 README are registered, and one changed byte
    in a copy of a v3 prompt is caught."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "evals-copy"
        (self.root / "evals").mkdir(parents=True)
        for p in [RECORD, *(f.relative_to(REPO).as_posix() for f in (REPO / "evals").glob("PROTOCOL*.md"))]:
            shutil.copyfile(REPO / p, self.root / p)
        for folder in ("heldout-v2", "heldout-v3"):
            shutil.copytree(REPO / "evals" / folder, self.root / "evals" / folder)

    def problems(self):
        out = []
        checks_evals.check_registration(SimpleNamespace(root=self.root), out)
        return out

    def test_everything_registered_matches(self):
        text = (REPO / RECORD).read_text(encoding="utf-8")
        listed = {rel for _, rel in checks_evals.REGISTERED_LINE.findall(text)}
        want = {"evals/PROTOCOL.md", "evals/PROTOCOL-v2.md", "evals/heldout-v3/README.md"}
        want |= {f"evals/{d}/{f.name}" for d in ("heldout-v2", "heldout-v3") for f in (REPO / "evals" / d).glob("*.json")}
        self.assertEqual(listed, want)
        self.assertEqual(self.problems(), [])

    def test_one_changed_byte_in_a_v3_prompt_is_caught(self):
        p = self.root / "evals/heldout-v3/sign-off-check.json"
        data = bytearray(p.read_bytes())
        data[data.index(b"?")] = ord("!")
        p.write_bytes(bytes(data))
        out = self.problems()
        self.assertEqual(len(out), 1, out)
        self.assertEqual(out[0][0], "evals/heldout-v3/sign-off-check.json")
        self.assertIn("the file changed after it was registered", out[0][1])
