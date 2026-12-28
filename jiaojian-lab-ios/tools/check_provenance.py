#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify PROVENANCE.md covers every shipped file and every SHA-256 matches."""
import hashlib
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
WORK = os.path.dirname(LAB)
EXCLUDE_DIRS = {"verification", "__pycache__", ".git"}


def rel_work(path):
    return os.path.relpath(path, WORK).replace(os.sep, "/")


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def expected_files():
    paths = []
    for base, dirs, names in os.walk(LAB):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for name in names:
            if name.endswith(".pyc"):
                continue
            rel = rel_work(os.path.join(base, name))
            if rel in ("jiaojian-lab-ios/PROVENANCE.md", "jiaojian-lab-ios/MANIFEST.md"):
                continue
            paths.append(rel)
    return set(paths)


def main():
    with open(os.path.join(LAB, "PROVENANCE.md"), "rb") as fh:
        text = fh.read().decode("utf-8")
    rows = {}
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 6 or cells[0] in ("路径", "---"):
            continue
        path, author, source, lic, sha, change = cells
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            print("PROVENANCE_FAIL bad_hash_format " + path)
            return 1
        full = os.path.join(WORK, path)
        if not os.path.isfile(full):
            print("PROVENANCE_FAIL missing " + path)
            return 1
        if digest(full) != sha:
            print("PROVENANCE_FAIL hash_mismatch " + path)
            return 1
        rows[path] = sha
    expected = expected_files()
    missing = sorted(expected - set(rows))
    extra = sorted(set(rows) - expected)
    if missing or extra:
        print("PROVENANCE_FAIL missing=%r extra=%r" % (missing, extra))
        return 1
    print("PROVENANCE_OK files=%d sha256=%s" % (len(rows), digest(os.path.join(LAB, "PROVENANCE.md"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
