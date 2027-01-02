"""skills/rtl-docx/scripts/fix_rtl.py never damages a file: what it keeps, what it refuses, what it compares."""
import contextlib, io, re, shutil, sys, unittest, zipfile
from unittest import mock

from rtl_docs import (ARABIC, HEB, HEBREW, MARKS, NO_LANGUAGE, NS, SCRIPTS, W_NS, FixCase, defaults, docx, para, run_xml,
                      script)

sys.path.insert(0, str(SCRIPTS))
import fix_rtl  # noqa: E402
import rtl_edit  # noqa: E402

RELATIONSHIPS = "http://schemas.openxmlformats.org/package/2006/relationships"


class Kept(FixCase):
    # what an XML writer would lose or rewrite: unused prefixes named by mc:Ignorable, a comment, quotes, CDATA, entities
    ROOT = (f"<?xml version='1.0' encoding='UTF-8' standalone='yes'?>\r\n<w:document {NS} "
            'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
            'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14"><w:body>')
    BODY = (f"<!-- kept --><w:p w14:paraId='0A'><w:r><w:t xml:space=\"preserve\"> {HEB}  &amp; <![CDATA[<b>]]>&#x5D0; </w:t>"
            f"<w:tab/><w:br/><w:instrText> PAGE </w:instrText></w:r></w:p>")

    def build(self, document, names=("word/media/image1.bin",)):
        docx("", path=self.src, extra={n: bytes(range(256)) for n in names})
        with zipfile.ZipFile(self.src) as z:
            files = [(i, z.read(i)) for i in z.infolist()]
        with zipfile.ZipFile(self.src, "w", zipfile.ZIP_DEFLATED) as z:
            z.comment = b"note"
            for i, data in files:
                z.writestr(i, document.encode("utf-8") if i.filename == "word/document.xml" else data)

    def test_only_the_settings_are_spliced_in_and_every_other_byte_stays(self):
        original = self.ROOT + self.BODY + "</w:body></w:document>\n"
        self.build(original)
        code, out = self.fix()
        self.assertEqual(code, 0, out)
        with zipfile.ZipFile(self.src) as a, zipfile.ZipFile(self.out) as b:
            self.assertEqual(a.namelist(), b.namelist())
            self.assertEqual(b.comment, b"note")
            for i in a.infolist():
                j = b.getinfo(i.filename)
                self.assertEqual((i.date_time, i.compress_type), (j.date_time, j.compress_type))
                if i.filename != "word/document.xml":
                    self.assertEqual(a.read(i), b.read(j), i.filename)
            fixed = b.read("word/document.xml").decode("utf-8")
        added = "<w:pPr><w:bidi/></w:pPr>", "<w:rPr><w:rtl/></w:rPr>"
        for piece in added:
            self.assertEqual(fixed.count(piece), 1, fixed)
            fixed = fixed.replace(piece, "")
        self.assertEqual(fixed, original)

    def test_another_prefix_for_the_word_namespace_is_followed(self):
        document = self.ROOT + para(ppr="", rpr="<w:b/>") + "</w:body></w:document>"
        self.build(document.replace("w:", "x:").replace("xmlns:w=", "xmlns:x="))
        code, out = self.fix()
        self.assertEqual(code, 0, out)
        self.assertIn("<x:pPr><x:bidi/></x:pPr><x:r><x:rPr><x:b/><x:bCs/><x:rtl/></x:rPr>", self.part(self.out))

    def test_offsets_hold_after_a_byte_order_mark_and_wide_characters(self):
        document = "\ufeff" + self.ROOT + para(text=f"\U0001F600 {HEB}") + para(ppr="") + "</w:body></w:document>"
        self.build(document)
        code, out = self.fix()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.part(self.out), document.replace("<w:pPr></w:pPr>", "<w:pPr><w:bidi/></w:pPr>"))

    def test_new_settings_go_before_extension_elements(self):
        self.build(self.ROOT + para(rpr="<w:b/><w14:glow/>") + "</w:body></w:document>")
        code, out = self.fix()
        self.assertEqual(code, 0, out)
        self.assertIn("<w:b/><w:bCs/><w:rtl/><w14:glow/>", self.part(self.out))

    def test_deleted_text_and_folder_entries_are_kept(self):
        deleted = f'<w:del w:id="1" w:author="a"><w:r><w:delText>{HEB}</w:delText></w:r></w:del>'
        docx(para(ppr="") + f"<w:p>{deleted}</w:p>", path=self.src)
        with zipfile.ZipFile(self.src, "a") as z:
            z.writestr(zipfile.ZipInfo("word/media/"), b"")
        code, out = self.fix()
        self.assertEqual(code, 0, out)
        self.assertIn(deleted, self.part(self.out))
        with zipfile.ZipFile(self.out) as z:
            self.assertIn("word/media/", z.namelist())

    def test_deep_nesting_is_not_a_crash(self):
        deep = 5000
        xml = self.fix("<w:sdt>" * deep + para(ppr="") + "</w:sdt>" * deep)
        self.assertEqual(xml[0], 0, xml[1])
        self.assertEqual(script("check_rtl.py", self.out, "--strict")[0], 0)

    def test_the_input_is_never_written_to(self):
        docx(para(ppr=""), path=self.src)
        before = self.src.read_bytes()
        self.fix()
        self.assertEqual(self.src.read_bytes(), before)

    def test_it_runs_from_a_copied_skill_folder_and_leaves_no_cache_there(self):
        folder = self.dir / "installed"
        shutil.copytree(SCRIPTS, folder, ignore=shutil.ignore_patterns("__pycache__"))
        docx(para(ppr=""), path=self.src)
        self.assertEqual(script("fix_rtl.py", self.src, self.out, folder=folder)[0], 0)
        self.assertEqual(script("check_rtl.py", self.out, "--strict", folder=folder)[0], 0)
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         ["check_rtl.py", "fix_rtl.py", "rtl_edit.py", "rtl_model.py", "rtl_rules.py"])


class Refusals(FixCase):
    def test_an_existing_file_is_never_overwritten_the_input_included(self):
        docx(para(ppr=""), path=self.src)
        before = self.src.read_bytes()
        for target in (self.src, self.dir / "other.docx"):
            if target != self.src:
                target.write_bytes(b"mine")
            code, out = script("fix_rtl.py", self.src, target)
            self.assertEqual(code, 2, out)
            self.assertIn("exists; name a new file", out)
        self.assertEqual(self.src.read_bytes(), before)
        self.assertEqual((self.dir / "other.docx").read_bytes(), b"mine")
        with self.assertRaises(FileExistsError):  # also when the file appears after the first look
            fix_rtl.write_new(self.dir / "other.docx", b"x")

    def test_a_signed_file(self):
        self.assertRefused(self.fix(para(ppr=""), extra={"_xmlsignatures/sig1.xml": "<x/>"}), "digitally signed")

    def test_a_signed_file_whose_signature_has_another_name(self):
        # a package finds its signature by this relationship; the name of the part is free
        for rels in ("_rels/.rels", "_RELS/.rels"):
            for kind, code in (("digital-signature/origin", 2), ("metadata/core-properties", 0)):
                with self.subTest(rels, kind=kind):
                    self.out = self.dir / f"{len(list(self.dir.iterdir()))}.docx"
                    xml = (f'<Relationships xmlns="{RELATIONSHIPS}"><Relationship Id="r1" Target="/other/part.x" '
                           f'Type="{RELATIONSHIPS}/{kind}"/></Relationships>')
                    result = self.fix(para(ppr=""), extra={rels: xml})
                    self.assertEqual(result[0], code, result[1])
                    if code:
                        self.assertRefused(result, "digitally signed")

    def test_an_encrypted_or_old_doc_file(self):
        self.src.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(600))
        self.assertRefused(self.fix(), "password-protected")

    def test_a_zip_with_an_encrypted_entry(self):
        docx(para(ppr=""), path=self.src)
        raw = bytearray(self.src.read_bytes())
        raw[raw.rindex(b"PK\x01\x02") + 8] |= 1
        self.src.write_bytes(raw)
        self.assertRefused(self.fix(), "it is encrypted")

    def test_unreadable_files(self):
        self.src.write_bytes(b"not a zip")
        self.assertRefused(self.fix(), "not a zip file")
        self.assertRefused(self.fix("<w:p>"), "mismatched tag")
        self.src.unlink()
        self.assertRefused(self.fix(), "No such file")
        with zipfile.ZipFile(self.src, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://purl.oclc.org/ooxml/wordprocessingml/main"/>')
        self.assertRefused(self.fix(), "Strict Open XML")

    def test_a_doctype_is_refused_in_any_encoding_by_both_scripts(self):
        for encoding in ("utf-8", "utf-16"):
            with self.subTest(encoding):
                header = f'<?xml version="1.0" encoding="{encoding}"?><!DOCTYPE x []><w:hdr {NS}/>'.encode(encoding)
                self.assertRefused(self.fix(para(), extra={"word/header1.xml": header}), "DOCTYPE")
                code, out = script("check_rtl.py", self.src)
                self.assertEqual(code, 2, out)
                self.assertIn("DOCTYPE", out)

    def test_a_failed_write_leaves_no_file_behind(self):
        with self.assertRaises(TypeError):
            fix_rtl.write_new(self.out, "not bytes")
        self.assertFalse(self.out.exists())

    def test_two_parts_with_one_name(self):
        docx(para(ppr=""), path=self.src, extra={"WORD/document.xml": "<x/>"})
        self.assertRefused(self.fix(), "the same name")

    def test_a_part_that_cannot_be_edited_in_place(self):
        header = f'<?xml version="1.0" encoding="UTF-16"?><w:hdr {NS}>{para(ppr="")}</w:hdr>'.encode("utf-16")
        self.assertRefused(self.fix(para(), extra={"word/header1.xml": header}), "not UTF-8")
        header = f'<hdr xmlns="{W_NS}"><p><r><t>{HEB}</t></r></p></hdr>'
        self.assertRefused(self.fix(para(), extra={"word/header1.xml": header}), "no prefix")

    def test_a_language_it_would_have_to_guess(self):
        self.assertRefused(self.fix(para(text=ARABIC), NO_LANGUAGE), "Persian, Urdu and other languages; add --lang")
        self.assertRefused(self.fix(para(text=ARABIC), HEBREW), "must be named")
        for mark in MARKS:
            self.assertRefused(self.fix(para(text=ARABIC + mark), NO_LANGUAGE), "must be named")
        # also when the need for one shows only after the direction is repaired, and when --lang names the other script
        self.assertRefused(self.fix(para("", "", ARABIC), NO_LANGUAGE), "must be named")
        self.assertRefused(self.fix(para(text=ARABIC), NO_LANGUAGE, args=("--lang", "he-IL")), "must be named")

    def test_a_language_that_is_not_one(self):
        for tag in ("ar", "persian", "en-US", 'ar-SA"/>'):
            with self.subTest(tag):
                self.assertRefused(self.fix(para(text=ARABIC), NO_LANGUAGE, args=("--lang", tag)), "with a region")

    def test_another_extension(self):
        docx(para(ppr=""), path=self.src)
        self.out = self.dir / "out.docm"
        self.assertRefused(self.fix(), "keep the extension")


class Compared(FixCase):
    """The last check before writing: verify() is given a repair that went wrong."""

    def assertCaught(self, why, change):
        docx(para('<w:spacing w:after="0"/>', '<w:rFonts w:ascii="Arial" w:cs="Arial"/>') + para(), path=self.src)
        files, _, styles = fix_rtl.read_package(self.src.read_bytes())
        after, done, _ = fix_rtl.repair(files, styles, None)
        fix_rtl.verify(files, after, {"word/document.xml"})
        self.assertTrue(done)
        broken = [(i, change(d) if i.filename == "word/document.xml" else d) for i, d in after]
        self.assertNotEqual(broken, after)
        with self.assertRaisesRegex(ValueError, why):
            fix_rtl.verify(files, broken, {"word/document.xml"})

    def test_a_repair_that_goes_wrong_is_never_written(self):
        docx(para(ppr=""), path=self.src)
        real = fix_rtl.apply
        with mock.patch.object(fix_rtl, "apply", lambda d, c: real(d, c).replace(HEB.encode(), b"x")), \
                contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(fix_rtl.run([str(self.src), str(self.out)]), 2)
        self.assertIn("the text of word/document.xml would change", said.getvalue())
        self.assertFalse(self.out.exists())

    def test_text_that_differs_is_caught(self):
        self.assertCaught("the text of word/document.xml", lambda d: d.replace(HEB.encode(), HEB[::-1].encode(), 1))
        self.assertCaught("the text of word/document.xml", lambda d: d.replace(HEB.encode(), HEB.encode() + b" ", 1))

    def test_a_setting_that_is_not_ours_is_caught(self):
        for old, new in ((b'w:after="0"', b'w:after="9"'), (b'<w:spacing w:after="0"/>', b""),
                         (b'w:ascii="Arial"', b'w:ascii="David"'), (b"<w:rtl/>", b"<w:rtl/><w:b/>"),
                         (b'<w:spacing w:after="0"/>', b'<w:spacing w:after="0"/><w:jc w:val="center"/>')):
            with self.subTest(old):
                self.assertCaught("something other than", lambda d: d.replace(old, new, 1))

    def test_a_part_that_was_not_to_be_touched_is_caught(self):
        docx(para(), path=self.src)
        files, _, _ = fix_rtl.read_package(self.src.read_bytes())
        broken = [(i, d.replace(b"<w:rtl/>", b"<w:rtl w:val='1'/>")) for i, d in files]
        with self.assertRaisesRegex(ValueError, "something other than"):
            fix_rtl.verify(files, broken, set())
        with self.assertRaisesRegex(ValueError, "list of parts"):
            fix_rtl.verify(files, files[:-1], set())

    def test_overlapping_changes_are_refused(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            rtl_edit.apply(b"abcdef", [(0, 3, 0, b"x"), (2, 4, 0, b"y")])


if __name__ == "__main__":
    unittest.main()
