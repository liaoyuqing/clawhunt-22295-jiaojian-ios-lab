# verification/ — 证据目录

所有日志都由命令生成，不手写数值。生成时机：2026-12-29（Asia/Shanghai），Windows + Python 3.11.9。

| 文件 | 生成命令 | 内容 | 真实运行？ |
| --- | --- | --- | --- |
| `package.log` | `python3 tools/check_package.py` | `PACKAGE_OK checks=N`（静态检查清单） | 是（Windows） |
| `provenance.log` | `python3 tools/check_provenance.py` | `PROVENANCE_OK files=N`（逐文件哈希核对） | 是（Windows） |
| `host-ref.log` / `host-ref.json` | `python3 verifier/host/run_verifier.py --client-module clients.ref_client` | 12/12 场景 PASS、逐场景 facts | 是（Windows） |
| `host-alt_b.log` / `host-alt_b.json` | 同上，`clients.alt_b_client` | 12/12 场景 PASS | 是（Windows） |
| `mutants.log` / `mutation.json` | `python3 verifier/host/run_mutants.py` | `MUTANTS_KILLED 8/8` 及各变异体失败场景 | 是（Windows） |
| `cold-start.log` | `bash scripts/cold-start.sh` | 两次全新 mock 进程的 ref 摘要一致 → `REPRODUCIBLE_HOST=YES`；非 macOS 标出 `XCODE_COLD_START=NOT_RUN_ON_THIS_HOST` | 是（Windows 上 host 部分） |
| `seed.log` | `python3 tools/gen_seed.py --seed 13282` ×2 + sha256 | 字节稳定、计数、sha256 | 是（Windows） |
| `xcodebuild.log` | `bash scripts/verify.sh`（macOS） | `xcodebuild test` 输出 | **否**：原始环境无 Xcode |

`xcode-not-run.md` 说明未运行的 iOS 层、原因与在 macOS 上的复现步骤。

注意：`scripts/cold-start.sh` 与 `verify.sh` 会生成 `verification/tmp-cold/`、`seed-regenerated.json` 等临时产物，已被 `.gitignore` 忽略，不属于交付证据。
