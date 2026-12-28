# iOS 层未运行说明（xcode-not-run）

## 结论

本交付的原始环境是 Windows（Python 3.11.9），没有 Swift 编译器、Xcode 或 iOS Simulator。因此以下内容**只写出、未编译、未运行**：

- `workspace/JiaoJianLab.xcodeproj` 与 `workspace/JiaoJianApp` / `workspace/JiaoJianKit` 的 Swift 源码；
- `solution/` 的 Swift 参考解（除 patch 文本应用已在 Windows 上实测）；
- `verifier/ios/JiaoJianKitTests.swift` 与 `JiaoJianUITests.swift`；
- `scripts/verify.sh`、`scripts/cold-start.sh` 中的 xcodebuild 分支。

在 Windows 上实际完成的是：Host 层 Python mock 与 12 个场景（ref 12/12、alt_b 12/12）、8/8 变异体、seed 复现、patch 应用、打包检查与来源校验。`verification/cold-start.log` 打印 `XCODE_COLD_START=NOT_RUN_ON_THIS_HOST`，不要把 host 层结果当成 iOS 构建结果。

## 在 macOS 上怎么跑

环境：macOS 14.6+、Xcode 16.2（含 iOS 18.2 Simulator）、Python 3.9+。

```bash
cd jiaojian-lab-ios
bash scripts/verify.sh
```

该脚本会：重生成 seed 并比对、跑打包/来源检查与 host 场景、在 macOS 上启动 mock（端口 8137），然后两次清空 DerivedData 并执行：

```bash
xcodebuild test -project workspace/JiaoJianLab.xcodeproj -scheme JiaoJianLab \
  -destination "platform=iOS Simulator,name=iPhone 16,OS=18.2" \
  -derivedDataPath verification/tmp-cold/DerivedData-run \
  CODE_SIGNING_ALLOWED=NO
```

预期：`xcodebuild_run_*_exit=0`、测试日志有 `TEST SUCCEEDED`，两次 `Executed N tests` 摘要一致并打印 `REPRODUCIBLE=YES`，最后 `VERIFY_OK`。若模拟器名称不存在，可用 `JIAOJIAN_DEST` 覆盖 destination。

## 预期测试内容（未运行，仅设计）

- `JiaoJianKitTests`（mock 契约自测，只走 HTTP，不引用 App 内部类型）：匿名 401；limit=7 游标翻完 64 条无重复；ETag 条件请求 304；丢回包后同键 200 重放、同键异体 409、换键 409；If-Match 412 及用 current.version 重试成功；refresh code 轮转与旧码重用 401。
- `JiaoJianUITests`（黑盒 UI，按题面 §6 约定的 accessibilityIdentifier）：列表/搜索；令牌失效后刷新恢复并出现 304；服务端新增记录可见；未知枚举只读；缺管禁用提交→逐管扫码→提交→回执页且只 1 次 POST/1 张回执；丢回包后同键重试仍 1 张回执；429 遵守 Retry-After；412 冲突弹窗保留草稿并重试成功；杀进程重开后草稿仍在、只 1 张回执。

测试通过 `JIAOJIAN_BASE_URL` 访问宿主回环 mock；Info.plist 已放开本地明文 HTTP（仅教学 mock 用）。
