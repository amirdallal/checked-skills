"""The font and the language rule of skills/rtl-docx/scripts/check_rtl.py: each one firing, and staying quiet.

Both encode what Word 16 showed: a font named for Latin letters only does not reach the letters of a w:rtl run, and a
Hebrew date 12/05/2031 under an Arabic language tag came out as 2031/05/12."""
import unittest

from rtl_docs import (ARABIC, ARABIC_SA, HEB, HEBREW, MARKS, NO_LANGUAGE, check, defaults, docx, lang, para, run_xml,
                      theme)

RTL = "<w:rtl/>"
TAHOMA = '<w:rFonts w:ascii="Tahoma" w:hAnsi="Tahoma"/>'
FONT, LANGUAGE = "is set for Latin letters only", "language"


def style(sid, rpr, kind="paragraph", based=""):
    base = f'<w:basedOn w:val="{based}"/>' if based else ""
    return f'<w:style w:type="{kind}" w:styleId="{sid}">{base}<w:rPr>{rpr}</w:rPr></w:style>'


class Case(unittest.TestCase):
    def quiet(self, body, styles=HEBREW, extra=None):
        code, out = check(docx(body, styles, extra), "--strict")
        self.assertEqual(code, 0, out)

    def warns(self, what, body, styles=HEBREW, extra=None, times=1):
        code, out = check(docx(body, styles, extra))
        self.assertEqual(code, 0, out)  # a warning, not an error
        self.assertEqual(out.count(what), times, out)
        self.assertIn(f"0 error(s), {times} warning(s)", out)


class FontRule(Case):
    def test_a_latin_only_font_on_the_run_warns_and_names_both_fonts(self):
        self.warns(f'font "Tahoma" {FONT} (w:ascii without w:cs): Word shows these letters in another font',
                   para(rpr=TAHOMA + RTL))
        cs = defaults('<w:rFonts w:ascii="Arial" w:cs="David"/>' + lang("he-IL"))
        self.warns('Word shows these letters in "David"', para(rpr=TAHOMA + RTL), cs)

    def test_a_complex_script_font_beside_it_or_nearer_is_fine(self):
        self.quiet(para(rpr='<w:rFonts w:ascii="Tahoma" w:cs="David"/>' + RTL))
        self.quiet(para(rpr='<w:rFonts w:cs="David"/>' + RTL), defaults(TAHOMA + lang("he-IL")))

    def test_the_same_font_inherited_for_the_complex_script_is_fine(self):
        self.quiet(para(rpr=TAHOMA + RTL), defaults('<w:rFonts w:ascii="Arial" w:cs="Tahoma"/>' + lang("he-IL")))

    def test_the_font_is_found_through_character_and_paragraph_styles_and_defaults(self):
        styles = HEBREW + style("Base", TAHOMA) + style("Title", "", based="Base") + style("Loud", TAHOMA, "character")
        self.warns(FONT, para('<w:pStyle w:val="Title"/><w:bidi/>'), styles)
        self.warns(FONT, para(rpr='<w:rStyle w:val="Loud"/>' + RTL), styles)
        self.warns(FONT, para(), defaults(TAHOMA + lang("he-IL")))
        self.quiet(para(), styles)

    def test_theme_fonts_are_followed(self):
        pair = '<w:rFonts w:asciiTheme="minorHAnsi" w:cstheme="minorBidi"/>' + lang("he-IL")
        self.quiet(para(), defaults(pair), theme())
        self.warns('Word shows these letters in "David"', para(rpr=TAHOMA + RTL), defaults(pair), theme())
        self.quiet(para(rpr='<w:rFonts w:ascii="David"/>' + RTL), defaults(pair), theme())
        self.quiet(para(rpr='<w:rFonts w:asciiTheme="minorHAnsi"/>' + RTL), defaults(pair), theme())  # its own partner
        half = defaults('<w:rFonts w:asciiTheme="minorHAnsi"/>' + lang("he-IL"))
        self.warns(f'font "Calibri" {FONT}', para(), half, theme())
        self.warns(f'font "Calibri" {FONT}', para(), half, theme(cs="Miriam", hebrew=""))

    def test_only_right_to_left_letters_in_a_w_rtl_run_count(self):
        self.quiet(para() + para(rpr=TAHOMA + RTL, text="Acme"))
        english = f'<w:p>{run_xml("Signed by ", TAHOMA)}{run_xml(HEB, TAHOMA)}{run_xml(" today.", TAHOMA)}</w:p>'
        self.quiet(english)

    def test_a_marked_hebrew_name_in_an_english_paragraph_is_checked(self):
        def english(rpr):
            return f'<w:p>{run_xml("Signed by ", "")}{run_xml(HEB, rpr)}</w:p>'
        self.quiet(english('<w:rFonts w:ascii="Tahoma" w:cs="Tahoma"/>' + RTL))
        self.warns(FONT, english(TAHOMA + RTL))


class LanguageRule(Case):
    def test_a_missing_language_warns_and_says_it_depends_on_the_pc(self):
        self.warns("no complex-script language (w:lang w:bidi) on a w:rtl run: Word falls back to a default of the PC "
                   "that opens it", para(), NO_LANGUAGE)
        self.warns("no complex-script language", para(rpr=RTL + '<w:lang w:val="he-IL"/>'), NO_LANGUAGE)

    def test_a_language_of_another_script_warns(self):
        self.warns('language "ar-SA" on a w:rtl run belongs to another script', para(), ARABIC_SA)
        self.warns('language "he-IL" on a w:rtl run belongs to another script', para(text=ARABIC), HEBREW)
        self.warns('language "en-US" on a w:rtl run belongs to another script', para(rpr=RTL + lang("en-US")))

    def test_every_language_of_the_script_is_fine(self):
        for tag in ("ar-EG", "fa-IR", "ur-PK", "ps-AF", "pa-Arab-PK", "ku-Arab-IQ"):
            with self.subTest(tag):
                self.quiet(para(text=ARABIC), defaults(lang(tag)))
        self.quiet(para(), defaults(lang("yi-001")))
        self.warns(LANGUAGE + ' "ku-Latn-TR"', para(text=ARABIC), defaults(lang("ku-Latn-TR")))

    def test_a_language_without_a_region_warns(self):
        self.warns('language "he" on a w:rtl run names no region', para(), defaults(lang("he")))
        self.warns('write "ar-SA" or another region', para(text=ARABIC), defaults(lang("ar")))

    def test_the_language_is_found_through_styles_and_the_nearest_wins(self):
        styles = ARABIC_SA + style("Base", lang("he-IL")) + style("Title", "", based="Base")
        self.quiet(para('<w:pStyle w:val="Title"/><w:bidi/>'), styles)
        self.quiet(para(rpr=RTL + lang("he-IL")), ARABIC_SA)
        # a w:lang that sets only the Latin language does not hide the one behind it
        self.quiet(para(rpr=RTL + '<w:lang w:val="en-US"/>'), HEBREW)

    def test_a_date_without_letters_takes_its_script_from_the_text_around_it(self):
        date = run_xml("12/05/2031")
        self.warns(LANGUAGE, f"<w:p><w:pPr><w:bidi/></w:pPr>{run_xml(rpr=RTL + lang('he-IL'))}{date}</w:p>", ARABIC_SA)
        good = para(rpr=RTL + lang("he-IL"))
        self.warns(LANGUAGE, good + para(text="12/05/2031"), ARABIC_SA)
        # two scripts in the document: nothing says which one a lone date belongs to
        self.quiet(good + para(text=ARABIC) + para(text="12/05/2031"), ARABIC_SA)
        self.quiet(good + para(rpr=RTL + lang("ar-SA"), text=ARABIC) + para(text="12/05/2031"), NO_LANGUAGE)

    def test_runs_that_need_no_language_are_left_alone(self):
        self.quiet(para(rpr=RTL + lang("he-IL")) + para(text="Acme") + para(text="..."), NO_LANGUAGE)
        self.quiet(f'<w:p>{run_xml("Signed by ", "")}{run_xml(HEB, "")}</w:p>', NO_LANGUAGE)

    def test_a_direction_mark_is_not_a_letter_of_any_script(self):
        for mark in MARKS:
            with self.subTest(ascii(mark)):
                for text, styles in ((HEB, HEBREW), (ARABIC, ARABIC_SA)):  # a mark with punctuation, as the guide advises
                    self.quiet(f"<w:p><w:pPr><w:bidi/></w:pPr>{run_xml(text)}{run_xml('(C++)!' + mark)}</w:p>", styles)
                    self.quiet(para(text=text + mark), styles)
                self.quiet(para() + para(rpr=TAHOMA + RTL, text=mark))

    def test_a_direction_mark_does_not_hide_a_date(self):
        good = para(rpr=RTL + lang("he-IL"), text=HEB)
        for mark in MARKS:
            with self.subTest(ascii(mark)):
                self.warns(LANGUAGE + ' "ar-SA"', good + para(text="12/05/2031" + mark), ARABIC_SA)
                self.warns(LANGUAGE + ' "ar-SA"', good.replace(HEB, HEB + mark) + para(text="12/05/2031"), ARABIC_SA)


if __name__ == "__main__":
    unittest.main()
