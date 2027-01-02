#!/usr/bin/env python3
"""Repair the right-to-left settings of a .docx, in a new file.

  python scripts/fix_rtl.py FILE.docx NEW.docx [--lang TAG]

Repairs what check_rtl.py finds, when the repair needs no guess:
  - paragraph direction (w:bidi), and w:rtl on its right-to-left runs
  - tables that are not mirrored (w:bidiVisual)
  - size, bold and italic that miss their complex-script twin (w:szCs, w:bCs, w:iCs)
  - a font named for Latin letters only (w:cs)
  - a complex-script language that is missing, of another script, or without a region (w:lang w:bidi)

It changes settings only, never text. "left" written on a paragraph or table itself keeps it on the left, "right" on
the right; without one, or with a style's "left", it moves to the right with its direction. It leaves alone what an
author may have meant, and lists it: two sizes written side by side, a right-to-left paragraph already placed on the
left, a complex-script font that a style names, a paragraph or table with more Latin letters than right-to-left ones,
a run that mixes Hebrew and Arabic. One thing it overrides: a direction switched off (w:bidi, w:rtl or w:bidiVisual with
w:val="0") on right-to-left text is switched on, like one that is missing.

--lang names the language of the text. Hebrew letters default to he-IL. Arabic letters write Arabic, Persian, Urdu and
other languages, so when one of those needs a language you must name it (ar-SA, fa-IR, ur-PK). Only runs whose language
is missing, wrong or without a region are changed: Persian text already tagged as Arabic stays so, and text tagged as
another language of the script keeps that language.

NEW.docx must not exist. Every part without a repair is kept byte for byte, and all text is compared before anything is
written. When there is nothing to repair, NEW.docx is an exact copy. The letters may be drawn in a different font, size
or weight afterwards, because Word then takes the complex-script settings of the styles: look at the result.

Exit 0: NEW.docx written. 2: refused, nothing written (NEW.docx exists, a signed, encrypted or unreadable file, a
language that must be named). Standard library only.
"""
import argparse
import io
import os
import re
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the installed skill
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rtl_edit import apply, outline, parse_spans, splices, text_of  # noqa: E402
from rtl_model import (UNREADABLE, checked_part, language_script, limit_total, load, parse, read_part,  # noqa: E402
                       split_language)
from rtl_rules import check  # noqa: E402

LANGUAGE = r"[A-Za-z]{2,3}(-[A-Za-z]{4})?-([A-Za-z]{2}|\d{3})"
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
PASSES = 6  # w:rtl on a run brings its size, font and language into view: two passes repair, a third finds nothing


def signed(z):
    """True when the package has a digital signature: in the folder Word uses, or behind the relationship that leads to
    one under any name."""
    for name in z.namelist():
        if name.lower().startswith("_xmlsignatures/"):
            return True
        if name.lower() == "_rels/.rels":
            kinds = [el.get("Type", "").lower() for el in parse(name, read_part(z, name)).iter()]
            if any(k.endswith("/digital-signature/origin") for k in kinds):
                return True
    return False


def read_package(raw):
    """[(ZipInfo, bytes)], the zip comment and the inherited settings. Raises ValueError for a file not to be edited."""
    if raw.startswith(OLE):
        raise ValueError("it is password-protected (encrypted) or in the old .doc format; save it as a plain .docx first")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        names = [i.filename.lower() for i in infos]
        if any(i.flag_bits & 1 for i in infos):
            raise ValueError("it is encrypted")
        if len(set(names)) != len(names):
            raise ValueError("two parts of the package have the same name")
        limit_total(z, z.namelist())
        if signed(z):
            raise ValueError("it is digitally signed, and any change breaks the signature")
        styles, _ = load(z)  # refuses what check_rtl.py cannot read, with the same words
        return [(i, read_part(z, i.filename)) for i in infos], z.comment, styles


def write_package(files, comment):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.comment = comment
        for info, data in files:
            z.writestr(info, data)
    return buf.getvalue()


def find(files, styles):
    """The findings of a package, and {part: spans}: where each element of its trees sits in the bytes."""
    parsed = {i.filename: parse_spans(data) for i, data in files if checked_part(i.filename)}
    order = sorted(parsed, key=lambda n: (n != "word/document.xml", n))
    return check(styles, [(n, parsed[n][0]) for n in order]), {n: s for n, (_, s) in parsed.items()}


def with_language(f, lang):
    """The finding with its language filled in. Raises ValueError when only the user can name it."""
    if f.kind != "language" or f.script is None:
        return f
    same = not f.tagged or (lang and split_language(lang)[0] == split_language(f.tagged)[0])
    if lang and language_script(lang) == f.script and same:
        return f._replace(edits={"lang": {"bidi": lang}})
    if f.tagged:
        return f
    if f.script == "Hebr":
        return f._replace(edits={"lang": {"bidi": "he-IL"}})
    raise ValueError(f'the language of "{f.text}" ({f.part}, {f.where}) must be named: Arabic letters write Arabic, '
                     "Persian, Urdu and other languages; add --lang ar-SA, --lang fa-IR or --lang ur-PK")


def repair(files, styles, lang):
    """(new files, [finding repaired], [finding left]). The input list is not changed."""
    done = []
    for _ in range(PASSES):
        findings, spans = find(files, styles)
        findings = [with_language(f, lang) for f in findings]
        todo = [f for f in findings if f.edits]
        if not todo:
            return files, done, findings
        by_element = {}
        for f in todo:
            by_element.setdefault((f.part, f.el), {}).update(f.edits)
        changes = {}
        data = {i.filename: d for i, d in files}
        for (part, el), edits in by_element.items():
            changes.setdefault(part, []).extend(splices(data[part], spans[part], el, edits))
        files = [(i, apply(d, changes[i.filename]) if i.filename in changes else d) for i, d in files]
        done += todo
    raise ValueError("the repairs did not settle")


def verify(before, after, touched):
    """Raise ValueError unless after is before with nothing but right-to-left settings changed, in touched parts."""
    if [i.filename for i, _ in before] != [i.filename for i, _ in after]:
        raise ValueError("the list of parts would change")
    for (info, old), (_, new) in zip(before, after):
        if old == new:
            continue
        a, b = parse(info.filename, old), parse(info.filename, new)
        if text_of(a) != text_of(b):
            raise ValueError(f"the text of {info.filename} would change")
        if info.filename not in touched or outline(a) != outline(b):
            raise ValueError(f"something other than a right-to-left setting would change in {info.filename}")


def describe(f):
    sets = [" ".join([f"w:{tag}"] + [f"{k}={v}" for k, v in attrs.items() if v is not None]) for tag, attrs in f.edits.items()]
    return f'{f.part}: {f.where}: {f.kind}: set {", ".join(sets)}: "{f.text}"'


def write_new(path, raw):
    """Write a file that must not exist yet. A failed write leaves nothing behind."""
    with open(path, "xb") as out:
        try:
            out.write(raw)
            out.flush()  # a full disk shows here, while the file can still be taken away
        except BaseException:
            out.close()
            os.unlink(path)
            raise


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("docx")
    ap.add_argument("new", help="the file to write; it must not exist")
    ap.add_argument("--lang", help="language and region of the text, such as fa-IR (Hebrew letters default to he-IL)")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        getattr(stream, "reconfigure", lambda **_: None)(encoding="utf-8", errors="backslashreplace")
    try:
        if a.lang and not (re.fullmatch(LANGUAGE, a.lang) and language_script(a.lang)):
            raise ValueError(f'"{a.lang}" is not a Hebrew or Arabic script language with a region, such as fa-IR')
        if os.path.lexists(a.new):
            raise ValueError(f"{a.new} exists; name a new file")
        if Path(a.new).suffix.lower() != Path(a.docx).suffix.lower():
            raise ValueError("the new file must keep the extension of the old one")
        raw = Path(a.docx).read_bytes()
        before, comment, styles = read_package(raw)
        after, done, left = repair(before, styles, a.lang)
        if done:
            raw = write_package(after, comment)
            verify(before, read_package(raw)[0], {f.part for f in done})
        write_new(a.new, raw)
    except UNREADABLE as e:
        print(f"fix_rtl: nothing written for {a.docx}: {e}", file=sys.stderr)
        return 2
    for f in done:
        print(describe(f))
    for f in left:
        print(f'{f.part}: {f.where}: left as it is: {f.message}: "{f.text}"')
    if not done:
        print(f"fix_rtl: nothing to repair; {a.new} is an exact copy")
        return 0
    print(f"fix_rtl: {len(done)} repair(s) written to {a.new}, {len(left)} finding(s) left for you; the text is unchanged")
    print("fix_rtl: the letters may now be drawn in a different font, size or weight (Word takes the complex-script "
          "settings); open the file and look")
    return 0


if __name__ == "__main__":
    sys.exit(run())
