# 独立评审记录：verifier（jiaojian-lab-ios）

- 评审日期：2026-12-29（Asia/Shanghai）
- 评审对象：`verifier/` 全部内容（host 层 12 场景、oracle、ref/alt_b 客户端、8 个变异体、iOS 两份测试）
- 评审人：delivery-22295 的独立评分器评审子代理；未参与参考解、初始 workspace、verifier 的编写

## 1. 评审范围与独立性声明

本次评审只评价 verifier 本身，不修改题包内任何源码、题面或测试。评审人未参与本单参考解、初始 workspace 或 verifier 的编写；为避免误判，仅阅读了题包文件并在本机实际运行 host 层命令。为核对 iOS 测试是否绑定实现内部类型，额外查看了 `workspace/` 与 `solution/` 的 Swift 类型签名清单（只读，未改动）。

已逐份阅读：`brief/task.md`、`brief/openapi.yaml`、`brief/rubric.md`、`verifier/host/clients/CLIENT_CONTRACT.md`、`verifier/host/run_verifier.py`、`verifier/host/oracle.py`、`verifier/host/clients/ref_client.py`、`verifier/host/clients/alt_b_client.py`、`verifier/host/clients/mutants/*.py`（8 个）、`verifier/host/run_mutants.py`、`verifier/ios/JiaoJianKitTests.swift`、`verifier/ios/JiaoJianUITests.swift`；并参考了 `brief/feedback-r1..r3.md`、`scripts/verify.sh`、`scripts/cold-start.sh`、`tools/check_package.py` 与 `workspace/` 初始骨架。

## 2. 评审方法

1. 静态审阅：确认 verifier 只通过 `CLIENT_CONTRACT.md` 约定的 12 个方法与 mock 的 `/_admin/*` 状态/日志观察行为；检查 oracle 是否从服务端状态和请求日志独立重算；核对 12 个场景与 r1/r2/r3 功能、回归、正确性清单的对应关系。
2. 实跑 host 层（Windows 11 + Python 3.11.9）：依次运行 reference、alt_b、mutants，记录退出码、通过数与报告事实；再逐个单跑 8 个变异体，采集具体的失败断言信息，确认是目标缺陷而非环境抖动。
3. 未实跑 iOS 层：本机无 macOS/Xcode/Swift，`verifier/ios` 的 XCTest/XCUITest 与 `scripts/verify.sh` 中 xcodebuild 部分未运行。

## 3. 实测结果

工作目录：`E:\AI接单\Clawhunt-2\delivery\work\22295\jiaojian-lab-ios`。三条主命令均在包根目录运行，PowerShell 记录的进程退出码如下。

### 3.1 reference 客户端

```
python verifier/host/run_verifier.py --client-module clients.ref_client --report tools_tmp_ref.json
```

- 退出码：0
- 输出摘要：`VERIFIER_OK 12/12 client=clients.ref_client`；s01–s12 全部 PASS（最快 s11 0.182s，最慢 s08 1.554s 量级）。
- 关键事实（报告 `tools_tmp_ref.json`）：s02 第一次列表 64 行、插入后新列表 65 行、共 12 次 cursor 请求且无 offset；s04 最终可见集为 PK-0050..PK-0059（10 行）；s05 8 个并发调用、refresh 请求 1 次、成功 1 次、refresh code 被拒 0 次；s06 有效提交仅 1 次 POST 且回执带异常管原因；s08 尝试序列 [429,503,201] 且 Retry-After 判定通过；s10 重启前后尝试序列 [201,503,503,200]、仅 1 张回执、跨重启复用同一 Idempotency-Key；s12 服务端改动后读回 65 行。

### 3.2 alt_b 客户端

```
python verifier/host/run_verifier.py --client-module clients.alt_b_client --report tools_tmp_alt_b.json
```

- 退出码：0
- 输出摘要：`VERIFIER_OK 12/12 client=clients.alt_b_client`；s01–s12 全部 PASS。
- 说明：alt_b 与 ref 的持久化/并发结构不同（SQLite 事件存储、逐行草稿表、查询键页缓存），同一 12 场景全部通过，表明 host 层不依赖 ref 的 JSON 存储或对象结构。

### 3.3 变异体套件

```
python verifier/host/run_mutants.py --report tools_tmp_mut.json
```

- 退出码：0
- 输出摘要：`MUTANTS_KILLED 8/8`。
- 逐个单跑结果：8 个变异体均 `VERIFIER_FAIL`、退出码 1；失败场景与代表性断言见下表（单跑命令：`python verifier/host/run_verifier.py --client-module clients.mutants.<name>`）。

| 变异体 | 失败场景 | 代表性失败断言（真实缺陷） |
| --- | --- | --- |
| m_first_page_only | s02、s03、s04、s05、s11、s12 | s02：`first snapshot must yield 64 rows, got 10` |
| m_stale_search | s04 | `stale search overwrote the newer query`（可见集为 PK-0030..PK-0039） |
| m_new_key_on_retry | s07、s08、s10 | s07：重试换键后返回 conflict/pickup_not_open；s08：`429/503 retries changed the Idempotency-Key`；s10：`fault phase changed Idempotency-Key between retries` |
| m_412_overwrite | s09 | `client lost the local draft note on 412: ''` |
| m_missing_tube_submit | s06、s10 | s06：`blocked submit must not call POST /v1/handovers`；s10 尝试次数被多发 |
| m_unknown_enum_crash | s11 | `ValueError: unknown status: 'hold_v2'` |
| m_restart_lose_draft | s10 | `draft did not survive restart: []` |
| m_hardcoded_rows | s02、s03、s05、s11、s12 | 未发 ETag、refresh 0 次、服务端变化后仍返回 64 行等 |

结论：8 个变异体均因各自目标缺陷被杀死；缺管提交、旧搜索回写、换幂等键、412 覆盖草稿、未知枚举崩溃、重启丢草稿、硬编码数据都真实触发红灯。

## 4. 逐项对照 AC3/AC4

### 4.1 AC3（verifier 独立设计复核，覆盖功能与回归，含正确性检查）

- 独立性与 interface 边界：host 层通过。`run_verifier.py` 仅按 `CLIENT_CONTRACT.md` 调用 `list_pickups`、`visible_rows`、`open_pickup`、`scan`、`set_exception_reason`、`set_note`、`add_manual_tube`、`submit`、`patch_note`、`draft_for`、`current_pickup`、`receipt_for`，不 import 参考实现的内部对象；断言依据 mock 的 `/_admin/state`、`/_admin/log` 与服务端实际回执。`oracle.py` 从服务端状态和请求日志重算可见 ID、尝试序列、回执 ID 与 refresh 结果。
- 功能覆盖：host 12 场景覆盖 seed 契约（s01）、游标分页与第一页后插入（s02）、ETag/304（s03）、搜索代数防旧响应回写（s04）、并发 401 单飞刷新（s05）、扫码/异常管/手工补录（s06）、丢回包幂等（s07）、429/503 重试与 Retry-After（s08）、412 保留草稿并推进版本（s09）、重启续提与同键重放（s10）、未知枚举只读不拖垮（s11）、服务端数据变化不硬编码（s12）。
- 回归覆盖：s06 覆盖手工补录；s09 覆盖备注编辑；列表/详情在其余场景中持续使用；r0 的 UI 回归仅由 `JiaoJianUITests` 承担，本机未运行。
- 正确性检查：覆盖了 rubric 清单中的关键数字——64/65 行、搜索 10 行、8 并发仅 1 次刷新、block 时 0 次 POST、同键 2 次尝试且服务端 1 张回执、[429,503,201]、[412,200]、[201,503,503,200]、未知枚举行保留且只读。
- 交互/性能：host 层唯一的时序检查是 Retry-After；没有性能基准。交互测试在 iOS XCUITest 中，本机未运行。
- 缺口（详见问题清单）：未测第一页后删除、503 退避独立时序、离线重开 UI、重启后异常原因/备注传播、refresh code 落盘顺序的显式断言、412 差异内容展示。

### 4.2 AC4（不完整实现与规避测试不通过；不同正确实现均通过）

- host 层成立：8/8 变异体被杀死（失败断言与缺陷一一对应）；reference 与 alt_b 各 12/12；硬编码 mock 的变异体被 s02/s03/s05/s11/s12 抓住。
- 重要限定：上述“不同正确实现均通过”只在 host 层（Python 客户端契约）得到实证。`verifier/ios/JiaoJianKitTests.swift` 直接依赖一套 Swift 类型/构造器/方法签名，见问题 1；不同的 Swift 架构实现不只可能行为失败，还可能在编译期失败。因此不能仅凭本记录宣称 iOS 评分路径满足 task.md §6 的“不绑定私有类名或内部结构”。

## 5. 问题清单（按严重度）

### 中-1：iOS XCTest 与 Swift 内部 API 形状耦合，超出题面约定

`verifier/ios/JiaoJianKitTests.swift` 直接构造 `APIClient(baseURL:)`、`RefreshCodeStore(fileURL:)`、`SessionActor(api:refreshCodeStore:bootstrapRefreshCode:)`、`AuthorizedClient(api:session:)`、`PageCacheStore(fileURL:)`、`PickupRepository(api:authorized:pageCache:)`、`DraftStore(fileURL:)`、`HandoverCoordinator(api:authorized:drafts:)`，并断言 `DraftStore.blockReason(...)`、`PickupDraft.scanned`、`ScanOutcome.added` 等具体类型/方法。初始 workspace 虽然已有部分类名（`SessionActor`、`DraftStore` 等 r0 骨架），但上述多数构造器与类型（`AuthorizedClient`、`RefreshCodeStore`、`PageCacheStore` 及新 init 签名）并未在 `brief/task.md`、`openapi.yaml`、`rubric.md` 或反馈中约定；feedback 仅点名 `DraftStore`。不同但行为正确的 Swift 实现会无法通过 XCTest 编译，与 task.md §6 的承诺冲突。

建议（不自行修改）：若保留 XCTest 计分，需在题面/接口边界文档中明确这些类型与签名，或把测试改为只依赖题面约定的最小协议适配层；否则应将 host 层作为 AC4 的评分路径，把 XCTest 降为可选自测并明确其耦合性。

### 低-1：iOS Kit 测试的分页游标计数阈值过严

`JiaoJianKitTests.testListPaginatesWithCursorAndMergesByID` 要求单次列表 `cursorRequests.count >= 5`。openapi 允许 `limit` 最大 20（默认 10），一个完全合规的实现用 `limit=20` 时 64 条只需 4 页、3 次 cursor 请求，会被误判失败。host 的 s02 统计两次列表合计 6 次，暂不受影响。建议改为“存在 cursor 请求 + 无 offset + 64 行无重复”或阈值 ≥3。

### 低-2：host 正确性清单有若干未覆盖项

- s02 只测第一页后插入，未测第一页后删除（task r1 明确要求两者都不重漏）。
- s08 只断言第 1 次到第 3 次尝试的总间隔 `>= 0.85s`；只要 429 等待即满足，无法单独验证 503 的退避（feedback-r2 要求 503 无头时至少 0.25s）。
- 未测离线重开：列表报错不崩、草稿入口可用、提交按钮禁用（task r3）。
- s10 跨重启只校验 `scanned`、幂等键、回执与可重新认证；未显式校验异常原因、备注、`base_version`/`idem_expected_version` 跨重启保留。
- “先持久化新 refresh code 再使用新令牌”的落盘顺序未被直接断言，只能通过重启后仍能认证间接推断。
- “412 展示服务端当前版本与本地草稿差异”只由 XCUITest 的弹窗存在性间接覆盖；host 只验证草稿保留与版本推进，且该 UI 测试本机未运行。

建议：在 host 增加第一页后删除、503 单段间隔、离线/重启字段断言；iOS 增加离线 UI 用例；412 增加差异内容的 UI 断言。

### 低-3：Retry-After 阈值偏宽

s08 用 `posts[2].ts - posts[0].ts >= 0.85` 判定，小于 Retry-After=1s；同时混入 429 与 503 两段等待。作为时钟容差可接受，但建议单独断言 `posts[1].ts - posts[0].ts >= Retry-After`（并保留小容差）。

### 信息-1：alt_b 的“架构不同”范围有限

alt_b 主要更换了持久化（SQLite 事件存储、逐行表、查询键缓存）与并发结构，HTTP 协议流程与 ref 高度相似，且同为 verifier 作者提供；它足以证明 host verifier 不读取客户端内部存储，但不等于独立第三方实现。可后续增加独立实现的对照客户端，非本单必改。

### 信息-2：题面与初始 workspace 描述不一致（非 verifier 缺陷）

`brief/task.md` 称初始 `JiaoJianKit` “只有模型和 ProtoStore”，实际 workspace 已包含 `SessionActor`、`DraftStore`、`PickupRepository`、`HandoverCoordinator` 等 r0 骨架。该不一致不影响 host 层结论，但建议统一文档，避免评审与学习者对初始状态理解偏差。

## 6. 结论

- host 评分层：**通过**。reference 与 alt_b 均为 12/12；8/8 变异体均因目标缺陷被杀死；oracle 独立于客户端内部状态；12 场景覆盖了功能、回归和 rubric 主要正确性数字。
- verifier 整体：**host 层通过，但附带上述问题清单**。其中“中-1”使 iOS XCTest 路径无法支撑 task.md §6 的“不同正确实现都通过”承诺；其余为低风险覆盖缺口与阈值问题。评审人未修改任何题包文件，建议由题包负责人决定是否在后续轮次修订。
- 未实跑项不参与上述通过结论：iOS XCTest/XCUITest、xcodebuild、macOS 上的完整 `scripts/verify.sh` 与冷启动。

## 7. 未运行项与限制

- 本机为 Windows（Python 3.11.9），没有 Xcode/Swift/macOS 模拟器；`verifier/ios/JiaoJianKitTests.swift`、`JiaoJianUITests.swift` 未编译、未运行。
- `scripts/verify.sh` 的 xcodebuild 部分、`scripts/cold-start.sh` 的 macOS 冷启动与 XCTest 复现部分未运行；仅运行了 host 层三条主命令和 8 个变异体的单跑。
- 因此本记录中的 12/12 只是 **host 层 Python 客户端契约**的结果，不能冒充 iOS 构建、Swift 编译或 XCUITest/XCUITest 通过结果。
- 报告文件 `tools_tmp_ref.json`、`tools_tmp_alt_b.json`、`tools_tmp_mut.json` 按命令要求在包根目录生成；Python 运行可能刷新既有 `__pycache__`；评审只新增本文件，未改题包源码、题面或测试。

## 8. 复核补记（修复后）

- 复核时间：2026-12-29（Asia/Shanghai）。
- 复核对象：重写后的 `verifier/ios/JiaoJianKitTests.swift`（197 行）、扩充后的 `verifier/ios/JiaoJianUITests.swift`（271 行）、`brief/task.md` §6（第 100–106 行）、`verifier/host/run_verifier.py` 的 s02/s08/s10。
- 声明：本机仍为 Windows + Python 3.11.9，无 Xcode/Swift/macOS 模拟器；以下关于 iOS 测试的结论仅来自源码审阅与对 mock 的 HTTP 复现，未编译、未运行 XCTest/XCUITest。

### 8.1 上轮问题处理情况

| 上轮问题 | 处理情况 | 复核结论 |
| --- | --- | --- |
| 中-1：iOS XCTest 绑定 Swift 内部类型/构造器 | `JiaoJianKitTests.swift` 已重写：只 `import XCTest` / `Foundation`，无 `@testable import`，不引用任何 App/Kit 类型或参考解签名；改为通过 Foundation 直连 mock 验证公开 HTTP 契约（匿名 401、`limit=7` 游标翻完 64 条、ETag→304、丢回包后同键 200 replay/409、refresh code 轮换）。`task.md` §6 新增说明：该文件是可选 mock 契约自测，不是对学习者实现的约束；评分以 host 公开客户端契约 + 公开 UI 行为为准。 | 关闭（源码层面确认无内部类型引用；iOS 未编译实跑） |
| 低-1：iOS 单次列表 `cursorRequests>=5` 过严 | 旧断言已随测试重写移除；新测试按 `limit=7` 翻页并断言 `pages>=4`、64 条无重复，host s02 仍按客户端契约验证翻页。 | 关闭 |
| 低-2：第一页后删除未测 | s02 的 `mutate_after` 现同时 `add_pickup`（PK-0000）与 `remove_pickup`（PK-0030）；断言首次快照 63 行（原 64 去掉 PK-0030）、第二次 64 行（64−1+1），并保留无 offset/游标请求检查。 | 已补；本轮 ref/alt_b 均通过 |
| 低-2：重启未校验异常原因/备注 | s10 现有额外管 `TG-X-910`，重启前写入异常原因与早期备注；重启后断言 `scanned` 含 `[tubes[0], extra]`、`note` 为早期备注、`reasons[extra]` 为所填原因，再完成提交与重放。 | 已补；本轮 ref/alt_b 均通过 |
| 低-3：Retry-After 阈值偏宽 | s08 阈值由 0.85s 提高到 0.95s。 | 部分改善；仍为 posts[2]−posts[0] 总间隔（见 8.4） |

### 8.2 本轮实测（Windows，Python 3.11.9，包根目录）

```
python verifier/host/run_verifier.py --client-module clients.ref_client --report tools_tmp_ref.json
python verifier/host/run_verifier.py --client-module clients.alt_b_client --report tools_tmp_alt_b.json
python verifier/host/run_mutants.py --report tools_tmp_mut.json
```

- reference：退出码 0，`VERIFIER_OK 12/12`。s02 事实：首轮 63 行、次轮 64 行、共 12 次 cursor 请求、插入 PK-0000、分页中删除 PK-0030；s08：`[429,503,201]`、`retry_after_honored=True`；s10：`[201,503,503,200]`、1 张回执、跨重启同键、`draft_restored=True`。
- alt_b：退出码 0，`VERIFIER_OK 12/12`。
- mutants：退出码 0，`MUTANTS_KILLED 8/8`；失败场景集合与上轮一致（m_first_page_only=s02,s03,s04,s05,s11,s12；m_stale_search=s04；m_new_key_on_retry=s07,s08,s10；m_412_overwrite=s09；m_missing_tube_submit=s06,s10；m_unknown_enum_crash=s11；m_restart_lose_draft=s10；m_hardcoded_rows=s02,s03,s05,s11,s12）。
- 附加只读检查：`python tools/check_package.py` 退出码 0，`PACKAGE_OK checks=64 python_files=25`；包内平台密钥前缀与认证头字面量扫描 0 命中（报告责任人已把本行中容易被扫描器误命中的两个字面串改为描述性文字，内容与结论未变，见交付 REVIEW）。

### 8.3 本轮新发现

**低（不阻塞 host 评分，但 XCTest 自身必失败）——`testMockPatch412AndUnknownStatus` 版本号算错。**

该测试取初始 `version=V`：第一次 PATCH 成功（200）后服务端版本为 `V+1`；`bump_version` 后为 `V+2`；用 `If-Match: "V+1"` 触发 412 时，`current.version` 应为 `V+2`。但测试第 176 行断言 `current.version == version+3`，第 178–180 行又以 `version+3` 重试并断言 200。我用与测试完全相同的 HTTP 序列对 `workspace/mock-api/server.py` 复现：初始 version 1 → 首次 PATCH 200/version 2 → bump 后 stale PATCH 412/current.version 3 → 以 `version+3`（4）重试得到 **412 precondition_failed**（正确应为 `version+2`=3）。因此该 XCTest 用例在 macOS 上必然失败；本机无 Swift 编译器，未取得 XCTest 实跑输出，但结论由 `server.py` L283–309、L426–433 与本轮 HTTP 实测共同确认。建议把断言和重试的 `If-Match` 改为 `version+2`（或直接取自 412 响应的 `current.version`），并在 macOS 实跑确认。由于 `task.md` §6 已把 XCTest 定位为可选的 mock 契约自测、评分以 host+公开 UI 为准，严重度列为低，但属于“写死必挂”的自测，应修正。

**低——公开 UI 测试仍依赖 §6 未列出的初始文案。** `JiaoJianUITests.swift` 除 §6 已列出的 accessibilityIdentifier、按钮文案「刷新」「完成」「知道了」和只读提示外，还断言导航标题「交签 · 待交接」「交接回执」、弹窗标题「备注冲突」、静态文本「已扫」（用于重启草稿恢复）。这些文案在初始 workspace 中已存在，但 `task.md` §6 未声明为契约；若学习者按 §6 只保留所列项而改动这些标题/文本，黑盒 UI 测试会找不到元素。建议补入 §6，或改用 accessibilityIdentifier 定位。

### 8.4 剩余已知缺口与结论

- 仍未补（如实保留）：503 退避的独立计时、离线重开 UI、refresh code “先落盘再使用”的顺序断言、412 差异内容展示断言。s08 的 0.95s 仍是第 1 次到第 3 次尝试的总间隔，429 的 1s 等待即可满足，不能单独证明 503 退避或 429 后的单段等待。
- 上轮“中-1”与“低-1”已关闭；“低-2”的 s02/s10 两项、“低-3”阈值方向已处理；host 三条命令仍全部通过。新增两个低风险项（XCTest 版本号算术错误、UI 文案契约未列全）。
- 结论维持：**host 评分层通过**；**iOS 层未编译、未实跑**，`JiaoJianKitTests`/`JiaoJianUITests` 的源码审阅不能作为 iOS 构建或测试通过证据。建议修正 8.3 的版本号错误并在 macOS 实跑 iOS 测试后，再对 iOS 层作通过声明。

## 9. 复核补记（终验）

- 复核时间：2026-12-29（Asia/Shanghai）；本轮只读核对，未改其他文件。
- **XCTest 412 版本号（8.3 第 1 项）已核对关闭**：`testMockPatch412AndUnknownStatus` 第 176 行改为断言 `current.version == version + 2`，第 177–180 行重试 `If-Match` 改为 `version + 2`。算术核对：初始 V → 首 PATCH 后 V+1 → bump 后 V+2 → 陈旧 If-Match V+1 得 412、`current.version=V+2` → 以 V+2 重试得 200。另用轻量 Python 探针对 mock 按同一序列实测：`V=1 first=200 stale=412 current.version=3 retry(V+2)=200`，输出 `VERSION_PROBE_OK`。本机无 Swift 编译器，未编译/未实跑 XCTest；上述结论来自源码核对与 mock HTTP 实测。
- **UI 文案契约（8.3 第 2 项）已核对关闭**：`task.md` §6 第 104 行现已并列 8 个 accessibilityIdentifier、按钮文案「刷新」「完成」「知道了」、只读提示「该状态为只读，不能扫码或提交。」、导航标题「交签 · 待交接」「交接回执」、冲突弹窗标题「备注冲突」、已扫标记「已扫」。逐条核对 `JiaoJianUITests.swift` 中全部 `app.buttons/staticTexts/navigationBars/alerts/textFields/textViews/searchFields` 查询：所有固定标识与文案均已在 §6 列出；`searchFields.firstMatch` 为系统搜索框，不依赖额外文案。
- **状态维持**：中-1、低-1 保持关闭；低-2 剩余缺口——503 独立退避计时、离线重开 UI、refresh code 落盘顺序、412 差异内容展示——仍未补，s08 的 0.95s 仍是总间隔，均如实保留为已知缺口。iOS 层仍未编译、未实跑（Windows，无 Xcode/Swift）。
- **结论**：上述两问题已核对关闭；结论维持 **host 评分层通过**（上轮 ref 12/12、alt_b 12/12、mutants 8/8，本轮未全量重跑，仅加一条轻量版本探针）、**iOS 未实跑**。iOS 层通过声明仍需 macOS 上实跑 XCTest/XCUITest 后才能作出。


