# MANIFEST — jiaojian-lab-ios

- 题目：《交签》临检样本交接 SwiftUI iOS 接口联调（jiaojian-lab-ios，seed 13282）
- 类型：一单交一道完整题（任务说明 + 初始 workspace + 参考解 + verifier + 来源与授权）
- 平台：SwiftUI iOS 18.2 Simulator，Xcode 16.2，macOS 14.6+；评分器 host 层仅需 Python 3 标准库
- 生成日期：2026-12-29

## 顶层清单

```text
jiaojian-lab-ios/
  README.md
  MANIFEST.md
  PROVENANCE.md
  brief/        task.md, feedback-r1..r3.md, openapi.yaml, rubric.md
  workspace/    JiaoJianLab.xcodeproj/, JiaoJianApp/, JiaoJianKit/, mock-api/, tools/, seeds
  solution/     JiaoJianApp/, JiaoJianKit/, patch/0001-integrate-api.patch
  verifier/     host/ (12 场景 + oracle + ref + alt_b + 8 变异体), ios/ (2 个 Swift 测试), README.md, REVIEW.md
  tools/        gen_seed.py, make_patch.py, check_package.py, check_provenance.py, write_provenance.py
  scripts/      verify.sh, cold-start.sh
  verification/ 真实运行日志（README.md 索引）
```

## 关键产物

| 产物 | 摘要 |
| --- | --- |
| seed | 64 个取样项、4 站点、3 接样员、113 个唯一管码；状态 pending 56 / collected 5 / handed_over 3；`sha256=c516456895ad4a061d5900b5500b96b8ea17830c749d7645d8a9fdf8d1bdd5be` |
| 参考解 | `solution/JiaoJianKit` 六个 Swift 文件 + `solution/JiaoJianApp`；相对 r0 重写 6 个文件（见 patch，33,611 bytes） |
| 参考解差异 | `solution/patch/0001-integrate-api.patch` 可由 `git apply -p1` 从 `workspace/` 应用，应用后与 `solution/` 树一致（由 tools/make_patch.py 实测） |
| host verifier | 12 场景；ref 12/12；alt_b 12/12；8/8 变异体失败 |
| iOS 测试 | `verifier/ios/JiaoJianKitTests.swift`、`JiaoJianUITests.swift`，需 macOS/Xcode；本交付未实跑 |
| Xcode 工程 | 手写 `project.pbxproj`（objectVersion 56）+ 共享 scheme；ID 引用 67/67 自洽、括号平衡；实际编译需 macOS |

## 预期命令结果

- `python3 tools/check_package.py` → `PACKAGE_OK checks=...`（exit 0）
- `python3 tools/check_provenance.py` → `PROVENANCE_OK files=...`（exit 0）
- `python3 verifier/host/run_verifier.py --client-module clients.ref_client` → `VERIFIER_OK 12/12`
- `python3 verifier/host/run_verifier.py --client-module clients.alt_b_client` → `VERIFIER_OK 12/12`
- `python3 verifier/host/run_mutants.py` → `MUTANTS_KILLED 8/8`
- `bash scripts/cold-start.sh` → `REPRODUCIBLE_HOST=YES`；macOS 上追加 `REPRODUCIBLE=YES`
- macOS：`bash scripts/verify.sh` → `VERIFY_OK`（其中 `xcodebuild test` 需 Xcode 16.2）

## 素材与伦理

全部机构、人员、取样项、管码、备注为合成教学数据；无真实医疗/患者/诊断数据。详见 `PROVENANCE.md`。
