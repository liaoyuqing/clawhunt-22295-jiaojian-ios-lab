#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build solution/patch/0001-integrate-api.patch from workspace r0 -> solution.

The patch is produced with git diff --no-index against two temporary trees
so the hunk headers are real. Paths are normalised to apply from workspace/
with `git apply -p1`. The script also applies the patch to a fresh copy of
the workspace and compares the result with solution/.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
PARTS = ["JiaoJianApp", "JiaoJianKit"]
PATCH = os.path.join(LAB, "solution", "patch", "0001-integrate-api.patch")


def copy_part(src_root, dst_root):
    for part in PARTS:
        src = os.path.join(src_root, part)
        dst = os.path.join(dst_root, part)
        if os.path.isdir(src):
            shutil.copytree(src, dst)


def snapshot(root):
    files = {}
    for base, _, names in os.walk(root):
        for name in names:
            full = os.path.join(base, name)
            rel = os.path.relpath(full, root)
            if ".git" in rel.split(os.sep):
                continue
            with open(full, "rb") as fh:
                files[rel] = fh.read()
    return files


def main():
    work = tempfile.mkdtemp(prefix="jiaojian-patch-")
    a = os.path.join(work, "A")
    b = os.path.join(work, "B")
    c = os.path.join(work, "C")
    os.makedirs(a)
    os.makedirs(b)
    os.makedirs(c)
    copy_part(os.path.join(LAB, "workspace"), a)
    copy_part(os.path.join(LAB, "solution"), b)
    proc = subprocess.run(["git", "diff", "--no-index", "--binary", "--", "A", "B"],
                          cwd=work, capture_output=True)
    text = proc.stdout
    if proc.returncode not in (0, 1):
        sys.stderr.write(proc.stderr.decode("utf-8", "replace"))
        return 2
    text = text.replace(b"a/A/", b"a/").replace(b"b/B/", b"b/")
    os.makedirs(os.path.dirname(PATCH), exist_ok=True)
    with open(PATCH, "wb") as fh:
        fh.write(text)
    copy_part(os.path.join(LAB, "workspace"), c)
    subprocess.run(["git", "init", "-q"], cwd=c, check=True)
    subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=c, check=True)
    apply_proc = subprocess.run(["git", "apply", "--whitespace=nowarn", PATCH],
                                cwd=c, capture_output=True)
    if apply_proc.returncode != 0:
        sys.stderr.write(apply_proc.stderr.decode("utf-8", "replace"))
        print("PATCH_APPLY_FAILED")
        return 1
    same = snapshot(c) == snapshot(b)
    changed = len([line for line in text.splitlines() if line.startswith(b"diff --git")])
    print("PATCH_WRITTEN files=%d bytes=%d changed_files=%d" % (len(snapshot(b)), len(text), changed))
    if not same:
        left = sorted(set(snapshot(c)) - set(snapshot(b)))
        right = sorted(set(snapshot(b)) - set(snapshot(c)))
        snap_c = snapshot(c)
        snap_b = snapshot(b)
        differing = sorted(k for k in set(snap_c) & set(snap_b) if snap_c[k] != snap_b[k])
        print("PATCH_TREE_DIFF missing=%r extra=%r differing=%r" % (left, right, differing))
        return 1
    print("PATCH_APPLIES_TO_R0_AND_MATCHES_SOLUTION YES")
    shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
