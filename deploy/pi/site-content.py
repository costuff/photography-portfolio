#!/usr/bin/env python3
"""Turns the "Website" folder on the drive into Hugo content.

Used by update-site.sh on the Raspberry Pi. Standard library only.

  site-content.py newest DIR       newest file time (epoch seconds) in DIR, 0 if empty
  site-content.py hash DIR         fingerprint of the files in DIR (names, sizes, times)
  site-content.py apply DRIVE SITE writes the drive's content into the Hugo site in SITE
  site-content.py dedupe NEW OLD    hard-links files of NEW identical to those in OLD
  site-content.py smb-sync SHARE DIR COPY SETTLE
                                   copies DIR of the SMB share into the local folder COPY with
                                   smbclient (guest), fetching only new or changed files.
                                   Exit 0 copied, 10 the folder changed less than SETTLE seconds
                                   ago (copies nothing), 11 share not reachable.

Drive layout (everything is optional):

  <Name>/01.jpg ...                    one gallery per folder, shown in the menu
                                       (galleries/<Name>/ works too; loose photos -> "Photos")
  <Name>/gallery.md                    optional: title, weight (menu order), text
  stories/<name>/story.md + photos     texts (the Stories page)
  visual/<name>/story.md + photos      visual stories (the Visual page)
  _drafts/                             never published

Files and folders starting with "." or "_" are ignored.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
SYNC_EXT = IMAGE_EXT | {".md"}          # RAW (.DNG), TIFF, video etc. are never copied to the Pi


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


def copy_media(src_dir, dst_dir, skip=(), images_only=False):
    """Copies every visible file of src_dir (not subfolders). Image extensions become lower case."""
    count = 0
    for f in sorted(os.listdir(src_dir)):
        src = os.path.join(src_dir, f)
        if not visible(f) or f in skip or not os.path.isfile(src):
            continue
        stem, ext = os.path.splitext(f)
        if images_only and ext.lower() not in IMAGE_EXT:
            continue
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


RESERVED = {"stories", "visual", "galleries", "writing", "series", "about", "contact"}


def pretty(name):
    """Folder name -> menu title: "balcony" -> "Balcony", "night-walk" -> "Night walk"."""
    title = re.sub(r"[-_]+", " ", unicodedata.normalize("NFC", name)).strip()
    return title[:1].upper() + title[1:]


def has_images(path):
    return any(os.path.splitext(f)[1].lower() in IMAGE_EXT and visible(f) for f in os.listdir(path))


def gallery_sources(drive):
    """Every folder with photos is a gallery: galleries/<Name>/ and any top-level folder
    except stories/ and visual/. Photos lying loose in the top folder make a gallery "Photos"."""
    sources = [(name, os.path.join(drive, "galleries", name))
               for name in subfolders(os.path.join(drive, "galleries"))]
    sources += [(name, os.path.join(drive, name)) for name in subfolders(drive)
                if name.lower() not in ("galleries", "stories", "visual")]
    if os.path.isdir(drive) and has_images(drive):
        sources.append(("Photos", drive))
    return [(name, src) for name, src in sources if has_images(src)]


def apply_galleries(drive, content):
    galleries, used = [], set()
    for name, src in gallery_sources(drive):
        fm, body = [], ""
        meta = os.path.join(src, "gallery.md")
        if os.path.isfile(meta):
            fm, body = split_front_matter(read_index(meta))
        weight = fm_get(fm, "weight")
        ident = slugify(name) or "gallery"
        if ident.lower() in RESERVED:
            ident += "-photos"
        while ident.lower() in used:
            ident += "-2"
        used.add(ident.lower())
        galleries.append({
            "src": src,
            "ident": ident,
            "title": fm_get(fm, "title") or pretty(name),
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
        n = copy_media(g["src"], dst, images_only=True)
        print(f"gallery {g['ident']}: {n} photos")

    # The theme needs menu weights 1, 2, 3... without gaps: galleries first, then the rest.
    for i, (d, (text, _, _)) in enumerate(sorted(pages.items(), key=lambda p: p[1][1]), start=len(galleries) + 1):
        text = re.sub(r"(?m)^(\s+weight\s*:\s*)\d+", rf"\g<1>{i}", text, count=1)
        with open(os.path.join(content, d, "index.md"), "w", encoding="utf-8") as fh:
            fh.write(text)
    return len(galleries), pages


def lower_image_ext(text):
    """Photos are copied with lower-case extensions, so "R0000004.JPG" in a story must match."""
    return re.sub(r"\.(jpe?g|png|webp)\b", lambda m: m.group(0).lower(), text, flags=re.IGNORECASE)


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
        # never publish the photo files themselves, only the resized versions Hugo makes
        fm = [line for line in fm if not re.match(r"^(build|  publishResources)\s*:", line)]
        extra = [f"layout: {layout}", "build:", "  publishResources: false"]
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
            fh.write(lower_image_ext("\n".join(["---", *fm, *extra, "---", "", body.strip(), ""])))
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


SMB_ENTRY = re.compile(r"^  (.+?)\s+([A-Z]*)\s+(\d+)\s+(\w{3} \w{3} +\d+ \d\d:\d\d:\d\d \d{4})$")


def smbclient(share, folder, commands):
    # -D: start in that folder, and stop with an error if it does not exist
    cmd = ["smbclient", share, "-U", os.environ.get("SMB_USER", "guest%"), "-m", "SMB3", "-D", folder]
    return subprocess.run(cmd, input="\n".join(commands) + "\n", capture_output=True,
                          text=True, timeout=600)


def parse_listing(text, base):
    """smbclient 'recurse ON; ls' output -> {relative path: (size, mtime)}, dirs excluded."""
    base = base.strip("\\/").replace("/", "\\").lower()
    files, folder = {}, ""
    for line in text.splitlines():
        if line.startswith("\\"):
            folder = line.strip().strip("\\")
            if folder.lower().startswith(base):
                folder = folder[len(base):].strip("\\")
            continue
        m = SMB_ENTRY.match(line)
        if not m or "D" in m.group(2):
            continue
        rel = "/".join(p for p in folder.split("\\") if p) + "/" + m.group(1) if folder else m.group(1)
        if all(visible(part) for part in rel.split("/")) \
                and os.path.splitext(rel)[1].lower() in SYNC_EXT:
            mtime = time.mktime(time.strptime(re.sub(" +", " ", m.group(4)), "%a %b %d %H:%M:%S %Y"))
            files[unicodedata.normalize("NFC", rel)] = (int(m.group(3)), int(mtime))
    return files


WORKING_EDGE = 3000   # the Pi keeps photos at most this big (long edge); the site uses up to 2500


def shrink(path):
    """Camera original -> working copy: at most WORKING_EDGE px, JPEG q90, EXIF and colour
    profile kept (the orientation tag too, Hugo rotates when it builds). Needs Pillow."""
    try:
        from PIL import Image
    except ImportError:
        return False
    with Image.open(path) as im:
        if im.format not in ("JPEG", "PNG", "WEBP") or max(im.size) <= WORKING_EDGE:
            return False
        fmt, extra = im.format, {}
        for key in ("exif", "icc_profile"):
            if im.info.get(key):
                extra[key] = im.info[key]
        im.thumbnail((WORKING_EDGE, WORKING_EDGE), Image.LANCZOS)
        if fmt in ("JPEG", "WEBP"):
            extra["quality"] = 90
        tmp = path + ".small"
        im.save(tmp, fmt, **extra)
    os.replace(tmp, path)
    return True


def cmd_smb_sync(share, folder, copy, settle):
    for attempt in range(3):  # a sleeping disk or a busy network can time out once
        res = smbclient(share, folder, ["recurse ON", "ls"])
        failed = res.returncode != 0 or "NT_STATUS_" in res.stdout + res.stderr
        if not failed or "NOT_FOUND" in res.stdout + res.stderr:
            break
        time.sleep(10)
    if failed:
        print((res.stderr or res.stdout).strip().splitlines()[-1:], file=sys.stderr)
        sys.exit(11)
    remote = parse_listing(res.stdout, folder)
    newest = max((m for _, m in remote.values()), default=0)
    if time.time() - newest < int(settle):
        sys.exit(10)

    # The copy holds smaller working versions, so changes are tracked against what the
    # drive had (size + time of the original), kept in .manifest.json.
    os.makedirs(copy, exist_ok=True)
    manifest_path = os.path.join(copy, ".manifest.json")
    try:
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = {k: tuple(v) for k, v in json.load(fh).items()}
    except (OSError, ValueError):
        manifest = {}
    for dirpath, _, filenames in os.walk(copy):  # leftovers of an interrupted run
        for f in filenames:
            if f.endswith((".part", ".small")):
                os.remove(os.path.join(dirpath, f))
    local = {unicodedata.normalize("NFC", os.path.relpath(p, copy)) for p in walk_files(copy)}
    fetch = sorted(rel for rel, meta in remote.items() if rel not in local or manifest.get(rel) != meta)
    for rel in local - set(remote):
        os.remove(os.path.join(copy, rel))
        manifest.pop(rel, None)

    shrunk = 0
    if fetch:
        cmds = []
        for rel in fetch:
            if '"' in rel:
                print(f"skip {rel}: name contains a quote", file=sys.stderr)
                continue
            dst = os.path.join(copy, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            cmds.append(f'get "{rel.replace("/", chr(92))}" "{dst}.part"')
        smbclient(share, folder, cmds)
        for rel in fetch:
            dst = os.path.join(copy, rel)
            if not (os.path.exists(dst + ".part") and os.path.getsize(dst + ".part") == remote[rel][0]):
                print(f"could not fetch {rel}", file=sys.stderr)
                if os.path.exists(dst + ".part"):
                    os.remove(dst + ".part")
                save_manifest(manifest_path, manifest)
                sys.exit(11)
            if os.path.splitext(rel)[1].lower() in IMAGE_EXT:
                try:
                    shrunk += shrink(dst + ".part")
                except OSError as err:
                    print(f"could not read {rel} as a photo: {err}", file=sys.stderr)
            os.replace(dst + ".part", dst)
            os.utime(dst, (remote[rel][1], remote[rel][1]))
            manifest[rel] = remote[rel]
    save_manifest(manifest_path, {k: v for k, v in manifest.items() if k in remote})
    # remove folders that became empty
    for dirpath, _, _ in sorted(os.walk(copy), key=lambda w: -len(w[0])):
        if dirpath != copy and not os.listdir(dirpath):
            os.rmdir(dirpath)
    print(f"{len(remote)} files on the drive, {len(fetch)} fetched, {shrunk} made smaller")


def save_manifest(path, manifest):
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, sort_keys=True)
    os.replace(path + ".tmp", path)


def cmd_dedupe(new, old):
    """Hard-links files of NEW that are identical to the same file in OLD, so two
    releases share their photos on disk instead of storing them twice."""
    import filecmp
    saved = 0
    for path in walk_files(new):
        other = os.path.join(old, os.path.relpath(path, new))
        try:
            if os.path.isfile(other) and os.path.getsize(other) == os.path.getsize(path) \
                    and filecmp.cmp(path, other, shallow=False):
                saved += os.path.getsize(path)
                tmp = path + ".lnk"
                os.link(other, tmp)
                os.replace(tmp, path)
        except OSError:
            pass
    print(f"shared {saved / 1048576:.1f} MB with the previous version")


def main(argv):
    if len(argv) == 3 and argv[1] == "newest":
        cmd_newest(argv[2])
    elif len(argv) == 3 and argv[1] == "hash":
        cmd_hash(argv[2])
    elif len(argv) == 4 and argv[1] == "dedupe":
        cmd_dedupe(argv[2], argv[3])
    elif len(argv) == 6 and argv[1] == "smb-sync":
        cmd_smb_sync(*argv[2:])
    elif len(argv) == 4 and argv[1] == "apply":
        cmd_apply(argv[2], argv[3])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
