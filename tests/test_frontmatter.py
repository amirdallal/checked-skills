"""The frontmatter reader accepts the portable subset of YAML and refuses everything else with a line number."""
import sys, unittest

from helpers import TOOLS

sys.path.insert(0, str(TOOLS))
from skillpack.frontmatter import FrontmatterError, parse  # noqa: E402


def doc(*lines):
    return "\n".join(["---", *lines, "---", "", "# Body"]) + "\n"


class FrontmatterTest(unittest.TestCase):
    def test_plain_quoted_and_metadata(self):
        fields, body, line = parse(doc("name: demo", 'description: "Says: hi, \\"quoted\\""', "license: 'It''s MIT'",
                                       "metadata:", "  author: Someone", "  version: '1.0'"))
        self.assertEqual(fields["name"], "demo")
        self.assertEqual(fields["description"], 'Says: hi, "quoted"')
        self.assertEqual(fields["license"], "It's MIT")
        self.assertEqual(fields["metadata"], {"author": "Someone", "version": "1.0"})
        self.assertIn("# Body", body)
        self.assertEqual(line, 9)

    def test_crlf_file_reads_the_same(self):
        fields, _, _ = parse(doc("name: demo", "license: MIT").replace("\n", "\r\n"))
        self.assertEqual(fields, {"name": "demo", "license": "MIT"})

    def refused(self, text, line, needle):
        with self.assertRaises(FrontmatterError) as cm:
            parse(text)
        self.assertEqual(cm.exception.line, line, str(cm.exception))
        self.assertIn(needle, str(cm.exception))

    def test_missing_fences(self):
        self.refused("name: demo\n", 1, "must start")
        self.refused("---\nname: demo\n", 1, "no closing")

    def test_unquoted_colon_is_refused(self):
        self.refused(doc("description: Does this: and that"), 2, "quote this value")

    def test_bare_boolean_and_number_are_refused(self):
        self.refused(doc("license: yes"), 2, "boolean")
        self.refused(doc("metadata:", "  version: 1.0"), 3, "number")

    def test_lists_block_scalars_and_deep_nesting_are_refused(self):
        self.refused(doc("allowed-tools:", "  - Read"), 3, "not a 'key: value' line")
        self.refused(doc("description: >", "  folded"), 2, "quote this value")
        self.refused(doc("metadata:", "  a:", "    b: c"), 3, "deeper")

    def test_duplicates_and_tabs_are_refused(self):
        self.refused(doc("name: a", "name: b"), 3, "duplicate")
        self.refused(doc("name:\ta"), 2, "tabs")

    def test_bad_escapes_are_refused(self):
        self.refused(doc('description: "a \\n b"'), 2, "unsupported escape")
        self.refused(doc('description: "a " b"'), 2, "must be escaped")


if __name__ == "__main__":
    unittest.main()
