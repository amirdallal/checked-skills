#!/usr/bin/env python3
"""
audit.py - site-harvest content audit: is every paragraph of the old site still in the new build?

Method (on one real rebuild it found that 0 of 205 old paragraphs had survived a build said to "keep the content"):
every visible legacy text block of at least 60 characters is split into 6-word shingles; the share of its shingles
found in the new site's source is its score. A block of under 6 words is scored by whole-phrase containment.

  MATCH    >= 0.90   carried over verbatim (or near enough)
  EDITED   >= 0.50   present but reworded - the owner confirms the new wording, or it goes back to verbatim
  MISSING  <  0.50   not in the new build - carry it over, or record why it was dropped

Each row names the new file it was found in. A file that alone holds most of the old site's text is a copy of the
harvest (notes, a draft), not the build: it is left out and named, so the audit cannot pass against itself.
Re-running into the same report keeps the Decision column, matched by the legacy text.

Reverse pass (--reverse): prose blocks in the new site's Markdown content that match NO legacy text are listed as
NOT SOURCED - each one needs a source (the owner's words, a meeting note) or it is an invented fact.

  python -I audit.py <harvest>/pages <new-site-dir> <out.md>
  python -I audit.py <harvest>/pages <new-site-dir> <out.md> --reverse

<harvest>/pages is crawl.py's output, or any folder of .md/.txt files extracted from the old host's export.
<new-site-dir> is the new site's source folder (build output and dependencies in SKIP_DIRS are skipped; --skip adds
more, --scan reads one of them after all). Stdlib only.
"""

import argparse
import html
import re
from pathlib import Path

SOURCE_EXT = {".md", ".mdx", ".json", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".html", ".htm", ".txt", ".yml", ".yaml",
              ".astro", ".vue", ".svelte", ".njk", ".liquid", ".hbs", ".php", ".erb", ".toml"}
SKIP_DIRS = {"node_modules", ".next", ".nuxt", ".svelte-kit", ".astro", ".git", ".vercel", ".netlify", "out", "dist",
             "build", "public", "vendor", "harvest"}
N = 6
SELF_COPY = 0.5  # a single file matching more than this share of the legacy blocks is the harvest, not the build
CRAWL_LINE = re.compile(r"^- \(([\w ,]+)\) ")


def norm(text):
    text = html.unescape(text).replace("’", "'").replace("‘", "'").replace("“", '"')
    text = text.replace("”", '"').replace("\\n", " ").replace("\\u2019", "'")
    return re.sub(r"[^a-z0-9']+", " ", text.lower()).split()


def shingles(words):
    return {" ".join(words[i:i + N]) for i in range(max(0, len(words) - N + 1))}


def legacy_blocks(folder):
    seen, out = set(), []
    for f in sorted(Path(folder).glob("*.*")):
        if f.suffix not in (".md", ".txt"):
            continue
        for line in f.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            m = CRAWL_LINE.match(line)  # crawl.py's "- (p) text" lines
            if m and "hidden" in m.group(1):  # hidden from visitors: not copy to carry over
                continue
            text = line[m.end():] if m else line
            if len(text) < 60 or text.startswith(("URL:", "Description:", "#")):
                continue
            key = " ".join(norm(text))
            if key in seen:  # footers and nav repeat on every page; audit them once
                continue
            seen.add(key)
            out.append((f.stem, text))
    return out


def new_site_files(root, skip=SKIP_DIRS):
    for f in sorted(Path(root).rglob("*")):
        if f.is_file() and f.suffix in SOURCE_EXT and not skip.intersection(f.relative_to(root).parts):
            yield f


def score(words, sh, words_text, sh_set):
    """Share of the block found in one corpus (its shingles, and its text for short blocks)."""
    if sh:
        return len(sh & sh_set) / len(sh)
    return 1.0 if f" {' '.join(words)} " in words_text else 0.0


def cell(text):
    """Old-site text in a Markdown table: pipes, angle brackets and backticks are escaped, never live markup."""
    return html.escape(text, quote=False).replace("|", "&#124;").replace("`", "&#96;")


def old_decisions(path):
    """{legacy text cell: decision} from an earlier run of this report, so a re-run never loses them."""
    if not path.exists():
        return {}
    kept = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in line.strip().strip("|").split(" | ")]
        if len(parts) == 6 and parts[0] in ("MATCH", "EDITED", "MISSING") and parts[5]:
            kept[parts[3]] = parts[5]
    return kept


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("legacy")
    ap.add_argument("new_site")
    ap.add_argument("out")
    ap.add_argument("--reverse", action="store_true", help="also list new Markdown prose with no legacy source")
    ap.add_argument("--skip", nargs="+", default=[], metavar="DIR", help="more folder names to leave out")
    ap.add_argument("--scan", nargs="+", default=[], metavar="DIR",
                    help="default-skipped folder names to read after all (e.g. public, for a plain HTML site)")
    args = ap.parse_args()
    skip = (SKIP_DIRS | set(args.skip)) - set(args.scan)
    out_path = Path(args.out).resolve()
    decisions = old_decisions(out_path)

    legacy = [(page, text, norm(text)) for page, text in legacy_blocks(args.legacy)]
    legacy = [(page, text, words, shingles(words)) for page, text, words in legacy]
    files = []
    for f in new_site_files(args.new_site, skip):
        if f.resolve() == out_path:
            continue
        words = norm(f.read_text(encoding="utf-8", errors="replace"))
        files.append((f.relative_to(args.new_site).as_posix(), f" {' '.join(words)} ", shingles(words)))

    excluded = []
    if len(legacy) >= 4:
        for name, text, sh_set in list(files):
            hits = sum(1 for _, _, w, sh in legacy if score(w, sh, text, sh_set) >= 0.9)
            if hits > SELF_COPY * len(legacy):
                excluded.append(f"{name} ({hits} of {len(legacy)} blocks)")
                files.remove((name, text, sh_set))
    corpus = set().union(*(sh for _, _, sh in files)) if files else set()
    corpus_text = "".join(text for _, text, _ in files)

    rows, counts = [], {"MATCH": 0, "EDITED": 0, "MISSING": 0}
    for page, text, words, sh in legacy:
        s = score(words, sh, corpus_text, corpus)
        status = "MATCH" if s >= 0.9 else "EDITED" if s >= 0.5 else "MISSING"
        best = max(files, key=lambda f: score(words, sh, f[1], f[2]), default=None) if s else None
        counts[status] += 1
        rows.append((status, s, page, text, best[0] if best else ""))

    lines = ["# Content audit", "", f"Legacy source: `{args.legacy}` - new build: `{args.new_site}` "
             f"({len(files)} source files)", "",
             f"{len(legacy)} visible legacy blocks of 60+ characters: **{counts['MATCH']} MATCH, "
             f"{counts['EDITED']} EDITED, {counts['MISSING']} MISSING**. Method: 6-word shingles; >= 0.90 MATCH, "
             ">= 0.50 EDITED.", "",
             "Short facts under 60 characters (phone, address, hours, licence numbers) are not scored here: check them "
             "by hand against the harvest's footer section.", ""]
    if excluded:
        lines += ["**Left out as copies of the harvest, not the build:** " + "; ".join(excluded) +
                  ". If one really is the site's content, move the harvest notes out of the source folder.", ""]
    lines += ["| Status | Score | Old page | Legacy text (verbatim) | Found in | Decision |",
              "|---|---|---|---|---|---|"]
    order = {"MISSING": 0, "EDITED": 1, "MATCH": 2}
    for status, s, page, text, found in sorted(rows, key=lambda r: (order[r[0]], r[2])):
        shown = cell(text)
        lines.append(f"| {status} | {s:.2f} | {page} | {shown} | {found} | {decisions.get(shown, '')} |")

    if args.reverse:
        legacy_sh = set().union(*(sh for *_, sh in legacy)) if legacy else set()
        lines += ["", "## New prose with no legacy source (--reverse)", "",
                  "Each needs a source - the owner's words or a meeting note - or it is invented. "
                  "Visible placeholders are expected here.", "", "| File | Text |", "|---|---|"]
        for f in new_site_files(args.new_site, skip):
            if f.suffix not in (".md", ".mdx"):
                continue
            for para in re.split(r"\n\s*\n", f.read_text(encoding="utf-8", errors="replace")):
                para = " ".join(para.split())
                sh = shingles(norm(para))
                if len(para) >= 60 and not para.startswith(("---", "#")) and sh and not (sh & legacy_sh):
                    lines.append(f"| {f.relative_to(args.new_site).as_posix()} | {cell(para[:200])} |")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{counts} -> {args.out}" + (f"; left out as harvest copies: {len(excluded)} file(s)" if excluded else ""))


if __name__ == "__main__":
    main()
