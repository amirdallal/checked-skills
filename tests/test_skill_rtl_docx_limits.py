"""skills/rtl-docx/scripts: a file made to exhaust memory or time is refused, or read at a normal cost."""
import contextlib, io, struct, sys, time, tracemalloc, unittest, zipfile
from unittest import mock

from rtl_docs import HEB, NO_LANGUAGE, NS, SCRIPTS, FixCase, docx, para, script

sys.path.insert(0, str(SCRIPTS))
import check_rtl  # noqa: E402
import fix_rtl  # noqa: E402
import rtl_model  # noqa: E402

HEADER = "word/header1.xml"
MB = 2**20


class Limits(FixCase):
    def patch(self, local, central, form, *values):
        """Overwrite a field of the last entry, in its local header and in the central directory."""
        raw = bytearray(self.src.read_bytes())
        struct.pack_into(form, raw, raw.rindex(b"PK\x03\x04") + local, *values)
        struct.pack_into(form, raw, raw.rindex(b"PK\x01\x02") + central, *values)
        self.src.write_bytes(raw)

    def assertBothRefuse(self, why):
        self.assertRefused(self.fix(), why)
        code, out = script("check_rtl.py", self.src)
        self.assertEqual(code, 2, out)
        self.assertIn(why, out)
        self.assertNotIn("Traceback", out)

    def test_a_part_larger_than_it_says_is_not_unpacked_whole(self):
        docx(para(), path=self.src)
        with zipfile.ZipFile(self.src, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr(HEADER, b" " * (64 * MB))
        self.patch(22, 24, "<I", 100)
        with zipfile.ZipFile(self.src) as z:
            self.assertEqual(z.getinfo(HEADER).file_size, 100)
            tracemalloc.start()
            try:
                with self.assertRaises(zipfile.BadZipFile):
                    rtl_model.read_part(z, HEADER)
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
        self.assertLess(peak, 8 * MB)
        self.assertBothRefuse("Bad CRC-32")

    def test_a_large_part_is_read_whole(self):
        docx(para(), path=self.src)
        data = bytes(range(256)) * (3 * MB // 256) + b"end"
        with zipfile.ZipFile(self.src, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr("word/media/image1.bin", data)
        with zipfile.ZipFile(self.src) as z:
            self.assertEqual(rtl_model.read_part(z, "word/media/image1.bin"), data)

    def test_a_packing_method_that_word_does_not_use(self):
        # 12 bzip2, 14 LZMA, 93 Zstandard: the last one is unknown to older Pythons. Damaged data must not matter.
        for method in (12, 14, 93):
            with self.subTest(method):
                docx(para(), extra={HEADER: f"<w:hdr {NS}/>"}, path=self.src)
                self.patch(8, 10, "<H", method)
                self.assertBothRefuse(f"{HEADER} is packed in a way that Word does not use")

    def test_the_parts_together_have_a_limit(self):
        docx(para(), path=self.src, extra={HEADER: f"<w:hdr {NS}/>", "word/media/image1.bin": bytes(5000)})
        read = ("word/document.xml", "word/styles.xml", HEADER)
        with zipfile.ZipFile(self.src) as z:
            text, every = sum(z.getinfo(n).file_size for n in read), sum(i.file_size for i in z.infolist())
        # the checker counts only the parts it reads, the fixer all of them
        for limit, checked, fixed in ((text - 1, 2, 2), (text, 0, 2), (every - 1, 0, 2), (every, 0, 0)):
            with self.subTest(limit), mock.patch.object(rtl_model, "MAX_TOTAL", limit), \
                    contextlib.redirect_stderr(io.StringIO()) as said, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_rtl.run([str(self.src)]), checked)
                self.assertEqual(fix_rtl.run([str(self.src), str(self.out)]), fixed)
                self.assertEqual("its parts come to more than" in said.getvalue(), fixed == 2)
                self.assertEqual(self.out.exists(), fixed == 0)

    def test_white_space_inside_a_tag_costs_no_time(self):
        gap = " " * 40_000
        body = f'<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:rtl/><w:lang{gap}w:val="en-GB"{gap}/></w:rPr><w:t>{HEB}</w:t></w:r></w:p>'
        docx(body, NO_LANGUAGE, path=self.src)
        started = time.perf_counter()
        code, out = self.fix()
        self.assertLess(time.perf_counter() - started, 4)
        self.assertEqual(code, 0, out)
        self.assertIn(f'<w:lang w:bidi="he-IL"{gap}w:val="en-GB"{gap}/>', self.part(self.out))


if __name__ == "__main__":
    unittest.main()
