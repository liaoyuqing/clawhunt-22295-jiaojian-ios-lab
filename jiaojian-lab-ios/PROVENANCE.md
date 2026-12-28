# 来源与授权说明（PROVENANCE）

## 总则

- 场景「岚汀临检协作网」及其机构、接样员、取样项、管码、备注均为虚构教学数据；全部由 `tools/gen_seed.py --seed 13282` 合成，不含真实生产数据、患者、诊断、个人隐私或有效凭证。
- 题面、初始 workspace、mock 服务端、参考解、host/iOS 评分器与脚本均为本交付原创；未引入或改写任何第三方代码/素材。
- 仅引用 Apple 系统框架（SwiftUI、Foundation、XCTest）与 Python 3 标准库；系统框架本身不随本包重分发。
- 原创内容授权：允许用于 AI 模型训练与评测、改写加工及再分发；再分发时保留本说明即可。
- 逐文件记录作者、来源、许可证、SHA-256 与改动，见下表。路径相对本仓库根；表由 `tools/write_provenance.py` 生成。
- 覆盖范围为 `jiaojian-lab-ios/` 下除 `verification/`（生成日志）、`PROVENANCE.md`、`MANIFEST.md` 与构建缓存外的全部文件；这些例外由 `verification/README.md` 与检查日志单独说明。

## 逐文件清单（74 个文件）

| 路径 | 作者 | 来源 | 许可证 | SHA-256 | 改动 |
| --- | --- | --- | --- | --- | --- |
| jiaojian-lab-ios/README.md | 题包作者 | 原创交付说明 | 原创内容授权（AI 训练/评测、改写加工、再分发） | f4aeb8924ec0f15101f3d71c8bcd13bd4ca0911abdf81dc6abc18395b7780c90 | 新作 |
| jiaojian-lab-ios/brief/feedback-r1.md | 题包作者（AI 辅助编写） | 原创（虚构教学场景，无外部素材） | 原创内容授权（AI 训练/评测、改写加工、再分发） | f9f6d256e9a33e5fbf505a781e6c5442fca1e604d8d3ababa5a01c69548ce311 | 新作 |
| jiaojian-lab-ios/brief/feedback-r2.md | 题包作者（AI 辅助编写） | 原创（虚构教学场景，无外部素材） | 原创内容授权（AI 训练/评测、改写加工、再分发） | a051be7181838000ba32c8310c91043d0fc487af5b5be18fb75ce9dd6f171833 | 新作 |
| jiaojian-lab-ios/brief/feedback-r3.md | 题包作者（AI 辅助编写） | 原创（虚构教学场景，无外部素材） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 7574844e5e4738f69837d881e58998bbf7fb283155c2d573c9a7cd51e990f53c | 新作 |
| jiaojian-lab-ios/brief/openapi.yaml | 题包作者（AI 辅助编写） | 原创（虚构教学场景，无外部素材） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 3de9206c62026f7201ea0f38e88b865c4783e2a2dc1e227f0b46cbaddd51236e | 新作 |
| jiaojian-lab-ios/brief/rubric.md | 题包作者（AI 辅助编写） | 原创（虚构教学场景，无外部素材） | 原创内容授权（AI 训练/评测、改写加工、再分发） | ef194c37fbf7e912d9ca58049f08c57aee946d2391d4f09c452818f3c3878503 | 新作 |
| jiaojian-lab-ios/brief/task.md | 题包作者（AI 辅助编写） | 原创（虚构教学场景，无外部素材） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 20577cc394f03ae14a95a5ea86448786ddda63efa7051272ad449901c8a73705 | 新作 |
| jiaojian-lab-ios/scripts/cold-start.sh | 题包作者 | 原创验证/复现脚本 | 原创内容授权（AI 训练/评测、改写加工、再分发） | ad9ce59c5636ce6a2adbe320e9ca2f08b5ab1c622b4b4a4da471f63dca83a5d6 | 新作 |
| jiaojian-lab-ios/scripts/verify.sh | 题包作者 | 原创验证/复现脚本 | 原创内容授权（AI 训练/评测、改写加工、再分发） | ea4fbcc914cd5bb8415772065a4ab49cfb89ff36c4fd32086cf9dfa019f440b9 | 新作 |
| jiaojian-lab-ios/solution/JiaoJianApp/AppModel.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 4e9833817d4d411867f1d7f829af17d6ec421ccdd19076d6f0b04ab2e75f8ce1 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianApp/ContentView.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | c5a0fe375290af4ced338ad4c35e4ec2be30d469107d3c98c412f1224ce8875f | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianApp/Info.plist | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 458cd118b7ac68e415c862604edd6569bd4b144f35a995179eeadf8b4a4c5450 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianApp/JiaoJianApp.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 78cabfebae4ebc0f1daa1a5648bd8b369278e1b67097457010308675ee32d57e | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianApp/PickupDetailView.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 105ee32e6b67e650f6d7797a82bceb352666a97154aa943352833ac9458ba31b | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianApp/ReceiptView.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 567b2b58cb72ae138eb57a136285e45ad702fddc4ad2123e61d83f26648c959f | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianApp/ScanSheet.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | f9b155acbef0367d3c404546706de13de7df832dd217c045f7273031ede88118 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianApp/seeds.json | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | c516456895ad4a061d5900b5500b96b8ea17830c749d7645d8a9fdf8d1bdd5be | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianKit/Sources/JiaoJianKit/APIClient.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | c1c49feb9095ed6a6bfbb27ceb001972e282c1cceafbb12ce32e9ec5735208f6 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianKit/Sources/JiaoJianKit/DraftStore.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 326d58030736f04e46add188d39f5ceeb4e121e7b98dc3131e1b81b19fe7f854 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianKit/Sources/JiaoJianKit/HandoverCoordinator.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | d071a823aa23dbd92c9614b2d4d58cba4919494a5219822bc49193cac751ab98 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianKit/Sources/JiaoJianKit/Models.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 84230a52b75f0ac10644b43cca0eb8a1c93d74478c681c0de462414d758a7896 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianKit/Sources/JiaoJianKit/PickupRepository.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 495c9462ac74dd9de479317f2837153da73bed633380b0282495cebeed5436c8 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/JiaoJianKit/Sources/JiaoJianKit/SessionActor.swift | 题包作者 | 原创参考解 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 74fae1b1f58878f5330ba6af7da2b8bf87bee662abc247bd602ae8c580af6432 | 实现 r1–r3 |
| jiaojian-lab-ios/solution/patch/0001-integrate-api.patch | tools/make_patch.py | workspace r0 → 参考解的真实 git diff | 原创内容授权（AI 训练/评测、改写加工、再分发） | d0920e49ae89cc586894c2f9da16638325b7dadd1f7408ec1b7134826eb4b578 | 修改 6 个 Swift 文件 |
| jiaojian-lab-ios/tools/check_package.py | 题包作者 | 原创工具/检查脚本 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 1e6e44ade84a232ac9bc92f4efb14ad86c7bb18408c75e70900f3c3847d21b63 | 新作 |
| jiaojian-lab-ios/tools/check_provenance.py | 题包作者 | 原创工具/检查脚本 | 原创内容授权（AI 训练/评测、改写加工、再分发） | e54a8d6db2bfd6e0f465360e81535e19cb17cd6ff0a4aa10c2dd84810910b03c | 新作 |
| jiaojian-lab-ios/tools/gen_seed.py | 题包作者 | 原创确定性种子生成器 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 1e49e5dc45cdbad365cbd9ffe05b94b17cdf0b5eaa913f5af269a68d575c7171 | 新作 |
| jiaojian-lab-ios/tools/make_patch.py | 题包作者 | 原创工具/检查脚本 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 4c05c1723fa757b959774b0df41499e7269385245c2f8690d0a2ef379174322e | 新作 |
| jiaojian-lab-ios/tools/write_provenance.py | 题包作者 | 原创工具/检查脚本 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 8e486d815dfb0ff7b892baf39d2367c0bf542dc88f13df558c74265e43509da1 | 新作 |
| jiaojian-lab-ios/verifier/README.md | 独立评分器作者（与参考解分离） | 原创评分器入口/说明 | 原创内容授权（AI 训练/评测、改写加工、再分发） | ffd82c1b8475b4012d520ac8b65d79af9d84dd97bc8ad0d3f97fe8d993a248f6 | 新作 |
| jiaojian-lab-ios/verifier/REVIEW.md | 独立评审代理（未参与参考解与评分器编写） | 独立复核记录 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 2419028365e17917ca0b6661f5b4da2675c2a7e04e7357ebb94848d22292c97e | 新作 |
| jiaojian-lab-ios/verifier/host/__init__.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 | 新作 |
| jiaojian-lab-ios/verifier/host/chttp.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | e10c49ced3a26e4555a8238e536b5fe31bccede531165cc9b0da2d1e2cc17bdb | 新作 |
| jiaojian-lab-ios/verifier/host/clients/CLIENT_CONTRACT.md | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 0c2adb93e05d2f15dc037395e10258153ab82015209f50227939145b22848a23 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/__init__.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/alt_b_client.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | f4abc7a855a2713833e444c7f22a95984a1324545c6df186fb34aedc5b3d2a58 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/__init__.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_412_overwrite.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 69d8c4aef7319e2daed935b085ae7643c1c169b45793afbdcfc159d35bcb6457 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_first_page_only.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 4313f75ead3f02f51f59f7a3c1e8ff155c7aff5980cdc7cf9b532a7cf8a6b702 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_hardcoded_rows.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 3f16cd4c87d9f9814312f2d473b026ce5c9e743ff4f7da7a1bd558f7fd0e74d5 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_missing_tube_submit.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 33a5f4256ccc0fba41c2de5c8903be7b0a33c2bf05c8ec180a92bfb84e259386 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_new_key_on_retry.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 1f79f7b079f498a69a8b23532c4b3c43e56285d4b50e96e810c95147a609d8c7 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_restart_lose_draft.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 2af6136e8f2d65856d4760c3f0415e1dcd8e3774b47a5f6c2013c4e4eed19bea | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_stale_search.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | c266a81c65af8329e6e5625389ee408cb56dded8c91dd42cbb7235f7c6b06b02 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/mutants/m_unknown_enum_crash.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | e9d950260a77f630061b8d32aa67e535ba78bd2e60259015585b7cf0dc5b4ef4 | 新作 |
| jiaojian-lab-ios/verifier/host/clients/ref_client.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | d12fbf3152d724801de3639436aab758568ac90c4edc7ae44444f3821fb5a279 | 新作 |
| jiaojian-lab-ios/verifier/host/oracle.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | b06fa69e37bcfaad51c918ba03de784133533ca65d27eb62840376c8f8667f93 | 新作 |
| jiaojian-lab-ios/verifier/host/repro_digest.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 7ee60c1f0a83d1a189c7926cb1051400afba99d63370a0f5a0146303e8664264 | 新作 |
| jiaojian-lab-ios/verifier/host/run_mutants.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | ee3e744911f1c76768cf9eebbbbe87395bf86d10e0c6934f7840e9e27b354a6e | 新作 |
| jiaojian-lab-ios/verifier/host/run_verifier.py | 独立评分器作者（与参考解分离） | 原创 host verifier | 原创内容授权（AI 训练/评测、改写加工、再分发） | 8c5841f2df5934eca9cc24bcbd6d184bb4136083f38c5abbe19cd3e1a81d7ffd | 新作 |
| jiaojian-lab-ios/verifier/ios/JiaoJianKitTests.swift | 独立评分器作者（与参考解分离） | 原创 XCTest/XCUITest 集成测试 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 052b2ce294e373407b3590f1f564f5209c53a9b333cbfba2f77ceb9d5f50e6aa | 新作 |
| jiaojian-lab-ios/verifier/ios/JiaoJianUITests.swift | 独立评分器作者（与参考解分离） | 原创 XCTest/XCUITest 集成测试 | 原创内容授权（AI 训练/评测、改写加工、再分发） | c3da361f0f7e277b6dd6e978f2ee7bd2e36938cf19a10084013220e3c784e98d | 新作 |
| jiaojian-lab-ios/verifier/run.sh | 独立评分器作者（与参考解分离） | 原创评分器入口/说明 | 原创内容授权（AI 训练/评测、改写加工、再分发） | da7fba9345adf57b04609d0d06b12dee32964e7b10db312c3a169c46d82054c8 | 新作 |
| jiaojian-lab-ios/verifier/run_mutants.sh | 独立评分器作者（与参考解分离） | 原创评分器入口/说明 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 28296530794dadb303e59e9e20b735a9a80d1d4c52391dd5dfeece32c767d0a1 | 新作 |
| jiaojian-lab-ios/workspace/JiaoJianApp/AppModel.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 6cf61d5939f9cdbf4759160f629c34b0c9ecb3b697d12c77c2d7acfddb0ecbad | r0 原型；参考解重写了此文件（见 patch） |
| jiaojian-lab-ios/workspace/JiaoJianApp/ContentView.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | c5a0fe375290af4ced338ad4c35e4ec2be30d469107d3c98c412f1224ce8875f | r0 与参考解共用的文件 |
| jiaojian-lab-ios/workspace/JiaoJianApp/Info.plist | 题包作者 | 原创 Xcode 工程配置 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 458cd118b7ac68e415c862604edd6569bd4b144f35a995179eeadf8b4a4c5450 | 新作 |
| jiaojian-lab-ios/workspace/JiaoJianApp/JiaoJianApp.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 78cabfebae4ebc0f1daa1a5648bd8b369278e1b67097457010308675ee32d57e | r0 与参考解共用的文件 |
| jiaojian-lab-ios/workspace/JiaoJianApp/PickupDetailView.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 105ee32e6b67e650f6d7797a82bceb352666a97154aa943352833ac9458ba31b | r0 与参考解共用的文件 |
| jiaojian-lab-ios/workspace/JiaoJianApp/ReceiptView.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 567b2b58cb72ae138eb57a136285e45ad702fddc4ad2123e61d83f26648c959f | r0 与参考解共用的文件 |
| jiaojian-lab-ios/workspace/JiaoJianApp/ScanSheet.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | f9b155acbef0367d3c404546706de13de7df832dd217c045f7273031ede88118 | r0 与参考解共用的文件 |
| jiaojian-lab-ios/workspace/JiaoJianApp/seeds.json | tools/gen_seed.py | 合成数据 seed=13282 | 原创内容授权（AI 训练/评测、改写加工、再分发） | c516456895ad4a061d5900b5500b96b8ea17830c749d7645d8a9fdf8d1bdd5be | 由生成器生成，字节稳定 |
| jiaojian-lab-ios/workspace/JiaoJianKit/Sources/JiaoJianKit/APIClient.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | c59e0ae8b7bfc82e06c56b748cc1582eb65500840bbea7a8a8887a75c6960412 | r0 原型；参考解重写了此文件（见 patch） |
| jiaojian-lab-ios/workspace/JiaoJianKit/Sources/JiaoJianKit/DraftStore.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 781fad0ce8070080a3c88a029c0326995620cdc7f75df6b33243f43c71b3f14a | r0 原型；参考解重写了此文件（见 patch） |
| jiaojian-lab-ios/workspace/JiaoJianKit/Sources/JiaoJianKit/HandoverCoordinator.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | affbac8ab941583702a7180c61afe8a4ebd09f883a9c19d2957ac529a5e5e7cc | r0 原型；参考解重写了此文件（见 patch） |
| jiaojian-lab-ios/workspace/JiaoJianKit/Sources/JiaoJianKit/Models.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 84230a52b75f0ac10644b43cca0eb8a1c93d74478c681c0de462414d758a7896 | r0 与参考解共用的文件 |
| jiaojian-lab-ios/workspace/JiaoJianKit/Sources/JiaoJianKit/PickupRepository.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 7e732b6b12e8100695c60dac764d965baaad17974f94d6f204048ed58f874b80 | r0 原型；参考解重写了此文件（见 patch） |
| jiaojian-lab-ios/workspace/JiaoJianKit/Sources/JiaoJianKit/SessionActor.swift | 题包作者 | 原创初始 workspace（r0 原型） | 原创内容授权（AI 训练/评测、改写加工、再分发） | 1c9d0b2e190de810a126b9ad1803ae90b5c2d0a95766a01c30930e3fa1f8a6e7 | r0 原型；参考解重写了此文件（见 patch） |
| jiaojian-lab-ios/workspace/JiaoJianLab.xcodeproj/project.pbxproj | 题包作者 | 原创 Xcode 工程配置 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 67afe1fd93ea4e6d1357f6d8294d7ed7e658c25610f8b94bf11d4ca3a4652be6 | 新作 |
| jiaojian-lab-ios/workspace/JiaoJianLab.xcodeproj/xcshareddata/xcschemes/JiaoJianLab.xcscheme | 题包作者 | 原创 Xcode 工程配置 | 原创内容授权（AI 训练/评测、改写加工、再分发） | dea2f37f7a1cea5101dc7c09183afb9d39c23caa5d8d4b07b4caad2915d772e3 | 新作 |
| jiaojian-lab-ios/workspace/README.md | 题包作者 | 原创交付说明 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 93bc9970c0eec0d39c3a35d6017a740e06cff9d159fc202bd1c69af2e2b73fa8 | 新作 |
| jiaojian-lab-ios/workspace/mock-api/data/seed.json | tools/gen_seed.py | 合成数据 seed=13282 | 原创内容授权（AI 训练/评测、改写加工、再分发） | c516456895ad4a061d5900b5500b96b8ea17830c749d7645d8a9fdf8d1bdd5be | 由生成器生成，字节稳定 |
| jiaojian-lab-ios/workspace/mock-api/server.py | 题包作者 | 原创 mock 服务端 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 5d3fed133bbb8e435f21f03e4d5a297a960ceae282b9664af96a335f939efc8d | 新作 |
| jiaojian-lab-ios/workspace/tools/gen_seed.py | 题包作者 | 原创确定性种子生成器 | 原创内容授权（AI 训练/评测、改写加工、再分发） | 1e49e5dc45cdbad365cbd9ffe05b94b17cdf0b5eaa913f5af269a68d575c7171 | 新作 |
