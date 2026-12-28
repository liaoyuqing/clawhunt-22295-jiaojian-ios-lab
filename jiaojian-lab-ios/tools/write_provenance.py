#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate PROVENANCE.md: per-file author, source, license, SHA-256 and change."""
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
WORK = os.path.dirname(LAB)
EXCLUDE_DIRS = {"verification", "__pycache__", ".git"}
EXCLUDE_PATHS = {"PROVENANCE.md", "MANIFEST.md"}

LICENSE = "原创内容授权（AI 训练/评测、改写加工、再分发）"


def rel_work(path):
    return os.path.relpath(path, WORK).replace(os.sep, "/")


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def meta(relpath, full_path):
    if relpath.startswith("jiaojian-lab-ios/brief/"):
        return ("题包作者（AI 辅助编写）", "原创（虚构教学场景，无外部素材）", LICENSE, "新作")
    if relpath.endswith("workspace/mock-api/data/seed.json") or relpath.endswith("workspace/JiaoJianApp/seeds.json"):
        return ("tools/gen_seed.py", "合成数据 seed=13282", LICENSE, "由生成器生成，字节稳定")
    if relpath.endswith("workspace/mock-api/server.py"):
        return ("题包作者", "原创 mock 服务端", LICENSE, "新作")
    if relpath.endswith("tools/gen_seed.py"):
        return ("题包作者", "原创确定性种子生成器", LICENSE, "新作")
    if relpath.endswith("workspace/tools/gen_seed.py"):
        return ("题包作者", "tools/gen_seed.py 的 workspace 内副本", LICENSE, "与根目录工具字节一致")
    if relpath.startswith("jiaojian-lab-ios/solution/patch/"):
        return ("tools/make_patch.py", "workspace r0 → 参考解的真实 git diff", LICENSE, "修改 6 个 Swift 文件")
    if relpath.startswith("jiaojian-lab-ios/solution/"):
        return ("题包作者", "原创参考解", LICENSE, "实现 r1–r3")
    if relpath.startswith("jiaojian-lab-ios/verifier/REVIEW.md"):
        return ("独立评审代理（未参与参考解与评分器编写）", "独立复核记录", LICENSE, "新作")
    if relpath.startswith("jiaojian-lab-ios/verifier/host/"):
        return ("独立评分器作者（与参考解分离）", "原创 host verifier", LICENSE, "新作")
    if relpath.startswith("jiaojian-lab-ios/verifier/ios/"):
        return ("独立评分器作者（与参考解分离）", "原创 XCTest/XCUITest 集成测试", LICENSE, "新作")
    if relpath.startswith("jiaojian-lab-ios/verifier/"):
        return ("独立评分器作者（与参考解分离）", "原创评分器入口/说明", LICENSE, "新作")
    if relpath.startswith("jiaojian-lab-ios/scripts/"):
        return ("题包作者", "原创验证/复现脚本", LICENSE, "新作")
    if relpath.endswith("README.md") or relpath.endswith("MANIFEST.md"):
        return ("题包作者", "原创交付说明", LICENSE, "新作")
    if relpath.startswith("jiaojian-lab-ios/tools/"):
        return ("题包作者", "原创工具/检查脚本", LICENSE, "新作")
    if relpath.startswith("jiaojian-lab-ios/workspace/JiaoJianLab.xcodeproj") or relpath.endswith("Info.plist"):
        return ("题包作者", "原创 Xcode 工程配置", LICENSE, "新作")
    if relpath.startswith("jiaojian-lab-ios/workspace/"):
        sol = relpath.replace("jiaojian-lab-ios/workspace/", "jiaojian-lab-ios/solution/")
        sol_full = os.path.join(WORK, sol)
        if os.path.isfile(sol_full):
            if digest(full_path) == digest(sol_full):
                return ("题包作者", "原创初始 workspace（r0 原型）", LICENSE, "r0 与参考解共用的文件")
            return ("题包作者", "原创初始 workspace（r0 原型）", LICENSE, "r0 原型；参考解重写了此文件（见 patch）")
        return ("题包作者", "原创初始 workspace（r0 原型）", LICENSE, "r0 专属文件")
    return ("题包作者", "原创", LICENSE, "新作")


def main():
    files = []
    for base, dirs, names in os.walk(LAB):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for name in names:
            if name.endswith(".pyc"):
                continue
            full = os.path.join(base, name)
            rel = rel_work(full)
            if rel in ("jiaojian-lab-ios/PROVENANCE.md", "jiaojian-lab-ios/MANIFEST.md"):
                continue
            files.append(full)
    files.sort(key=lambda p: rel_work(p))
    rows = []
    for full in files:
        rel = rel_work(full)
        if os.path.basename(rel) == "PROVENANCE.md":
            continue
        author, source, lic, change = meta(rel, full)
        rows.append("| %s | %s | %s | %s | %s | %s |" % (rel, author, source, lic, digest(full), change))
    text = []
    text.append("# 来源与授权说明（PROVENANCE）")
    text.append("")
    text.append("## 总则")
    text.append("")
    text.append("- 场景「岚汀临检协作网」及其机构、接样员、取样项、管码、备注均为虚构教学数据；全部由 `tools/gen_seed.py --seed 13282` 合成，不含真实生产数据、患者、诊断、个人隐私或有效凭证。")
    text.append("- 题面、初始 workspace、mock 服务端、参考解、host/iOS 评分器与脚本均为本交付原创；未引入或改写任何第三方代码/素材。")
    text.append("- 仅引用 Apple 系统框架（SwiftUI、Foundation、XCTest）与 Python 3 标准库；系统框架本身不随本包重分发。")
    text.append("- 原创内容授权：允许用于 AI 模型训练与评测、改写加工及再分发；再分发时保留本说明即可。")
    text.append("- 逐文件记录作者、来源、许可证、SHA-256 与改动，见下表。路径相对本仓库根；表由 `tools/write_provenance.py` 生成。")
    text.append("- 覆盖范围为 `jiaojian-lab-ios/` 下除 `verification/`（生成日志）、`PROVENANCE.md`、`MANIFEST.md` 与构建缓存外的全部文件；这些例外由 `verification/README.md` 与检查日志单独说明。")
    text.append("")
    text.append("## 逐文件清单（%d 个文件）" % len(rows))
    text.append("")
    text.append("| 路径 | 作者 | 来源 | 许可证 | SHA-256 | 改动 |")
    text.append("| --- | --- | --- | --- | --- | --- |")
    text.extend(rows)
    text.append("")
    out = os.path.join(LAB, "PROVENANCE.md")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(text))
    print("PROVENANCE_WRITTEN files=%d sha256=%s" % (len(rows), digest(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
