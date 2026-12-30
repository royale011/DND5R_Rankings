# Nextcloud 下的计算副本

2026-12-06。Windows 的 Nextcloud 客户端为 8 个路径报告 `Couldn't convert to placeholder`，底层错误说明硬链接与云文件策略不兼容。[客户端 35.0.5 的注册策略](https://github.com/nextcloud/desktop/blob/v35.0.5/src/libsync/vfs/cfapi/cfapiwrapper.cpp#L925)禁止占位文件使用硬链接，[符号链接也会被忽略](https://github.com/nextcloud/desktop/blob/v35.0.5/src/libsync/discovery.cpp#L394-L404)。

## 哪些文件需要复制

| 原始内容 | 工作副本 | 一致性依据 |
| --- | --- | --- |
| `tmp/published-coverage/parity/{production,selective,shelves}/batches/complete/engine.json` | 对应的 `batches/resolved/engine.json` | 各组 `coverage.json` 的 `engine` 摘要 |
| 同批次不需要修订的逐级结果和回执 | 对应的 `resolved` 或 `resolved-check` 文件 | 原结果匹配签收回执，复制件匹配原文件 |
| `data/strength/local/<版本>/` 的父版分片，包括 `damage.sqlite3` | 版本修订的工作目录，本次为 `tmp/strength-vectors/formal-review-current/project-correction/` | 父版 `release.json` 的 SHA-256。修订后应按对应修订回执和新成绩核对 |

[公共复制函数](../../strength/storage.py)先将不可变输入复制到目标目录内的临时文件，校验 SHA-256 后原子替换。相同且已独立的副本可以复用，遗留的硬链接需要拆开。校验失败时保留原目标。只对已完成写入的分片使用这套流程，活动 SQLite 库应先关闭写入并处理 WAL，或通过 SQLite 的备份接口生成一致快照。

[版本修订](../../strength/revisions.py)和[场景合并](published-coverage/parity_encounter_overlays.py)采用同一复制函数。修改场景合并脚本会改变观察归档的输入指纹，下次重建时会重新检查。另更新了 Git 忽略的本地 `tmp/strength-vectors/formal-review-current/project.py`，复跑时核验未修订输入，同时保留已修订目标。修复没有重跑发布、更新分数或改写历史证明。并发工人用于抢占首份结果、随后解除临时名称的短时硬链接仍保留。

## 同步范围与验证

- 保留现有同步范围。只忽略 `tmp/` 会留下 `data/strength/local/` 中的硬链接。前者存有仍被读取的角色卡、回执和工作脚本，后者可用本机的完整归档重建。对应 `damage.sqlite3` 的 170 个对象均不在精简 Git 分发中，须保留完整的 `data/strength/objects/` 与 `releases/`。
- 本次只在 Windows 将三组 `resolved/engine.json` 和一份工作库替换为独立副本。8 个路径全部保留，额外占用约 5.30 GiB。两侧 SQLite 的 WAL 均为空。工作库与父版均为 5,687,480,320 字节，逐块解压校验后整库摘要与发行清单一致。
- 两台电脑分别核对了全部 8 个文件的 SHA-256 和文件标识，每台均有 8 个独立文件。3 项[副本测试](../../tests/test_independent_snapshots.py)和 16 项既有 strength 测试通过。另在临时目录验证引擎、结果及回执的旧链接拆分和重复更新。
- 核查时客户端仍在传输修复前的队列。需在下一轮扫描确认这 8 个路径能转为占位符。已有文件字节一致不能单独证明客户端已完成该步骤。
