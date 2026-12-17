#!/usr/bin/env python3
"""Find the folder links inside a folder before anything deletes it, and optionally unlink them without touching targets.

  python scripts/find_links.py FOLDER            report only (the default)
  python scripts/find_links.py FOLDER --unlink   remove each folder link that points outside FOLDER

A folder link is a directory symbolic link or an NTFS junction (a "mount point" reparse point). The walk never
enters one, so it cannot reach a target. A folder link that points outside FOLDER is the danger: a recursive delete
that follows it empties the target, for example a node_modules junction into another checkout. Links that point
inside FOLDER are counted, not listed: deleting through them removes only what is being deleted anyway. File
links are ignored: deleting one never touches its target. OneDrive placeholders are reparse points too, but they
are real folders and are walked like any other.

--unlink removes the link entry only (it never deletes a real file or folder), then compares the target before
and after: "target intact" means it still exists with the same number of entries.

Exit 0: no outside folder links left and every folder was read. 1: outside links found (report mode), one could not
be unlinked, or some folders could not be read. 2: FOLDER is missing, or is itself a link.
Standard library only, Python 3.8 or later. Junctions exist only on Windows.
"""
import argparse
import ntpath
import os
import stat
import sys

MOUNT_POINT = 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT: a junction (or a volume mount point)
SYMLINK_TAG = 0xA000000C  # IO_REPARSE_TAG_SYMLINK
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def link_kind(path, st=None):
    """'dir' for a junction or directory symlink, 'file' for a file symlink, None for anything else."""
    try:
        st = st or os.lstat(path)
    except OSError:
        return None
    attrs = getattr(st, "st_file_attributes", 0)
    tag = getattr(st, "st_reparse_tag", 0)
    if attrs & REPARSE and tag == MOUNT_POINT:
        return "dir"
    if stat.S_ISLNK(st.st_mode) or (attrs & REPARSE and tag == SYMLINK_TAG):
        if attrs & getattr(stat, "FILE_ATTRIBUTE_DIRECTORY", 0x10) or os.path.isdir(path):
            return "dir"
        return "file"
    return None


def clean(path):
    """Strip Windows' \\\\?\\ and \\??\\ prefixes so paths compare."""
    if path.startswith(("\\\\?\\UNC\\", "\\??\\UNC\\")):
        return "\\\\" + path[8:]
    if path.startswith(("\\\\?\\", "\\??\\")):
        return path[4:]
    return path


def resolve(path):
    return os.path.normcase(os.path.realpath(clean(path)))


def target_of(link):
    """The link's target as an absolute path, or None if it cannot be read or is not a plain path."""
    try:
        raw = clean(os.readlink(link))
    except OSError:
        return None
    if os.name == "nt" and raw.startswith("Volume{"):
        return None  # a volume mount point: never treat it as inside
    return os.path.normpath(os.path.join(os.path.dirname(link), raw))


def inside(target, root_real):
    try:
        return os.path.commonpath([resolve(target), root_real]) == root_real
    except ValueError:  # different drives
        return False


def entry_count(path):
    try:
        return len(os.listdir(path))
    except OSError:
        return None


def walk_links(root, unreadable):
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            entries = list(os.scandir(folder))
        except OSError as e:
            unreadable.append(folder)
            print(f"find_links: cannot read {folder}: {e.strerror}", file=sys.stderr)
            continue
        for entry in entries:
            try:
                kind = link_kind(entry.path, entry.stat(follow_symlinks=False))
            except OSError:
                kind = link_kind(entry.path)
            if kind == "dir":
                yield entry.path
            elif kind is None and entry.is_dir(follow_symlinks=False):
                stack.append(entry.path)


def unlink(link):
    """Remove a folder link entry. Neither call follows the link or deletes the target's contents."""
    try:
        os.rmdir(link)  # a junction, or a directory symlink on Windows
    except OSError as first:
        try:
            os.unlink(link)  # a directory symlink on Linux and macOS
        except OSError:
            raise first


def run(argv=None):
    if sys.version_info < (3, 8):
        print("find_links: needs Python 3.8 or later", file=sys.stderr)
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--unlink", action="store_true", help="remove the folder links that point outside FOLDER")
    a = ap.parse_args(argv)
    root = os.path.abspath(clean(a.folder))
    if link_kind(root):
        print(f"find_links: {a.folder} is itself a link; pass the real folder, never a link into it", file=sys.stderr)
        return 2
    if not os.path.isdir(root):
        print(f"find_links: {a.folder} is not a folder", file=sys.stderr)
        return 2
    root_real = resolve(root)
    outside, internal, failed, unreadable = [], 0, 0, []
    for link in walk_links(root, unreadable):
        target = target_of(link)
        if target is not None and inside(target, root_real):
            internal += 1
        else:
            outside.append((link, target))
    for link, target in outside:
        shown = target if target is not None else "(target unreadable)"
        if not a.unlink:
            print(f"OUTSIDE  {link} -> {shown}")
            continue
        before = entry_count(target) if target is not None else None
        try:
            unlink(link)
        except OSError as e:
            failed += 1
            print(f"FAILED   {link}: {e.strerror}")
            continue
        after = entry_count(target) if target is not None else None
        if target is None:
            state = "target unknown; check it by hand"
        elif before is None:
            state = "target was already missing"
        elif after == before:
            state = f"target intact, {after} entries"
        else:
            state = f"TARGET CHANGED: {before} entries before, {after} after"
            failed += 1
        print(f"UNLINKED {link} -> {shown} ({state})")
    print(f"find_links: {len(outside)} folder link(s) pointing outside, {internal} pointing inside {root}")
    if unreadable:
        print(f"find_links: {len(unreadable)} folder(s) not scanned (could not be read): the result is incomplete")
    if failed or unreadable:
        return 1
    if outside and not a.unlink:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run())
