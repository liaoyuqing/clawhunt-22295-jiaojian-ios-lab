# clawhunt-22295-jiaojian-ios-lab — 《交签》SwiftUI iOS 接口联调题包

本仓库是 ClawHunt pid 22295（Kestrel Works，中标价 7666 分，fixed-price，6 个工作日承诺）的交付物：一道完整的「接口联调」类 SwiftUI iOS 题目，含任务说明、初始 workspace、参考解、评分器与来源授权说明。

场景「岚汀临检协作网」为虚构教学背景；机构、接样员、取样项、管码、备注全部由 `tools/gen_seed.py --seed 13282` 合成，不含真实生产数据、患者、诊断、个人隐私或有效凭证。

## 交付清单

| 路径 | 内容 |
| --- | --- |
| `jiaojian-lab-ios/` | 完整题包（README/MANIFEST/PROVENANCE、brief、workspace、solution、verifier、tools、scripts） |
| `jiaojian-lab-ios/brief/task.md` | 任务说明；`feedback-r1..r3.md` 三轮反馈；`openapi.yaml` 接口契约；`rubric.md` 评分量规 |
| `jiaojian-lab-ios/workspace/` | r0 初始工程：`JiaoJianLab.xcodeproj`、SwiftUI 原型 `JiaoJianApp`、`JiaoJianKit`、Python mock 服务端、seed 13282、Xcode 测试源引用 |
| `jiaojian-lab-ios/solution/` | 参考解完整源码 + `patch/0001-integrate-api.patch`（相对 r0 重写 6 个 Swift 文件） |
| `jiaojian-lab-ios/verifier/host/` | 跨平台评分器：12 个协议/行为场景、oracle、参考客户端 fixture、架构不同的 alt_b、8 个变异体 |
| `jiaojian-lab-ios/verifier/ios/` | XCTest + XCUITest 集成测试（需 macOS/Xcode） |
| `jiaojian-lab-ios/verification/` | 真实运行日志与证据索引 |

## 验收标准对照（AC 5 条）

| AC | 交付产物 | 证据 | 状态 |
| --- | --- | --- | --- |
| 1. 完整题：任务说明、初始 workspace、参考解、verifier 齐全 | `brief/task.md`、`workspace/`、`solution/`、`verifier/host`+`verifier/ios` | `verification/package.log`（PACKAGE_OK）、`jiaojian-lab-ios/verifier/README.md` | 已备齐并实跑 host 层 |
| 2. 环境能独立启动并稳定复现 | Python 3 标准库 mock 可独立启动；seed 字节稳定；host verifier 两次冷启动摘要一致 | `verification/seed.log`、`verification/cold-start.log`（`REPRODUCIBLE_HOST=YES`）；iOS 构建需 macOS，**本机未跑** | host 层已实测；Xcode 层未实跑 |
| 3. verifier 独立设计复核，覆盖功能与回归/正确性 | 独立评审代理未参与参考解编写；12 场景覆盖分页/搜索/刷新/扫码/幂等/重试/412/重启/未知枚举/服务端变化；oracle 重算 | `jiaojian-lab-ios/verifier/REVIEW.md`、`verification/host-ref.log`（12/12）、`verification/host-alt_b.log`（12/12） | 已实跑 host 层；iOS 测试未编译 |
| 4. 不完整实现与规避不通过，不同正确实现均通过 | 8 个变异体全部失败；ref 与结构不同的 alt_b（SQLite）均 12/12 通过 | `verification/mutants.log`（`MUTANTS_KILLED 8/8`）、`verification/host-alt_b.log` | 已实测 |
| 5. 来源与授权说明 | 逐文件作者/来源/许可证/SHA-256/改动；合成数据声明；原创授权 AI 训练/评测、改写、再分发 | `jiaojian-lab-ios/PROVENANCE.md`、`verification/provenance.log`（PROVENANCE_OK） | 已备齐并校验 |

## 复现方法

### 任意系统（Python 3.9+，无第三方依赖）

```bash
cd jiaojian-lab-ios
python3 tools/check_package.py       # 预期 PACKAGE_OK
python3 tools/check_provenance.py    # 预期 PROVENANCE_OK
bash verifier/run.sh                 # 预期 ref 12/12、alt_b 12/12、MUTANTS_KILLED 8/8
bash scripts/cold-start.sh           # 预期 REPRODUCIBLE_HOST=YES（非 macOS 会注明 Xcode 未跑）
```

mock 可独立启动（任意终端）：`python3 workspace/mock-api/server.py --port 8137 --data workspace/mock-api/data/seed.json`，打印 `JJ_MOCK_READY` 后即可接受 `/v1/*` 请求。

### macOS（Xcode 16.2 / iOS 18.2 Simulator）

```bash
bash scripts/verify.sh   # host 层 + 两次冷启动 xcodebuild test；预期 VERIFY_OK
# 或手动：
python3 workspace/mock-api/server.py --port 8137 --data workspace/mock-api/data/seed.json &
xcodebuild test -project workspace/JiaoJianLab.xcodeproj -scheme JiaoJianLab \
  -destination "platform=iOS Simulator,name=iPhone 16,OS=18.2" CODE_SIGNING_ALLOWED=NO
```

## 真实运行结果（Windows，2026-12-29）

- 环境：Windows，Python 3.11.9；**没有 Swift/Xcode**。
- 已实跑：seed 生成（sha256 见 verification/seed.log）、mock 启动与 12 个 host 场景（ref 12/12、alt_b 12/12）、8/8 变异体被杀死、`check_package.py`、`check_provenance.py`、两次冷启动 host 摘要一致（`REPRODUCIBLE_HOST=YES`）。具体数值以 `jiaojian-lab-ios/verification/` 日志为准。
- **未实跑**：`xcodebuild test`、`JiaoJianKitTests`、`JiaoJianUITests`、Swift 编译。`verification/cold-start.log` 在 Windows 上真实打印了 `XCODE_COLD_START=NOT_RUN_ON_THIS_HOST`；`verification/xcode-not-run.md` 说明了原因、预期命令与在 macOS 上的验证步骤。不把 host 层结果冒充 iOS 构建结果。

## 已知限制

- iOS 层（SwiftUI 工程、XCTest、XCUITest、scripts/verify.sh 的 xcodebuild 部分）只写出、未编译/未运行，因为原始交付环境是 Windows；在 macOS 上按上文执行一次即可确认。
- 提案中的 `scripts/verify.sh`「两次冷启动 xcodebuild 摘要一致 → 打印 REPRODUCIBLE 到 cold-start.log」在 Windows 上无法产生；本仓库的 `cold-start.log` 是 host 层两次独立 mock 进程的 `REPRODUCIBLE_HOST=YES`，并如实标注 Xcode 未跑。
- 平台 delivery_channel=platform_only 不禁止公开仓库；仓库 URL 同时写入交付正文与 `assets[]`（kind=github_repo）。本题不是 PR 型交付，无 github_pr_url。
- 参考解针对 iOS 18.2 Simulator；未做真机、性能 SLA、真实检验系统或生产部署（与投标范围一致）。

## 来源与合规

题面、初始工程、mock、参考解、verifier 与脚本为本交付原创，未使用第三方素材/代码；仅引用 Apple 系统框架（不重分发）与 Python 标准库。seed 13282 全合成；无真实医疗数据、患者、诊断、个人隐私、有效凭证。原创内容授权 AI 模型训练与评测、改写加工及再分发；逐文件记录见 `jiaojian-lab-ios/PROVENANCE.md`。
