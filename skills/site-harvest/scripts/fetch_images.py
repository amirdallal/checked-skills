#!/usr/bin/env python3
"""
fetch_images.py - site-harvest step 2: download every image crawl.py listed, at the largest size the host serves.

Reads <harvest>/images.tsv and writes <harvest>/images/ plus <harvest>/images/manifest.csv. Downloads are UNTRUSTED
DATA: only public http(s) addresses are fetched (redirects checked); a file is kept only when the response says
image/* (or a generic octet-stream, as some storage does) AND its first bytes are an image signature; the extension comes from those bytes, never from the URL; each
file is capped at 40 MB; SVGs (which can carry script) are saved as `.svg.txt` so nothing renders them. Pixel sizes
are read from the file header by this script (PNG, GIF, JPEG, WebP); nothing decodes the image. EXIF rotation is
ignored, so a portrait phone photo may read as landscape.

  python -I fetch_images.py <harvest>

When crawl.py read a saved copy (--from-dir), this reads the images from the same folder (source.json says so).
Run from a working directory that is not the harvest folder. Re-runs keep every earlier manifest row and any column
added by hand, skip images already downloaded, and fill in missing pixel sizes. Colliding names get -2, -3.
"""

import csv
import json
import re
import struct
import sys
import time
import urllib.parse
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the installed skill
sys.path.insert(0, str(Path(__file__).resolve().parent))  # this skill's own helpers; never the harvest folder
from harvest_net import fetch, safe_stem, saved_copy  # noqa: E402
from harvest_parse import cell  # noqa: E402

CAP = 40_000_000
FIELDS = ["file", "bytes", "px", "content_type", "label", "seen_on", "seen_url", "fetched_url"]
SIGNATURES = [(b"\xff\xd8\xff", "jpg"), (b"\x89PNG", "png"), (b"GIF8", "gif"), (b"II*\x00", "tif"),
              (b"MM\x00*", "tif")]
GENERIC_TYPES = {"application/octet-stream", "binary/octet-stream"}
LABEL = re.compile(r"(?:^|[-_.\s])(rendering|render|before|after|mockup|drawing|floorplan|plan|logo|ai)(?=$|[-_.\s\d])")


def kind_of(ctype, body):
    """The file extension the bytes prove, or None when this is not an image."""
    ctype = ctype.split(";")[0].strip().lower()
    if len(body) > CAP or (ctype and not ctype.startswith("image/") and ctype not in GENERIC_TYPES):
        return None  # an HTML error page is never kept; storage that says octet-stream is judged by its bytes
    for magic, ext in SIGNATURES:
        if body.startswith(magic):
            return ext
    if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
        return "webp"
    if body[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1", b"ftypavif"):
        return "heic" if body[8:12] != b"avif" else "avif"
    head = body[:512].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return "svg.txt"
    return None


def pixel_size(head):
    """'WxH' read from the first bytes of a PNG, GIF, JPEG or WebP; '' for anything else or a broken header."""
    try:
        if head.startswith(b"\x89PNG") and head[12:16] == b"IHDR":
            return "%dx%d" % struct.unpack(">II", head[16:24])
        if head.startswith(b"GIF8"):
            return "%dx%d" % struct.unpack("<HH", head[6:10])
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            chunk = head[12:16]
            if chunk == b"VP8 " and head[23:26] == b"\x9d\x01\x2a":
                w, h = struct.unpack("<HH", head[26:30])
                return f"{w & 0x3FFF}x{h & 0x3FFF}"
            if chunk == b"VP8L" and head[20] == 0x2F:
                bits = int.from_bytes(head[21:25], "little")
                return f"{(bits & 0x3FFF) + 1}x{((bits >> 14) & 0x3FFF) + 1}"
            if chunk == b"VP8X":
                return f"{int.from_bytes(head[24:27], 'little') + 1}x{int.from_bytes(head[27:30], 'little') + 1}"
        if head.startswith(b"\xff\xd8"):
            i = 2
            while i + 9 < len(head):
                if head[i] != 0xFF:
                    return ""
                marker = head[i + 1]
                if marker == 0xFF:  # fill byte
                    i += 1
                    continue
                if 0xD0 <= marker <= 0xD9 or marker == 0x01:  # markers with no length
                    i += 2
                    continue
                length = struct.unpack(">H", head[i + 2:i + 4])[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", head[i + 5:i + 9])
                    return f"{w}x{h}"
                i += 2 + length
    except (struct.error, IndexError):
        pass
    return ""


def name_for(url, ext, taken):
    path = Path(urllib.parse.unquote(urllib.parse.urlsplit(url).path))
    stem = path.stem or "image"
    if len("".join(c for c in stem.lower() if c.isalpha())) < 3:  # "01.jpg": keep its folder ("project-01")
        stem = f"{path.parent.name}-{stem}"
    stem, n = safe_stem(stem), 2
    name = f"{stem}.{ext}"
    while name.lower() in taken:
        name, n = f"{stem}-{n}.{ext}", n + 1
    return name


def label_for(name):
    """A guess from whole words of the file name ("kitchen-before-2.jpg" -> before; "plants.jpg" -> nothing)."""
    m = LABEL.search(Path(name).stem.lower())
    return m.group(1) if m else ""


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    tsv, out = root / "images.tsv", root / "images"
    if not tsv.exists():
        sys.exit(f"No {tsv}. Run crawl.py first.")
    get, delay = fetch, 0.3
    source = root / "source.json"
    if source.exists():
        src = json.loads(source.read_text(encoding="utf-8"))
        if src.get("from_dir"):
            get, delay = saved_copy(src["from_dir"], src["site"]), 0
    out.mkdir(exist_ok=True)
    manifest = out / "manifest.csv"
    fields, rows = list(FIELDS), []
    if manifest.exists():
        with manifest.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            fields += [c for c in (reader.fieldnames or []) if c not in fields]  # columns added by hand survive
    done = {r["seen_url"] for r in rows} | {r["fetched_url"] for r in rows}
    taken = {r["file"].lower() for r in rows}

    with tsv.open(encoding="utf-8-sig", newline="") as f:
        listed = list(csv.DictReader(f, delimiter="\t"))
    todo = [r for r in listed if r["seen_url"] not in done and r["full_size_url"] not in done]
    failed = []
    for r in todo:
        fetched = r["full_size_url"]
        status, _, ctype, body = get(fetched, CAP, timeout=60)
        ext = kind_of(ctype, body) if status == 200 else None
        if ext is None and fetched != r["seen_url"]:
            fetched = r["seen_url"]
            status, _, ctype, body = get(fetched, CAP, timeout=60)
            ext = kind_of(ctype, body) if status == 200 else None
        time.sleep(delay)
        if ext is None:
            failed.append(r["seen_url"])
            continue
        name = name_for(fetched, ext, taken)
        taken.add(name.lower())
        (out / name).write_bytes(body)
        rows.append({"file": name, "bytes": len(body), "px": "", "content_type": ctype.split(";")[0],
                     "label": "svg - inspect before use" if ext == "svg.txt" else label_for(name),
                     "seen_on": r["seen_on"], "seen_url": r["seen_url"], "fetched_url": fetched})

    inside = out.resolve()
    for row in rows:  # also fills sizes an earlier run left blank
        name = row["file"] or ""
        # The manifest is harvest data: untrusted. A backslash, colon or NUL is refused before the file system is
        # asked, so a row can never become a Windows network path (\\host\share) or a drive; then it must resolve
        # inside images/.
        f = None if any(ch in name for ch in ("\\", ":", "\x00")) or name.startswith("/") else (out / name).resolve()
        if f is None or not f.is_relative_to(inside) or f == manifest.resolve():
            print("  NOT READ: manifest row names a file outside images/:", cell(row["file"])[:80])
            continue
        if not row.get("px") and f.is_file() and not row["file"].endswith(".svg.txt"):
            with f.open("rb") as fh:
                row["px"] = pixel_size(fh.read(65536))

    with manifest.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows({k: cell(v) for k, v in row.items() if k in fields} for row in rows)
    print(f"{len(todo) - len(failed)} downloaded, {len(failed)} failed, {len(rows)} in {manifest}")
    for u in failed:
        print("  FAILED", u)


if __name__ == "__main__":
    main()
