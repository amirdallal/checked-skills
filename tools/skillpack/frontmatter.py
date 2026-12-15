"""Read the YAML frontmatter of a SKILL.md, using a strict subset of YAML that the standard library can parse.

The subset is the one every Agent Skills reader agrees on:
  key: plain value            (no ": " or " #" inside, not starting with a YAML indicator)
  key: "double-quoted value"  (backslash escapes \\" and \\\\ only)
  key: 'single-quoted value'  ('' for a quote)
  metadata:                   (one level of indented `key: value` pairs, values are strings)
Anything else (lists, block scalars, anchors, nesting deeper than metadata) is refused with the line number, so a
skill never depends on how one parser happens to read ambiguous YAML.
"""
import re

KEY = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):(?:\s+(.*?))?\s*$")
INDENTED = re.compile(r"^(\s+)([A-Za-z][A-Za-z0-9_.-]*):(?:\s+(.*?))?\s*$")
INDICATORS = tuple("[]{}&*!|>%@`#,?-")


class FrontmatterError(ValueError):
    def __init__(self, line, msg):
        super().__init__(f"line {line}: {msg}")
        self.line = line


def split(text):
    """Return (frontmatter lines, body text, line number where the body starts). Raise if there is no frontmatter."""
    if text.startswith("﻿"):
        raise FrontmatterError(1, "the file starts with a byte-order mark: save it as UTF-8 without BOM")
    lines = text.split("\n")
    if not lines or lines[0].rstrip("\r") != "---":
        raise FrontmatterError(1, "SKILL.md must start with a '---' line")
    for i in range(1, len(lines)):
        if lines[i].rstrip("\r") == "---":
            return [ln.rstrip("\r") for ln in lines[1:i]], "\n".join(lines[i + 1:]), i + 2
    raise FrontmatterError(1, "the frontmatter has no closing '---' line")


def scalar(raw, line):
    if raw is None or raw == "":
        return None
    if raw.startswith('"'):
        if len(raw) < 2 or not raw.endswith('"'):
            raise FrontmatterError(line, "unclosed double quote")
        inner = raw[1:-1]
        if re.search(r'(?<!\\)"', inner.replace("\\\\", "")):
            raise FrontmatterError(line, "a double quote inside a double-quoted value must be escaped")
        bad = re.search(r"\\[^\"\\]", inner.replace("\\\\", ""))
        if bad:
            raise FrontmatterError(line, f"unsupported escape {bad.group(0)!r}: only \\\" and \\\\ are allowed")
        return inner.replace('\\"', '"').replace("\\\\", "\\")
    if raw.startswith("'"):
        if len(raw) < 2 or not raw.endswith("'"):
            raise FrontmatterError(line, "unclosed single quote")
        inner = raw[1:-1]
        if re.search(r"(?<!')'(?!')", inner):
            raise FrontmatterError(line, "a single quote inside a single-quoted value must be doubled")
        return inner.replace("''", "'")
    if raw.startswith(INDICATORS) or ": " in raw or " #" in raw or raw.endswith(":"):
        raise FrontmatterError(line, "quote this value: it contains YAML syntax (': ', ' #' or a leading indicator)")
    if raw.lower() in ("true", "false", "yes", "no", "null", "~", "on", "off") or re.fullmatch(r"[-+.\d][\d._eE+-]*|0[xXoObB][0-9a-fA-F_]+|[-+]?\.(?:inf|Inf|INF|nan|NaN|NAN)", raw):
        raise FrontmatterError(line, f"quote {raw!r}: unquoted it is read as a boolean, number or null, not text")
    return raw


def parse(text):
    """Parse SKILL.md text. Return (fields dict, body, body start line). Values are str, or dict of str for metadata."""
    fm, body, body_line = split(text)
    fields, current_map = {}, None
    for idx, ln in enumerate(fm, start=2):
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        if "\t" in ln:
            raise FrontmatterError(idx, "tabs are not allowed in frontmatter")
        m = KEY.match(ln)
        if m:
            key, raw = m.group(1), m.group(2)
            if key in fields:
                raise FrontmatterError(idx, f"duplicate key {key!r}")
            if raw is None or raw == "":
                fields[key] = current_map = {}
            else:
                fields[key], current_map = scalar(raw, idx), None
            continue
        m = INDENTED.match(ln)
        if m and current_map is not None:
            sub, raw = m.group(2), m.group(3)
            if sub in current_map:
                raise FrontmatterError(idx, f"duplicate key {sub!r}")
            value = scalar(raw, idx)
            if value is None:
                raise FrontmatterError(idx, f"{sub!r} needs a value: nesting deeper than one level is not allowed")
            current_map[sub] = value
            continue
        raise FrontmatterError(idx, "not a 'key: value' line (lists, block scalars and deep nesting are not allowed)")
    return fields, body, body_line
