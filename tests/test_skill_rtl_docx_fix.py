"""skills/rtl-docx/scripts/fix_rtl.py: each repair, and what it leaves alone."""
import re, unittest

from rtl_docs import (ARABIC, ARABIC_SA, HEB, HEBREW, MARKS, NO_LANGUAGE, NS, FixCase, defaults, lang, para, run_xml, script,
                      table, theme)

RTL = "<w:rtl/>"
SIDE_STYLES = "".join(f'<w:style w:type="paragraph" w:styleId="{s}"><w:pPr><w:jc w:val="{s}"/></w:pPr></w:style>'
                      for s in ("left", "right"))


class Repairs(FixCase):
    def test_direction_reaches_the_paragraph_its_runs_and_their_formatting(self):
        xml = self.fixed(para(ppr="", rpr='<w:b/><w:i/><w:sz w:val="32"/>'))
        self.assertIn("<w:pPr><w:bidi/></w:pPr>", xml)
        self.assertIn('<w:b/><w:bCs/><w:i/><w:iCs/><w:sz w:val="32"/><w:szCs w:val="32"/><w:rtl/>', xml)

    def test_a_paragraph_and_run_without_any_properties(self):
        xml = self.fixed(f"<w:p><w:r><w:t>{HEB}</w:t></w:r></w:p>")
        self.assertIn(f"<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:rtl/></w:rPr><w:t>{HEB}</w:t></w:r></w:p>", xml)
        xml = self.part_after(f"<w:p><w:pPr/><w:r><w:rPr /><w:t>{HEB}</w:t></w:r></w:p>")
        self.assertIn(f"<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:rtl/></w:rPr><w:t>{HEB}</w:t></w:r></w:p>", xml)

    def part_after(self, body, **kw):
        self.out = self.dir / "second.docx"
        return self.fixed(body, **kw)

    def test_a_setting_switched_off_is_switched_on_in_place(self):
        xml = self.fixed(para(ppr='<w:bidi w:val="0"/><w:spacing w:after="0"/>', rpr='<w:rtl w:val="false"/>'))
        self.assertIn('<w:bidi/><w:spacing w:after="0"/>', xml)
        self.assertNotIn("false", xml)
        xml = self.part_after(table(para(), '<w:bidiVisual w:val="off"/><w:tblW w:w="0" w:type="auto"/>'))
        self.assertIn('<w:bidiVisual/><w:tblW w:w="0" w:type="auto"/>', xml)

    def test_new_settings_go_where_the_schema_wants_them(self):
        ppr = '<w:pStyle w:val="X"/><w:numPr/><w:spacing w:after="0"/><w:ind w:left="720"/><w:rPr><w:b/></w:rPr>'
        rpr = '<w:rFonts w:ascii="Tahoma"/><w:color w:val="FF0000"/><w:sz w:val="30"/><w:u w:val="single"/>'
        xml = self.fixed(para(ppr, rpr), NO_LANGUAGE)
        self.assertIn('<w:numPr/><w:bidi/><w:spacing w:after="0"/>', xml)
        order = re.findall(r"<w:(\w+)", xml[xml.index("<w:r>"):])
        self.assertEqual(order, ["r", "rPr", "rFonts", "color", "sz", "szCs", "u", "rtl", "lang", "t"])

    def test_an_alignment_keeps_its_side_of_the_page(self):
        cases = {'<w:jc w:val="right"/>': '<w:jc w:val="left"/>', '<w:jc w:val="end"/>': '<w:jc w:val="left"/>',
                 '<w:jc w:val="left"/>': '<w:jc w:val="right"/>', '<w:jc w:val="center"/>': '<w:jc w:val="center"/>',
                 '<w:pStyle w:val="right"/>': '<w:jc w:val="left"/>'}
        for n, (ppr, wanted) in enumerate(cases.items()):
            with self.subTest(ppr):
                self.out = self.dir / f"{n}.docx"
                self.assertIn(wanted, self.fixed(para(ppr), HEBREW + SIDE_STYLES, clean=False))

    def test_start_and_the_left_of_a_style_move_with_the_direction(self):
        for n, ppr in enumerate(('<w:jc w:val="start"/>', '<w:pStyle w:val="left"/>')):
            with self.subTest(ppr):
                self.out = self.dir / f"{n}.docx"
                self.assertEqual(self.fixed(para(ppr), HEBREW + SIDE_STYLES).count("<w:jc"), ppr.count("<w:jc"))

    def test_a_table_is_mirrored_and_keeps_its_side(self):
        xml = self.fixed(table(para(), '<w:tblStyle w:val="G"/><w:tblW w:w="0" w:type="auto"/><w:jc w:val="right"/>'))
        self.assertIn('<w:tblStyle w:val="G"/><w:bidiVisual/><w:tblW w:w="0" w:type="auto"/><w:jc w:val="left"/>', xml)

    def test_the_latin_font_is_given_to_the_right_to_left_letters(self):
        rpr = '<w:rFonts w:ascii="A &amp; B" w:hAnsi="Tahoma" w:eastAsia="SimSun"/>' + RTL
        self.assertIn('<w:rFonts w:cs="A &amp; B" w:ascii="A &amp; B" w:hAnsi="Tahoma" w:eastAsia="SimSun"/>',
                      self.fixed(para(rpr=rpr)))

    def test_a_theme_font_gets_its_theme_partner(self):
        half = defaults('<w:rFonts w:asciiTheme="majorHAnsi"/>' + lang("he-IL"))
        self.assertIn('<w:rFonts w:cstheme="majorBidi"/>', self.fixed(para(), half, theme()))

    def test_hebrew_gets_hebrew_and_keeps_the_latin_language(self):
        xml = self.fixed(para(rpr=RTL + '<w:lang w:val="en-GB"/>') + para(rpr=RTL + lang("ar-SA")), ARABIC_SA)
        self.assertIn('<w:lang w:bidi="he-IL" w:val="en-GB"/>', xml)
        self.assertNotIn("ar-SA", xml)

    def test_arabic_letters_get_the_language_the_user_names(self):
        for tag in ("fa-IR", "ur-PK", "ar-EG"):
            with self.subTest(tag):
                self.out = self.dir / f"{tag}.docx"
                self.assertIn(lang(tag), self.fixed(para(text=ARABIC), NO_LANGUAGE, args=("--lang", tag)))

    def test_a_named_language_goes_only_to_text_of_its_script(self):
        xml = self.fixed(para() + para(text=ARABIC), NO_LANGUAGE, args=("--lang", "fa-IR"))
        self.assertEqual(re.findall(r'w:bidi="([\w-]+)"', xml), ["he-IL", "fa-IR"])

    def test_a_language_without_a_region_gets_one_without_being_asked(self):
        self.assertIn(lang("fa-IR"), self.fixed(para(text=ARABIC), defaults(lang("fa"))))

    def test_a_named_language_does_not_replace_another_one_that_lacks_only_its_region(self):
        body = para(text=ARABIC) + para(rpr=RTL + lang("ur"), text=ARABIC) + para(rpr=RTL + lang("fa"), text=ARABIC)
        xml = self.fixed(body, NO_LANGUAGE, args=("--lang", "fa-AF"))
        self.assertEqual(re.findall(r'w:bidi="([\w-]+)"', xml), ["fa-AF", "ur-PK", "fa-AF"])

    def test_a_language_is_filled_in_beside_a_direction_mark(self):
        for n, mark in enumerate(MARKS):
            for text, styles, args, tag in ((HEB, ARABIC_SA, (), "he-IL"), (ARABIC, NO_LANGUAGE, ("--lang", "fa-IR"), "fa-IR")):
                with self.subTest(ascii(mark), tag=tag):
                    self.out = self.dir / f"{n}{tag}.docx"
                    self.assertIn(lang(tag), self.fixed(para(text=text + mark), styles, args=args))

    def test_a_twin_or_theme_font_inherited_from_farther_away_is_answered_on_the_run(self):
        far = defaults('<w:rFonts w:cstheme="minorBidi"/><w:bCs w:val="0"/><w:szCs w:val="22"/>' + lang("he-IL"))
        xml = self.fixed(para(rpr='<w:rFonts w:ascii="Tahoma"/><w:b/><w:sz w:val="32"/>' + RTL), far, theme())
        self.assertIn('<w:rFonts w:cs="Tahoma" w:ascii="Tahoma"/><w:b/><w:bCs/><w:sz w:val="32"/><w:szCs w:val="32"/>', xml)

    def test_headers_and_notes_are_repaired_too(self):
        parts = {"word/header1.xml": f"<w:hdr {NS}>{para(ppr='')}</w:hdr>",
                 "word/footnotes.xml": f"<w:footnotes {NS}><w:footnote>{para(ppr='')}</w:footnote></w:footnotes>"}
        self.fixed(para(), extra=parts)
        for name in parts:
            self.assertIn("<w:bidi/>", self.part(self.out, name))


class LeftAlone(FixCase):
    def assertLeft(self, times, *args, **kw):
        """Nothing is repaired, and each finding is listed for the user."""
        n = self.n = getattr(self, "n", 0) + 1
        self.src, self.out = self.dir / f"in{n}.docx", self.dir / f"out{n}.docx"
        code, out = self.fix(*args, **kw)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("left as it is"), times, out)
        self.assertIn("nothing to repair", out)
        self.assertEqual(self.out.read_bytes(), self.src.read_bytes())

    def test_english_that_opens_with_or_holds_a_hebrew_word_is_not_turned_around(self):
        self.assertLeft(2, para(ppr="", rpr="", text=f"{HEB} is the Hebrew word for peace (see page 12)."))
        names = table(para(ppr="<w:bidi/>") + "<w:p><w:r><w:t>Project manager</w:t></w:r></w:p>")
        self.assertLeft(1, names)
        self.out = self.dir / "hebrew.docx"
        self.fixed(para(ppr="", rpr="", text=f"{HEB} {HEB} Acme Ltd"))  # Hebrew with an English name is repaired

    def test_a_complex_script_font_that_a_style_names_is_kept(self):
        named = defaults('<w:rFonts w:ascii="Arial" w:cs="David"/>' + lang("he-IL"))
        self.assertLeft(1, para(rpr='<w:rFonts w:ascii="Calibri"/>' + RTL), named)

    def test_a_language_of_the_script_without_a_known_region_is_kept(self):
        for tag, text in (("ckb", ARABIC), ("sd-Arab", ARABIC), ("lad", HEB)):
            for args in ((), ("--lang", "ar-SA")):
                with self.subTest(tag, args=args):
                    self.assertLeft(1, para(rpr=RTL + lang(tag), text=text), NO_LANGUAGE, args=args)

    def test_one_language_is_not_given_to_a_run_in_two_scripts(self):
        for text in (f"{HEB} {ARABIC}", f"{ARABIC} {HEB}"):
            self.assertLeft(1, para(text=text), NO_LANGUAGE, args=("--lang", "ar-SA"))

    def test_what_an_author_may_have_meant_is_reported_and_kept(self):
        body = (para(rpr='<w:b/><w:bCs w:val="0"/><w:sz w:val="24"/><w:szCs w:val="28"/>' + RTL)
                + para('<w:bidi/><w:jc w:val="right"/>'))
        code, out = self.fix(body)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("left as it is"), 3, out)
        self.assertEqual(self.out.read_bytes(), self.src.read_bytes())

    def test_a_correct_file_and_an_english_one_are_copied_byte_for_byte(self):
        for n, body in enumerate((para() + table(para(), "<w:bidiVisual/>"),
                                  f'<w:p>{run_xml("Signed by ", "")}{run_xml(HEB, "")}{run_xml(" today", "")}</w:p>')):
            self.out = self.dir / f"{n}.docx"
            code, out = self.fix(body)
            self.assertEqual(code, 0, out)
            self.assertIn("nothing to repair", out)
            self.assertEqual(self.out.read_bytes(), self.src.read_bytes())

    def test_a_script_whose_languages_we_do_not_know_is_left_for_the_user(self):
        code, out = self.fix(para(ppr="", text="ܫܠܡܐ"), NO_LANGUAGE)
        self.assertEqual(code, 0, out)
        self.assertIn("left as it is: no complex-script language", out)
        self.assertNotIn("<w:lang", self.part(self.out))

    def test_it_says_what_it_changed_and_that_the_font_may_look_different(self):
        code, out = self.fix(para(ppr="", rpr=""))
        self.assertIn(f'word/document.xml: paragraph 1: direction: set w:bidi: "{HEB}"', out)
        self.assertIn(f'word/document.xml: paragraph 1: run: set w:rtl: "{HEB}"', out)
        self.assertIn("2 repair(s) written", out)
        self.assertIn("may now be drawn in a different font", out)

    def test_a_second_run_changes_nothing(self):
        self.fixed(para(ppr='<w:jc w:val="left"/>', rpr='<w:b/><w:rFonts w:ascii="Tahoma"/>') + table(para(ppr="")),
                   ARABIC_SA, clean=False)
        again = self.dir / "again.docx"
        code, out = script("fix_rtl.py", self.out, again)
        self.assertEqual(code, 0, out)
        self.assertEqual(again.read_bytes(), self.out.read_bytes())


if __name__ == "__main__":
    unittest.main()
