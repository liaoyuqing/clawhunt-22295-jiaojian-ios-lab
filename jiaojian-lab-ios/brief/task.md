# 《交签》——临检样本交接 SwiftUI iOS 接口联调（jiaojian-lab-ios）

> 模拟教学题。机构、人员、取样项、管码与备注全部由 `tools/gen_seed.py --seed 13282` 合成，均属虚构。本工程不连接任何真实检验机构、患者、诊断或生产系统。

## 1. 场景

「岚汀临检协作网」的社区采样点接样员，每天用一台 iPhone（SwiftUI iOS App）完成三件事：从接口领取「待交接」的取样项，在交接台逐管扫码核对，最后生成一张交接回执。实际网络并不理想：访问令牌只有几十秒；列表接口用游标分页并支持 ETag；上一班同事可能同时在另一台终端改备注；提交回执时可能超时、丢回包、被限流。

初始 workspace 是一个能演示、但**完全没接真接口**的 r0 原型：

- `JiaoJianApp` 的列表直接从内置 `seeds.json` 读死数据，详情另取一份示例；
- 扫码结果只写进内存数组，退出即丢；搜索和筛选只做本地字符串过滤，旧搜索结果会回写到新筛选上；
- 没有翻页，列表永远只显示前若干条；
- 提交只是本地拼一个回执，不经过接口；重试、幂等、冲突、离线恢复都不存在。

你的任务是把 r0 接成真实接口工作台，并按 `feedback-r1.md`、`feedback-r2.md`、`feedback-r3.md` 三轮反馈持续修改；每轮都必须保留上一轮已有功能。

## 2. 交付目标（学习者的完成标准）

### r1 真实列表、游标分页、搜索与令牌刷新

- 访问令牌用 `POST /v1/session/refresh` 获取，只保存在内存；refresh code 每成功刷新一次就轮换，并且**必须先持久化新 refresh code 再使用新令牌**。
- 多个请求同时遇到 401 时，只允许发起一次刷新（single-flight），其余请求等刷新结果后用新令牌重放；旧令牌被服务端作废后也能恢复。
- `GET /v1/pickups` 必须按 `next_cursor` 翻到最后一页，按 `pickup.id` 合并；不得用页号/偏移量推算下一页。第一页之后服务端新增或删除记录，也不能重漏。
- 缓存每页的 `ETag`，再次请求同一 URL 时带 `If-None-Match`；收到 304 用本地缓存页还原，收到 200 用响应替换缓存。
- 搜索（`q`）与站点筛选（`site`）走接口参数；搜索/筛选切换时用请求代数（generation）丢弃旧请求的迟到响应，旧结果不得覆盖新查询结果。
- 列表、详情、手动刷新使用同一份服务端真相；详情 `GET /v1/pickups/{id}` 取当前版本。

### r2 逐管核验、弱网重试与幂等回执

- 打开取样项时从详情建立该取样项的草稿：已扫管码集合、异常管原因、备注、幂等键、基准版本，全部按取样项持久化。
- 扫码：期望管码去重后加入集合（重复扫同一管只提示，不重复计数）；不在期望集合里的管码标记为异常，**必须选择一个非空原因**才能提交。
- 提交前本地校验：期望管码缺一管则禁用提交；存在未说明原因的异常管也禁用提交。所有校验通过才允许发请求。
- 提交用 `POST /v1/handovers` 并带 `Idempotency-Key`。**在第一次发送前生成并持久化幂等键**；连接超时、丢回包、429、503 的所有重试都复用同一个键，连杀进程重启后也复用同一个键。
- 遇到 429 必须等待 `Retry-After` 秒再重试；503 也不得立刻暴力重试，按退避重试。
- 成功后持久化回执。重发只允许得到同一张回执（服务端 200 重放），不得生成第二张。
- 未知 `status` 枚举值：列表照常显示全部行，该行标记为只读；打不开扫码、提交，但不得让整页或其他取样项失败。

### r3 冲突恢复与离线续提

- 备注更新用 `PATCH /v1/pickups/{id}` 与 `If-Match: "<version>"`。收到 412 时必须：展示服务端当前版本与本地草稿的差异、**保留本地备注草稿**、把已知版本更新为响应里的 `current.version`，再次提交能够成功（不得用服务端内容覆盖或清空本地草稿）。
- 杀进程重开或离线重开后：未提交的扫码集合、异常原因、备注、幂等键、已生成回执、轮换后的 refresh code 都还在；在线时继续提交，离线时至少能展示草稿并禁用提交。
- 提交后回包丢失（本地不知道是否成功）时，重启后用同一幂等键重发，服务端返回原回执（200），App 记下回执即可，不得新建回执。
- 已有功能回归：r0 的列表、详情、备注编辑、手工输入管码（手工补录）都必须继续可用。

## 3. 接口契约

完整定义在 `brief/openapi.yaml`。要点：

| 接口 | 用途 | 关键头/参数 |
| --- | --- | --- |
| `POST /v1/session/refresh` | 用 refresh code 换访问令牌并轮换 refresh code | `{refresh_code}`，返回 `token`/`refresh_code`/`expires_in_ms` |
| `GET /v1/pickups` | 游标分页列表 | `site`、`q`、`cursor`、`limit`、`If-None-Match`；响应 `items`/`next_cursor`/`snapshot_total`/`ETag` |
| `GET /v1/pickups/{id}` | 取样项详情 | `ETag` |
| `PATCH /v1/pickups/{id}` | 改备注 | `If-Match`；412 响应带 `current` |
| `POST /v1/handovers` | 生成交接回执 | `Idempotency-Key`；201 首次 / 200 重放 / 409 / 412 / 422 |

错误语义：未带令牌或令牌过期是 401；游标无效是 410；`Idempotency-Key` 相同但请求体不同是 409 `idempotency_conflict`；管码集合不一致是 422 `tube_set_mismatch`（`missing`、`unexpected`、`unexplained`）；`pickup_not_open` 是 409 并带 `current`。

所有访问令牌端点需要在请求头 `Authorization` 中放 `Bearer`、一个空格与访问令牌。

## 4. workspace 与运行

```text
jiaojian-lab-ios/
  brief/task.md, feedback-r1..r3.md, openapi.yaml, rubric.md
  workspace/
    JiaoJianLab.xcodeproj/            # app + unit test + UI test 三个 target
    JiaoJianApp/                      # SwiftUI 视图、AppModel、Info.plist、r0 的种子副本
    JiaoJianKit/Sources/JiaoJianKit/  # 模型、API 客户端、会话、列表仓库、草稿库、交接协调器
    mock-api/server.py, data/seed.json
    tools/gen_seed.py
  solution/                           # 参考解完整源码 + patch/0001-integrate-api.patch
  verifier/
    host/                             # 跨平台 host verifier（Python）
    ios/                              # XCTest/XCUITest 集成测试（需 macOS/Xcode）
  tools/                              # gen_seed.py、检查脚本、patch 生成脚本
  scripts/verify.sh, scripts/cold-start.sh
```

工程把 `JiaoJianKit` 与 `JiaoJianApp` 两个目录的源码编进同一个 app 模块 `JiaoJianLab`；`JiaoJianKit` 是源码/职责边界（模型、会话、缓存、草稿、协调器），不要求单独的动态 framework。测试 target 直接编译 `verifier/ios/` 下的两个 Swift 文件，所以请保留该目录与其文件名。

本机 mock（只用 Python 3 标准库，无需联网）：

```bash
python3 tools/gen_seed.py --seed 13282
python3 workspace/mock-api/server.py --port 8137 --data workspace/mock-api/data/seed.json
# 启动后打印 JJ_MOCK_READY ...；默认令牌 60 秒，refresh code 为 REF-13282-BOOT
```

App 运行环境的 base URL 与 bootstrap refresh code 通过启动参数/环境变量注入（建议 `JIAOJIAN_BASE_URL`、`JIAOJIAN_BOOTSTRAP`），不要写死在业务代码里。模拟器访问宿主 Mock 的地址由运行环境提供。

## 5. 约束

- SwiftUI + iOS 18.2 Simulator，Xcode 16.2，macOS 14.6+；只允许 Apple 系统框架与 Python 标准库，不引入第三方依赖，不需要开发者账号、真机或外网。
- 不修改 `brief/openapi.yaml`、`workspace/mock-api/` 的接口语义，不通过硬编码接口响应或种子数据绕过测试；测试会在服务端改数据。
- 不允许改弱 verifier；`verifier/` 由评分方独立持有，运行前会恢复到题包版本。
- 数据全部合成；不得接入真实医疗数据或凭证。

## 6. 验收口径

`brief/rubric.md` 给出评分维度与逐项对应；`verifier/README.md` 说明两套评分路径。评分只依赖公开 UI、HTTP 与落盘回执，不绑定私有类名或内部结构：任何满足上述行为的不同实现都应通过。

评分器怎么定位界面：`verifier/ios/JiaoJianUITests.swift` 通过视图当前提供的 accessibilityIdentifier 操作控件：`pickupRow-<pickup.id>`、`scanButton`、`scanField`、`scanConfirmButton`、`submitButton`、`saveNoteButton`、`receiptButton`、`noteEditor`，以及三个按钮文案「刷新」「完成」「知道了」、只读提示文案「该状态为只读，不能扫码或提交。」、导航标题「交签 · 待交接」「交接回执」、冲突弹窗标题「备注冲突」和已扫标记文案「已扫」。你可以改布局、配色与组织方式，但请保留这些标识、按钮文案与对应控件的可达性；否则公开 UI 测试会找不到控件。

`verifier/ios/JiaoJianKitTests.swift` 是 **mock 契约自测**（只通过 Foundation 发 HTTP，不 import 任何 App 内部类型），用来核对接口语义与回归，不作为对学习者实现的约束。对学习者实现的评分以 host 层的公开客户端契约与 UI 层的公开行为为准。
