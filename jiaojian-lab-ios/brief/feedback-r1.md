# 反馈 r1：真实列表、游标分页、搜索与令牌刷新

时间：D2 第二次联调后。对象：`JiaoJianApp` 的列表页与 `JiaoJianKit`。

## 评审看到的现象

1. 列表仍然显示 r0 的内置 `seeds.json`，停掉 mock 也能看到同样的 64 条；接口日志里没有一次 `GET /v1/pickups`。
2. 切换「青杉」站点再切回全部时，前一次请求的结果偶尔回写，列表变成上一个筛选的结果。
3. 搜索框连续输入时，先发出的请求晚回来会把新搜索结果盖掉。
4. 列表只取第一页，后面的管码在详情里找不到；翻页后重复项与漏项都出现过。
5. 令牌过期时并发刷新两次，第二次刷新返回 401，随后整页报「刷新失败」。

## 本轮要求（r1 完成标准）

- 列表、详情全部来自 mock 接口；Offline 时展示错误态而不是内置数据。
- `POST /v1/session/refresh` 单飞：并发 401 只产生一次成功刷新；新 refresh code 先落盘再使用新令牌。
- `GET /v1/pickups` 必须按 `next_cursor` 翻完，按 `pickup.id` 合并；发送请求不得使用 offset/页号；第一页之后服务端插入或删除记录不能导致重漏。
- 缓存 ETag，重复打开同一查询/页时用 `If-None-Match` 取得 304 并复用缓存页。
- 搜索与站点筛选走接口参数；用请求代数丢弃过期响应，任何迟到响应都不能覆盖更新的筛选结果。
- 详情用 `GET /v1/pickups/{id}` 取最新版本；`version` 以服务端返回为准。
- 回归：r0 的备注展示、手工输入管码入口、列表点击进入详情都必须还在。

## 自测建议

先跑 `python3 verifier/host/run_verifier.py --client-module clients.ref_client` 确认测试环境正常，再针对 r1 相关场景（s02–s05）检查自己的实现。iOS 端在 Xcode 里跑 `JiaoJianKitTests`/`JiaoJianUITests`（需 macOS）。
