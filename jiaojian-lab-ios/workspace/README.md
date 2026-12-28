# workspace — r0 初始工程

这是学习者拿到的起点，能运行但尚未接入真实接口。

- `JiaoJianApp/`：SwiftUI 原型（列表/详情/扫码/回执视图 + `AppModel`）。列表读 bundle 内 `seeds.json`，搜索/筛选在本地做，只显示前 8 条；扫码结果只在内存里，重复扫码不会去重，提交永远可用；备注保存没有接口。
- `JiaoJianKit/Sources/JiaoJianKit/`：r0 的职责边界文件。`PickupRepository` 读 bundle 种子；`DraftStore` 内存草稿；`HandoverCoordinator` 生成 `LOCAL-0001` 本地假回执；`APIClient`/`SessionActor` 仅为 r0 空壳。
- `mock-api/server.py`：独立的 Python 标准库 mock（分页/ETag/令牌轮换/幂等/412/故障注入/日志），学习者在 r1 接入它。
- `JiaoJianLab.xcodeproj`：app + unit test + UI test。测试文件在 `../verifier/ios/`，由评分方持有；学习者不应修改。

运行 mock（无需联网）：

```bash
python3 tools/gen_seed.py --seed 13282
python3 workspace/mock-api/server.py --port 8137 --data workspace/mock-api/data/seed.json
```

Xcode 运行环境（macOS 14.6+、Xcode 16.2、iOS 18.2 Simulator）：打开 `JiaoJianLab.xcodeproj`，scheme `JiaoJianLab`，启动环境变量 `JIAOJIAN_BASE_URL` 指向 mock 的可达地址（模拟器通常可访问宿主回环端口 8137），`JIAOJIAN_BOOTSTRAP=REF-13282-BOOT`。

参考解在 `../solution/`；把 `../solution/JiaoJianApp` 与 `../solution/JiaoJianKit` 覆盖到本目录（或应用 `../solution/patch/0001-integrate-api.patch`）即可。
