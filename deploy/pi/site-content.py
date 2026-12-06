#!/usr/bin/env python3
"""Turns the "Website" folder on the drive into Hugo content.

Used by update-site.sh on the Raspberry Pi. Standard library only.

  site-content.py newest DIR       newest file time (epoch seconds) in DIR, 0 if empty
  site-content.py hash DIR         fingerprint of the files in DIR (names, sizes, times)
  site-content.py apply DRIVE SITE writes the drive's content into the Hugo site in SITE

Drive layout (everything is optional):

  galleries/<Name>/01.jpg ...          one gallery per folder, shown in the menu
  galleries/<Name>/gallery.md          optional: title, weight (menu order), text
  stories/<name>/story.md + photos     texts (the Stories page)
  visual/<name>/story.md + photos      visual stories (the Visual page)
  _drafts/                             never published

Files and folders starting with "." or "_" are ignored.
"""

import hashlib
import os
import re
import shutil
import sys
import unicodedata
from datetime import datetime, timezone

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}


def visible(name):
    return not name.startswith((".", "_"))


def walk_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if visible(d))
        for f in sorted(filenames):
            if visible(f):
                yield os.path.join(dirpath, f)


def cmd_newest(root):
    newest = 0.0
    for path in walk_files(root):
        try:
            newest = max(newest, os.stat(path).st_mtime)
        except OSError:
            pass
    print(int(newest))


def cmd_hash(root):
    h = hashlib.sha256()
    for path in walk_files(root):
        st = os.stat(path)
        rel = unicodedata.normalize("NFC", os.path.relpath(path, root))
        h.update(f"{rel}\0{st.st_size}\0{int(st.st_mtime)}\n".encode())
    print(h.hexdigest())


def slugify(name):
    """Folder name -> URL-safe name. Keeps Greek letters, drops spaces and symbols."""
    name = unicodedata.normalize("NFC", name).strip()
    name = re.sub(r"[^\w\s-]", "", name, flags=re.UNICODE)
    return re.sub(r"[\s_-]+", "-", name).strip("-")


def split_front_matter(text):
    """Returns (front matter lines, body). Only '---' YAML front matter is understood."""
    text = text.lstrip("﻿")
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[1:i], "\n".join(lines[i + 1:])
    return [], text


def fm_get(fm, key):
    for line in fm:
        m = re.match(rf"^{re.escape(key)}\s*:\s*(.*)$", line)
        if m:
            return m.group(1).strip().strip("'\"")
    return None


def fm_has(fm, key):
    return any(re.match(rf"^{re.escape(key)}\s*:", line) for line in fm)


def quote(value):
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def link_or_copy(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def copy_media(src_dir, dst_dir, skip=()):
    """Copies every visible file of src_dir (not subfolders). Image extensions become lower case."""
    count = 0
    for f in sorted(os.listdir(src_dir)):
        src = os.path.join(src_dir, f)
        if not visible(f) or f in skip or not os.path.isfile(src):
            continue
        stem, ext = os.path.splitext(f)
        if ext.lower() in IMAGE_EXT:
            f = stem + ext.lower()
            count += 1
        link_or_copy(src, os.path.join(dst_dir, unicodedata.normalize("NFC", f)))
    return count


def subfolders(path):
    if not os.path.isdir(path):
        return []
    return sorted(d for d in os.listdir(path) if visible(d) and os.path.isdir(os.path.join(path, d)))


def read_index(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def menu_pages(content):
    """Repo pages that are in the main menu: {folder: (text, weight, is_gallery)}."""
    pages = {}
    for d in subfolders(content):
        index = os.path.join(content, d, "index.md")
        if not os.path.isfile(index):
            continue
        text = read_index(index)
        fm, _ = split_front_matter(text)
        weight = None
        for line in fm:
            m = re.match(r"^\s+weight\s*:\s*(\d+)", line)
            if m:
                weight = int(m.group(1))
                break
        if weight is None:
            continue
        pages[d] = (text, weight, fm_get(fm, "layout") == "single")
    return pages


def apply_galleries(drive, content):
    galleries = []
    for name in subfolders(os.path.join(drive, "galleries")):
        src = os.path.join(drive, "galleries", name)
        fm, body = [], ""
        meta = os.path.join(src, "gallery.md")
        if os.path.isfile(meta):
            fm, body = split_front_matter(read_index(meta))
        weight = fm_get(fm, "weight")
        galleries.append({
            "src": src,
            "ident": slugify(name) or "gallery",
            "title": fm_get(fm, "title") or unicodedata.normalize("NFC", name),
            "order": int(weight) if weight and weight.isdigit() else 1000,
            "body": body.strip(),
        })
    pages = menu_pages(content)
    if not galleries:
        return 0, pages
    galleries.sort(key=lambda g: (g["order"], g["title"].lower()))

    # The drive's galleries replace the example galleries that ship with the code.
    unified_alt = None
    for d, (text, _, is_gallery) in list(pages.items()):
        if is_gallery:
            unified_alt = unified_alt or fm_get(split_front_matter(text)[0], "unifiedAlt")
            shutil.rmtree(os.path.join(content, d))
            del pages[d]

    for i, g in enumerate(galleries, start=1):
        dst = os.path.join(content, g["ident"])
        if os.path.exists(dst):
            shutil.rmtree(dst)
        os.makedirs(dst)
        lines = [
            "---",
            "type: _default",
            "layout: single",
            f"url: /{g['ident'].lower()}/",
            "menu:",
            "  main:",
            f"    weight: {i}",
            f"    identifier: {g['ident']}",
            f"    title: {quote(g['title'])}",
        ]
        if unified_alt:
            lines.append(f"unifiedAlt: {quote(unified_alt)}")
        lines += ["build:", "  publishResources: false", "---", "", g["body"], ""]
        with open(os.path.join(dst, "index.md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        n = copy_media(g["src"], dst, skip={"gallery.md"})
        print(f"gallery {g['ident']}: {n} photos")

    # The theme needs menu weights 1, 2, 3... without gaps: galleries first, then the rest.
    for i, (d, (text, _, _)) in enumerate(sorted(pages.items(), key=lambda p: p[1][1]), start=len(galleries) + 1):
        text = re.sub(r"(?m)^(\s+weight\s*:\s*)\d+", rf"\g<1>{i}", text, count=1)
        with open(os.path.join(content, d, "index.md"), "w", encoding="utf-8") as fh:
            fh.write(text)
    return len(galleries), pages


def apply_entries(drive, content, kind, section, layout):
    count = 0
    for name in subfolders(os.path.join(drive, kind)):
        src = os.path.join(drive, kind, name)
        story = os.path.join(src, "story.md")
        if not os.path.isfile(story):
            print(f"skip {kind}/{name}: no story.md", file=sys.stderr)
            continue
        fm, body = split_front_matter(read_index(story))
        fm = [line for line in fm if not re.match(r"^layout\s*:", line)]
        extra = [f"layout: {layout}"]
        if not fm_has(fm, "title"):
            title = re.sub(r"[-_]+", " ", unicodedata.normalize("NFC", name)).strip()
            extra.append(f"title: {quote(title[:1].upper() + title[1:])}")
        if not fm_has(fm, "date"):
            mtime = datetime.fromtimestamp(os.stat(story).st_mtime, tz=timezone.utc)
            extra.append(f"date: {mtime.strftime('%Y-%m-%dT%H:%M:%SZ')}")
        dst = os.path.join(content, section, slugify(name) or "untitled")
        if os.path.exists(dst):
            shutil.rmtree(dst)
        os.makedirs(dst)
        with open(os.path.join(dst, "index.md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(["---", *fm, *extra, "---", "", body.strip(), ""]))
        copy_media(src, dst, skip={"story.md"})
        count += 1
    if count:
        print(f"{kind}: {count}")
    return count


def cmd_apply(drive, site):
    content = os.path.join(site, "content")
    if not os.path.isdir(content):
        sys.exit(f"{site} has no content folder")
    apply_galleries(drive, content)
    apply_entries(drive, content, "stories", "writing", "story")
    apply_entries(drive, content, "visual", "series", "series")


def main(argv):
    if len(argv) == 3 and argv[1] == "newest":
        cmd_newest(argv[2])
    elif len(argv) == 3 and argv[1] == "hash":
        cmd_hash(argv[2])
    elif len(argv) == 4 and argv[1] == "apply":
        cmd_apply(argv[2], argv[3])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
