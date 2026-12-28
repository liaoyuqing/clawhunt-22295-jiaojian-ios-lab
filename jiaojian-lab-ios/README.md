# jiaojian-lab-ios — 《交签》SwiftUI iOS 接口联调题包

面向 AI 模型训练与评测的「一单交一道完整题」交付包。场景「岚汀临检协作网」、机构、接样员、取样项、管码与备注全部由 `tools/gen_seed.py --seed 13282` 合成，属虚构教学数据，不连接任何真实检验机构、患者、诊断或生产系统。

## 包内容

| 目录/文件 | 作用 |
| --- | --- |
| `brief/task.md` | 完整任务说明（背景、r1–r3 目标、接口要点、运行方式、约束） |
| `brief/feedback-r1.md` `feedback-r2.md` `feedback-r3.md` | 三轮递进反馈（保留已有功能、多轮修改） |
| `brief/openapi.yaml` | mock 接口契约（OpenAPI 3.0.3，含错误、重放、412、422 语义） |
| `brief/rubric.md` | 评分量规与正确性清单 |
| `workspace/` | 初始 workspace（r0 原型 + mock + 种子 + Xcode 工程） |
| `solution/` | 参考解完整源码（6 个文件相对 r0 重写）与可应用补丁 |
| `verifier/host/` | 跨平台评分器（Python 3 标准库）与 cli 级客户端 fixture |
| `verifier/ios/` | XCTest/XCUITest 集成测试（需 macOS + Xcode 16.2） |
| `tools/` | 种子生成、patch 生成、打包检查、来源检查 |
| `scripts/verify.sh`、`scripts/cold-start.sh` | 全量验证入口（host 层跨平台；Xcode 层仅 macOS） |
| `PROVENANCE.md` | 逐文件作者、来源、授权、SHA-256、改动 |
| `MANIFEST.md` | 题包清单与关键产物摘要 |
| `verification/` | 真实运行日志与证据（见 `verification/README.md`） |

## 快速开始（任意系统，Python 3.9+）

```bash
# 1) mock 可独立启动；默认端口 8137，也可 --port 0 由系统分配
python3 tools/gen_seed.py --seed 13282
python3 workspace/mock-api/server.py --port 8137 --data workspace/mock-api/data/seed.json
# 另开终端：
python3 verifier/host/run_verifier.py --client-module clients.ref_client
python3 verifier/host/run_verifier.py --client-module clients.alt_b_client
python3 verifier/host/run_mutants.py
```

预期（本机 Windows 实测）：`VERIFIER_OK 12/12`（ref）、`VERIFIER_OK 12/12`（alt_b）、`MUTANTS_KILLED 8/8`；退出码均为 0。一次跑全量：

```bash
bash verifier/run.sh            # ref + alt_b + 8 变异体
bash verifier/run_mutants.sh    # 只跑变异体
python3 tools/check_package.py  # PACKAGE_OK checks=...
python3 tools/check_provenance.py  # PROVENANCE_OK files=...
bash scripts/cold-start.sh      # 两次独立 mock 进程摘要一致 → VERIFIER 层 REPRODUCIBLE_HOST=YES
```

## iOS 工程（macOS 14.6+ / Xcode 16.2 / iOS 18.2 Simulator）

- 打开 `workspace/JiaoJianLab.xcodeproj`，scheme `JiaoJianLab`，三个 target：app、unit test、UI test。
- `JiaoJianKit` 与 `JiaoJianApp` 的源码编入同一 app 模块 `JiaoJianLab`；`JiaoJianKit` 是职责/源码边界，不是独立动态 framework。
- 测试 target 直接编译 `../verifier/ios/JiaoJianKitTests.swift` 与 `../verifier/ios/JiaoJianUITests.swift`（引用相对 Xcode 工程路径），不要删除该目录。
- app 通过环境变量 `JIAOJIAN_BASE_URL`（默认本机回环 8137）与 `JIAOJIAN_BOOTSTRAP`（默认 `REF-13282-BOOT`）注入 mock 地址与初始 refresh code；scheme 已带上这两个环境变量。
- 全量 iOS 验证：`bash scripts/verify.sh`（会先起 mock，再 `xcodebuild test`；仅 macOS 会执行）。

> 限制（如实说明）：本交付的原始运行环境是 Windows，没有 Swift 编译器或 Xcode，因此 `verifier/ios/*.swift`、`workspace/JiaoJianLab.xcodeproj` 与 `scripts/verify.sh` 的 xcodebuild 部分**只写出、未编译/未实跑**。已实跑的是 host 层：Python mock、12 个场景、alt_b、8 个变异体、种子复现、打包/来源检查。请在 macOS 上按上文执行一次以确认 iOS 层。

## 来源与授权

题面、初始 workspace、mock、参考解与评分器为本交付原创；未使用第三方素材或代码，仅引用 Apple 系统框架（不重分发）与 Python 标准库。全部场景数据为 seed 13282 合成，无真实生产数据、隐私或凭证。原创内容授权 AI 模型训练与评测、改写加工及再分发；详见 `PROVENANCE.md`。
