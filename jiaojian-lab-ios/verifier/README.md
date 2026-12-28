# Verifier — 两层评分器

## 两层结构

| 层 | 位置 | 依赖 | 本交付实跑状态 |
| --- | --- | --- | --- |
| Host 协议层 | `verifier/host/` | Python 3 标准库、`workspace/mock-api/server.py` | **已实跑**（Windows，Python 3.11.9）：ref 12/12、alt_b 12/12、8/8 变异体被杀死 |
| iOS 集成层 | `verifier/ios/` | macOS 14.6+、Xcode 16.2、iOS 18.2 Simulator | 已交付 Swift 测试，**未编译/未实跑**（原始环境为 Windows） |

## Host 场景（`python verifier/host/run_verifier.py --client-module clients.ref_client`）

| 场景 | 检查点 | AC 对应 |
| --- | --- | --- |
| `s01_seed_contract` | seed=13282 两次重生成字节一致并等于包内文件；4 站点/3 接样员/64 取样/113 唯一管码；admin health | AC1/AC2/AC5 |
| `s02_pagination_cursor_snapshot` | 64 条全量、按 id 合并、使用 cursor 且无 offset；第一页后服务端插入 PK-0000，快照翻页仍 64，新开列表 65 | AC1/AC2 |
| `s03_etag_revalidation` | 第二次列表发送 If-None-Match 并收到 304；服务端 bump 版本后列表反映 version=2 | AC1/AC3 |
| `s04_search_generation_guard` | 旧查询 PK-003 延迟 800ms 返回，不得覆盖后发的新查询 PK-005（最终 10 条） | AC1/AC3/AC4 |
| `s05_token_single_flight` | 服务端使当前令牌失效后，8 个并发列表调用只成功刷新一次、无 refresh code 重用、全部 16 条/站点 | AC1/AC3 |
| `s06_scan_validation_and_manual_entry` | 缺管不得 POST；重复扫码去重；异常管必须有原因；期望管扫齐+手工录入最后一管；回执带异常原因与备注；只 1 次 POST | AC1/AC3 |
| `s07_idempotent_drop_response` | 201 丢回包后重试得 200 重放；两次尝试同一 Idempotency-Key；服务端只 1 张回执 | AC1/AC3 |
| `s08_retry_after_429_503` | 429（Retry-After: 1）→503→201；重试等待 ≥0.85s；同一幂等键；只 1 张回执 | AC1/AC3 |
| `s09_conflict_412_preserves_draft` | 另一终端 bump 版本后 PATCH 得 412；本地备注草稿保留；采用 current.version 后重试 200 成功 | AC1/AC3 |
| `s10_restart_resume_and_key_reuse` | 同 store 重建客户端：草稿恢复；丢回包+两次 503 后重启发同一键得 200 重放；总计 [201,503,503,200]；只 1 张回执 | AC1/AC3/AC4 |
| `s11_unknown_enum_forward_compat` | 注入 `hold_v2`：列表仍 64 行、该行只读、不能扫码/提交；其他取样项可正常提交 | AC1/AC3 |
| `s12_server_change_not_hardcoded` | 服务端改 PK-0008 并新增 PK-9001：列表 65 行且字段/新行都来自服务端，日志有成功 GET | AC1/AC3/AC4 |

每个场景都从 `/_admin/reset` 开始，独立 store；成功条件来自场景内断言；oracle（`oracle.py`）只读服务端 state 与请求日志，绝不引用客户端内部状态。

## 变异体（`python verifier/host/run_mutants.py`）

| 变异体 | 缺陷 | 必须失败（实际） |
| --- | --- | --- |
| `m_first_page_only` | 只取第一页 | s02 s03 s04 s05 s11 s12 |
| `m_stale_search` | 旧搜索回写 | s04 |
| `m_new_key_on_retry` | 重试换幂等键 | s07 s08 s10 |
| `m_412_overwrite` | 412 用服务端备注覆盖草稿 | s09 |
| `m_missing_tube_submit` | 缺管也提交 | s06 s10 |
| `m_unknown_enum_crash` | 未知枚举崩溃 | s11 |
| `m_restart_lose_draft` | 重启丢草稿/幂等键/回执 | s10 |
| `m_hardcoded_rows` | 硬编码种子行 | s02 s03 s05 s11 s12 |

全部 8 个均被杀死（`MUTANTS_KILLED 8/8`）。`alt_b_client` 用 SQLite 事件存储与参考解 fixture 架构不同，同样 12/12 通过，说明 verifier 不绑定私有结构。

## 客户端契约

`clients/CLIENT_CONTRACT.md` 列出 host verifier 调用的公开方法（list/open/scan/setReason/setNote/submit/patchNote/draft）。verifier 不 import 参考解类，只按契约调用；任何实现（包括 SwiftUI app 的等价协议核心）只要行为一致即可通过。

## iOS 测试

- `verifier/ios/JiaoJianKitTests.swift`（unit test target）：**mock 契约自测**，只用 Foundation/XCTest 发 HTTP（匿名 401、limit=7 游标翻完 64 条且无重、ETag 条件请求 304、丢回包后同键 200 重放与 409、If-Match 412/重试、refresh code 轮换）。它 **不 import App 内部类型、不依赖参考解私有签名**，因此任何正确的 Swift 实现都不会因测试编译失败。
- `verifier/ios/JiaoJianUITests.swift`（UI test target）：黑盒 UI 流程，控件只通过题面约定的 accessibilityIdentifier 与按钮文案定位：列表/搜索、令牌失效后刷新并出现 304、服务端变化可见、未知枚举只读、缺管禁用提交→逐管扫码→提交→回执页、丢回包后同键重试仍单回执、429 Retry-After、412 备注冲突保留草稿并重试、杀进程重开后草稿仍在且只一张回执。控制器文案与标识的约定写在 `brief/task.md` §6。
- admin 重置与故障注入通过 HTTP 完成；测试通过 `JIAOJIAN_BASE_URL` 连 mock。

限制：这两份 Swift 文件与 Xcode 工程在本交付中未编译、未运行；`scripts/verify.sh` 在 macOS 上会执行 `xcodebuild test`。不要把 host 层 12/12 当作 iOS 构建/测试结果。
