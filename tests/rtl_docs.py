"""Minimal .docx files for the rtl-docx tests, built with zipfile (no binary fixtures), and the skill's two scripts."""
import os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

from helpers import REPO

SCRIPTS = REPO / "skills" / "rtl-docx" / "scripts"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = f'xmlns:w="{W_NS}"'
HEB = "שלום"
ARABIC = "مرحبا"
MARKS = "\u200e\u200f\u061c"  # the invisible direction marks: left-to-right, right-to-left, Arabic letter
THEME = "word/theme/theme1.xml"


def defaults(rpr="", ppr=""):
    return (f"<w:docDefaults><w:rPrDefault><w:rPr>{rpr}</w:rPr></w:rPrDefault>"
            f"<w:pPrDefault><w:pPr>{ppr}</w:pPr></w:pPrDefault></w:docDefaults>")


def lang(tag):
    return f'<w:lang w:bidi="{tag}"/>'


HEBREW, ARABIC_SA, NO_LANGUAGE = defaults(lang("he-IL")), defaults(lang("ar-SA")), defaults()


def run_xml(text=HEB, rpr="<w:rtl/>"):
    return f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def para(ppr="<w:bidi/>", rpr="<w:rtl/>", text=HEB):
    return f"<w:p><w:pPr>{ppr}</w:pPr>{run_xml(text, rpr)}</w:p>"


def table(cell, tblpr=""):
    return f"<w:tbl><w:tblPr>{tblpr}</w:tblPr><w:tr><w:tc>{cell}</w:tc></w:tr></w:tbl>"


def theme(latin="Calibri", cs="", hebrew="David"):
    face = f'<a:latin typeface="{latin}"/><a:cs typeface="{cs}"/><a:font script="Hebr" typeface="{hebrew}"/>'
    return {THEME: '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:fontScheme>'
                   f"<a:majorFont>{face}</a:majorFont><a:minorFont>{face}</a:minorFont></a:fontScheme></a:theme>"}


def docx(body, styles=HEBREW, extra=None, path=None):
    """A .docx file. Unless told otherwise, its defaults say the right-to-left text is Hebrew."""
    if path is None:
        handle, path = tempfile.mkstemp(suffix=".docx")
        os.close(handle)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{body}</w:body></w:document>")
        if styles is not None:
            z.writestr("word/styles.xml", f"<w:styles {NS}>{styles}</w:styles>")
        for name, xml in (extra or {}).items():
            z.writestr(name, xml)
    return str(path)


def script(name, *args, folder=SCRIPTS):
    r = subprocess.run([sys.executable, str(Path(folder) / name), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout + r.stderr


def check(path, *args):
    """Run check_rtl.py on a file and delete the file."""
    try:
        return script("check_rtl.py", path, *args)
    finally:
        os.unlink(path)


class FixCase(unittest.TestCase):
    """Builds IN.docx in a temporary folder, runs fix_rtl.py into OUT.docx and reads the result."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.src, self.out = self.dir / "in.docx", self.dir / "out.docx"

    def fix(self, body=None, styles=HEBREW, extra=None, args=()):
        if body is not None:
            docx(body, styles, extra, self.src)
        return script("fix_rtl.py", self.src, self.out, *args)

    def fixed(self, body, styles=HEBREW, extra=None, args=(), clean=True):
        """The document.xml after a repair that must succeed and leave the checker with nothing to say."""
        code, out = self.fix(body, styles, extra, args)
        self.assertEqual(code, 0, out)
        if clean:
            code, said = script("check_rtl.py", self.out, "--strict")
            self.assertEqual(code, 0, said)
        return self.part(self.out)

    @staticmethod
    def part(path, name="word/document.xml"):
        with zipfile.ZipFile(path) as z:
            return z.read(name).decode("utf-8")

    def assertRefused(self, result, why):
        code, out = result
        self.assertEqual(code, 2, out)
        self.assertIn("nothing written", out)
        self.assertIn(why, out)
        self.assertFalse(self.out.exists())
