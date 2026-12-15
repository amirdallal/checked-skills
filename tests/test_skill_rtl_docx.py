"""skills/rtl-docx/scripts/check_rtl.py on minimal .docx files built here with zipfile (no binary fixtures). The
alignment rule encodes a measurement: Word 16 shows a bidi paragraph with jc=right as left-aligned."""
import os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

from helpers import REPO

SCRIPT = REPO / "skills" / "rtl-docx" / "scripts" / "check_rtl.py"
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
HEB = "שלום"
ARABIC = "مرحبا"


def para(ppr="<w:bidi/>", rpr="<w:rtl/>", text=HEB):
    return f"<w:p><w:pPr>{ppr}</w:pPr><w:r><w:rPr>{rpr}</w:rPr><w:t>{text}</w:t></w:r></w:p>"


def docx(body, styles=None, extra=None):
    tmp = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
    tmp.close()
    with zipfile.ZipFile(tmp.name, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{body}</w:body></w:document>")
        if styles is not None:
            z.writestr("word/styles.xml", f"<w:styles {NS}>{styles}</w:styles>")
        for name, xml in (extra or {}).items():
            z.writestr(name, xml)
    return tmp.name


def check(path, *args):
    try:
        r = subprocess.run([sys.executable, str(SCRIPT), path, *args], capture_output=True, text=True,
                           encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return r.returncode, r.stdout + r.stderr
    finally:
        os.unlink(path)


class CheckRtl(unittest.TestCase):
    def test_a_correct_paragraph_passes_strict(self):
        rpr = '<w:b/><w:bCs/><w:sz w:val="32"/><w:szCs w:val="32"/><w:rtl/>'
        code, out = check(docx(para(rpr=rpr) + para(ppr='<w:bidi/><w:jc w:val="left"/>')), "--strict")
        self.assertEqual(code, 0, out)
        self.assertIn("0 error(s), 0 warning(s)", out)

    def test_jc_right_or_end_in_a_bidi_paragraph_is_flagged(self):
        body = para(ppr='<w:bidi/><w:jc w:val="right"/>') + para(ppr='<w:bidi/><w:jc w:val="end"/>')
        code, out = check(docx(body), "--strict")
        self.assertEqual(code, 1, out)
        self.assertIn('paragraph 1: warning: bidi paragraph aligned "right"', out)
        self.assertIn('paragraph 2: warning: bidi paragraph aligned "end"', out)

    def test_allow_left_keeps_a_deliberate_left_paragraph_passing(self):
        code, out = check(docx(para() + para(ppr='<w:bidi/><w:jc w:val="right"/>')), "--strict", "--allow-left")
        self.assertEqual(code, 0, out)
        self.assertIn("paragraph 2: note:", out)
        self.assertIn("0 warning(s), 1 note(s)", out)

    def test_missing_bidi_is_an_error_for_hebrew_and_arabic(self):
        code, out = check(docx(para(ppr="") + para(ppr="", text=ARABIC)))
        self.assertEqual(code, 1, out)
        self.assertEqual(out.count("without w:bidi"), 2, out)

    def test_bidi_from_the_style_chain_or_doc_defaults_counts(self):
        styles = ('<w:style w:type="paragraph" w:styleId="Base"><w:pPr><w:bidi/></w:pPr></w:style>'
                  '<w:style w:type="paragraph" w:styleId="Heading1"><w:basedOn w:val="Base"/></w:style>')
        body = para(ppr='<w:pStyle w:val="Heading1"/>')
        code, out = check(docx(body, styles))
        self.assertEqual(code, 0, out)
        defaults = '<w:docDefaults><w:pPrDefault><w:pPr><w:bidi/></w:pPr></w:pPrDefault></w:docDefaults>'
        code, out = check(docx(para(ppr=""), defaults))
        self.assertEqual(code, 0, out)

    def test_jc_right_inherited_from_a_style_is_caught(self):
        styles = ('<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
                  '<w:pPr><w:bidi/><w:jc w:val="right"/></w:pPr></w:style>')
        code, out = check(docx(para(ppr=""), styles), "--strict")
        self.assertEqual(code, 1, out)
        self.assertIn('aligned "right"', out)

    def test_formatting_without_its_complex_script_twin_warns(self):
        rpr = '<w:b/><w:i/><w:sz w:val="32"/><w:rtl/>'
        code, out = check(docx(para(rpr=rpr)))
        self.assertEqual(code, 0, out)
        for twin in ("w:bCs", "w:iCs", "w:szCs"):
            self.assertIn(f"without {twin}", out)
        code, out = check(docx(para(rpr=rpr)), "--strict")
        self.assertEqual(code, 1, out)

    def test_size_twin_with_a_different_value_warns_and_bold_off_does_not(self):
        rpr = '<w:b w:val="0"/><w:sz w:val="32"/><w:szCs w:val="22"/><w:rtl/>'
        code, out = check(docx(para(rpr=rpr)))
        self.assertIn("w:szCs 22 differs from w:sz 32", out)
        self.assertNotIn("without w:bCs", out)

    def test_a_run_without_rtl_warns_and_an_english_run_is_ignored(self):
        body = ("<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:t>" + HEB + "</w:t></w:r>"
                '<w:r><w:rPr><w:b/></w:rPr><w:t>office@example.com</w:t></w:r></w:p>')
        code, out = check(docx(body))
        self.assertIn("lacks w:rtl", out)
        self.assertNotIn("office@example.com", out)

    def test_an_unmirrored_table_with_rtl_text_warns(self):
        cell = f"<w:tc>{para()}</w:tc>"
        plain = f"<w:tbl><w:tblPr/><w:tr>{cell}</w:tr></w:tbl>"
        mirrored = f"<w:tbl><w:tblPr><w:bidiVisual/></w:tblPr><w:tr>{cell}</w:tr></w:tbl>"
        code, out = check(docx(plain + mirrored))
        self.assertEqual(out.count("without w:bidiVisual"), 1, out)
        self.assertIn("table 1: warning", out)

    def test_headers_are_checked_and_english_only_documents_are_clean(self):
        header = f"<w:hdr {NS}>{para(ppr='')}</w:hdr>"
        code, out = check(docx("<w:p><w:r><w:t>Hello</w:t></w:r></w:p>", extra={"word/header1.xml": header}))
        self.assertEqual(code, 1, out)
        self.assertIn("word/header1.xml: paragraph 1: error", out)
        code, out = check(docx("<w:p><w:pPr><w:jc w:val=\"right\"/></w:pPr><w:r><w:t>Hello</w:t></w:r></w:p>"))
        self.assertEqual(code, 0, out)

    def test_an_english_paragraph_quoting_a_hebrew_name_passes(self):
        body = f"<w:p><w:r><w:t>Signed by </w:t></w:r><w:r><w:t>{HEB}</w:t></w:r><w:r><w:t> today.</w:t></w:r></w:p>"
        code, out = check(docx(body), "--strict")
        self.assertEqual(code, 0, out)

    def test_twin_switched_off_or_rtl_switched_off_is_caught(self):
        body = para(rpr='<w:b/><w:bCs w:val="0"/><w:rtl/>') + para(rpr='<w:rtl w:val="0"/>')
        code, out = check(docx(body))
        self.assertIn("paragraph 1: warning: bold set (w:b) on a w:rtl run without w:bCs", out)
        self.assertIn("paragraph 2: warning: a run with right-to-left letters lacks w:rtl", out)

    def test_the_twin_rule_follows_the_run_not_its_letters(self):
        latin_rtl = "<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:sz w:val=\"48\"/><w:rtl/></w:rPr><w:t>Acme</w:t></w:r></w:p>"
        hebrew_ltr = f'<w:p><w:r><w:rPr><w:b/><w:sz w:val="48"/></w:rPr><w:t>{HEB} Acme</w:t></w:r></w:p>'
        code, out = check(docx(para() + latin_rtl + hebrew_ltr))
        self.assertIn('size set (w:sz) on a w:rtl run without w:szCs: Word does not apply it to this run: "Acme"', out)
        self.assertNotIn("paragraph 3: warning: bold", out)

    def test_run_settings_are_inherited_from_defaults_and_styles(self):
        styles = ('<w:docDefaults><w:rPrDefault><w:rPr><w:rtl/></w:rPr></w:rPrDefault>'
                  '<w:pPrDefault><w:pPr><w:bidi/></w:pPr></w:pPrDefault></w:docDefaults>'
                  '<w:style w:type="paragraph" w:styleId="Big"><w:rPr><w:b/><w:bCs/><w:sz w:val="40"/></w:rPr></w:style>'
                  '<w:style w:type="character" w:styleId="Strong"><w:rPr><w:i/></w:rPr></w:style>')
        plain = para(ppr="", rpr="")
        big = para(ppr='<w:pStyle w:val="Big"/>', rpr="")
        strong = para(ppr="", rpr='<w:rStyle w:val="Strong"/>')
        code, out = check(docx(plain + big + strong, styles))
        self.assertNotIn("lacks w:rtl", out)
        self.assertNotIn("without w:bCs", out)
        self.assertIn("paragraph 2: warning: size set (w:sz) on a w:rtl run without w:szCs", out)
        self.assertIn("paragraph 3: warning: italic set (w:i) on a w:rtl run without w:iCs", out)

    def test_text_boxes_are_checked_once_and_do_not_flag_their_anchor(self):
        mc = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
        box = f"<w:txbxContent>{para(ppr='')}</w:txbxContent>"
        body = (f"<w:p><w:r><w:t>Anchor text</w:t></w:r><w:r><mc:AlternateContent {mc}>"
                f"<mc:Choice Requires=\"wps\"><w:drawing>{box}</w:drawing></mc:Choice>"
                f"<mc:Fallback><w:pict>{box}</w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>")
        code, out = check(docx(body))
        self.assertEqual(out.count("without w:bidi"), 1, out)
        self.assertNotIn("Anchor", out)

    def test_an_outer_table_is_judged_by_its_own_cells(self):
        inner = f"<w:tbl><w:tblPr><w:bidiVisual/></w:tblPr><w:tr><w:tc>{para()}</w:tc></w:tr></w:tbl>"
        outer = f"<w:tbl><w:tblPr/><w:tr><w:tc>{inner}<w:p/></w:tc></w:tr></w:tbl>"
        code, out = check(docx(outer), "--strict")
        self.assertEqual(code, 0, out)

    def test_arabic_digits_alone_are_not_letters(self):
        body = "<w:p><w:pPr><w:bidi/></w:pPr>" + f"<w:r><w:rPr><w:rtl/></w:rPr><w:t>{ARABIC} </w:t></w:r>" \
               "<w:r><w:t>١٢٣،</w:t></w:r></w:p>"
        code, out = check(docx(body), "--strict")
        self.assertEqual(code, 0, out)

    def test_strict_open_xml_exits_2_and_no_rtl_text_says_so(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
        tmp.close()
        with zipfile.ZipFile(tmp.name, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://purl.oclc.org/ooxml/wordprocessingml/main"/>')
        code, out = check(tmp.name)
        self.assertEqual(code, 2, out)
        self.assertIn("Strict Open XML", out)
        code, out = check(docx("<w:p><w:r><w:t>Hello</w:t></w:r></w:p>"))
        self.assertIn("no right-to-left text found", out)

    def test_not_a_docx_exits_2(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".docx", delete=False)
        tmp.write(b"not a zip")
        tmp.close()
        code, out = check(tmp.name)
        self.assertEqual(code, 2, out)


if __name__ == "__main__":
    unittest.main()
